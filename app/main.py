from __future__ import annotations

import asyncio
import logging
import os
import time
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.build_stamp import code_hash
from app.config import settings
from app.db import (
    SessionFactory,
    check_database_connection,
    close_database,
    engine,
    get_session,
)

from app.api import router as api_router
from app.ops_api import router as ops_router
from app.runtime_settings_api import router as runtime_settings_router
from app.whatsapp_webhook import router as whatsapp_webhook_router
from app.telegram_webhook import router as telegram_webhook_router
from app.auth_routes import router as auth_router
from app.routes.account_routes import router as account_router
from app.routes.vault_routes import router as vault_router
from app.routes.connector_routes import router as connector_router

from app.briefing_api import router as briefing_router
from app.reminders_api import router as reminders_router
from app.settings_api import router as settings_router
from app import embedded_worker, nightly_health
from app.connections_api import router as connections_router
from app.media_api import router as media_router
from app.image_api import router as image_router
from app.quran_api import router as quran_router
from app.video_api import router as video_router
from app.rings_api import router as rings_router
from app.study_table_api import router as study_table_router
from docs.pwa_static_mount import mount_pwa


# Application logs go to stdout at INFO so a running build can be read back
# from the deployment logs: startup state, and one line per sent message.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """
    Application lifecycle.

    Startup:
      - Verify PostgreSQL connectivity.
      - Expose the configured application state.

    Shutdown:
      - Dispose the SQLAlchemy async engine.
    """
    # ١٩ ديسمبر ٢٠٢٦ — انقطاع القرص: بوستجريس بيرجع يقع بعد ~دقيقة من كل ريستارت
    # والقرص مليان. الإقلاع القديم كان بيموت من أول محاولة اتصال، فالخدمة عمرها
    # ما عاشت لحد ما القاعدة تقلع. هنا بنستنى القاعدة (بدل ما نموت) وأول حاجة
    # بنعملها بعد الاتصال: تفريغ مساحة بحذف صفوف الكتب الكلاسيكية.
    import asyncio as _asyncio_prune

    _prune_log = logging.getLogger(__name__)
    for _attempt in range(40):  # ~٤ دقايق صبر
        try:
            from app.brain import space_guard

            async with SessionFactory() as _prune_session:
                _deleted = await space_guard.prune_classical(_prune_session)
            if _deleted:
                _prune_log.warning("space guard deleted %s classical rows", _deleted)
            break
        except Exception as _exc:  # noqa: BLE001 — الإقلاع مايموتش هنا
            _prune_log.warning(
                "space guard attempt %s failed: %s: %s",
                _attempt, type(_exc).__name__, _exc)
            if not any(
                _k in type(_exc).__name__
                for _k in ("Operational", "Connection", "Timeout", "Interface", "DBAPI")
            ):
                break
            await _asyncio_prune.sleep(6)

    await check_database_connection()

    application.state.started = True

    # The WhatsApp webhook reads the session factory and the settings from
    # application state at request time. Without this the webhook answers
    # 503 and no Meta callback can ever be processed.
    application.state.session_factory = SessionFactory
    application.state.settings = settings

    # A WhatsApp account that exists only as environment credentials still
    # needs its connector account row, otherwise the inbound webhook has
    # nothing to look up and drops every message.
    try:
        from app.whatsapp_provisioning import provision_from_environment

        await provision_from_environment(settings)
    except Exception as exc:  # pragma: no cover - startup must not die here
        logging.getLogger(__name__).warning(
            "whatsapp provisioning skipped: %s", type(exc).__name__
        )

    # جدول المنهج: تحميل فهرس المواد/الفروع/البنوك (idempotent). فشل التحميل مايوقفش الإقلاع.
    try:  # pragma: no cover - يعتمد على قاعدة البيانات
        from app.brain import curriculum

        async def _seed_lessons_in_background() -> None:
            """تحميل نصوص الدروس بعد ما الخدمة تبقى up — مش في مسار الإقلاع.

            ١٦ ديسمبر ٢٠٢٦: ٩٣٢٠ مقطع في الإقلاع = إقلاع طويل و٥٠٢.
            """
            try:
                async with SessionFactory() as bg_session:
                    loaded = await curriculum.seed_lesson_chunks(bg_session)
                    logging.getLogger(__name__).info("lesson chunks seeded: %s", loaded)
            except Exception as exc:  # noqa: BLE001 — الخدمة تفضل شغالة
                logging.getLogger(__name__).warning(
                    "lesson chunks seeding failed: %s", type(exc).__name__, exc_info=exc)

        # كل التحميل في الخلفية: أي كتابة في مسار الإقلاع مع قرص مليان أو
        # قاعدة بطيئة = TimeoutError والحاوية تقع في حلقة.
        # (١٩ ديسمبر ٢٠٢٦ — ٥٠٢ متكرر بعد ما القرص اتملى.)
        import asyncio as _asyncio_boot

        async def _seed_everything_in_background() -> None:
            try:
                async with SessionFactory() as session:
                    # أول حاجة بعد فتح الاتصال: تفريغ مساحة. القرص اتملى ١٩ ديسمبر
                    # ٢٠٢٦ فبوستجريس وقع، وأي كتابة قبل التنظيف بترجع نفس الغلط.
                    try:
                        from app.brain import space_guard

                        await space_guard.prune_classical(session)
                    except Exception as exc:  # noqa: BLE001 — التنظيف مايمنعش الإقلاع
                        logging.getLogger(__name__).warning(
                            "space guard failed: %s: %s", type(exc).__name__, exc)
                    loaded = await curriculum.seed(session)
                    chunks = await curriculum.seed_documents(session)
                    import asyncio as _asyncio
                    import os as _os

                    # مفتاح إيقاف: التحميل الثقيل (١٢ ألف مقطع) بيسحب اتصالات
                    # الداتابيز فبيعلّق /health والطلبة بياخدوا ٥٠٢. لو
                    # KEMET_SEED_LESSONS=0 الخدمة بتقلع فورًا والتحميل بيتعمل
                    # من الكونسول. (١٦ ديسمبر ٢٠٢٦)
                    # بوابة المحتوى (بصمة) هي الحاكم: نفس المحتوى = صفر تحميل.
                    # متغير KEMET_SEED_LESSONS اتشال — كان بيمنع التحميل وقت الحاجة.
                    _asyncio.create_task(_seed_lessons_in_background())
                    # المقاطع الداخلية (كتاب تجريبي): معلّمة internal_test ومستبعدة
                    # من أي مسار بيشوفه الطالب.
                    from app.brain import internal_docs

                    internal = await internal_docs.seed(session)
                    # بنك الأسئلة الشرعية المُخرَّج (١٣٩١ صف) — مصدر تاني في نفس
                    # الفهرس، وإلا البوابة بترفض كل سؤال شرعي على اللايف.
                    # (١٦ ديسمبر ٢٠٢٦)
                    try:
                        import pathlib as _pathlib

                        bank = _pathlib.Path("data/sharia-bank-chunks.json")
                        if bank.exists():
                            internal += await internal_docs.seed(session, bank, prefix="sharia-bank-")
                    except Exception as exc:  # noqa: BLE001
                        logging.getLogger(__name__).warning(
                            "sharia bank seed skipped: %s", type(exc).__name__)
                    from app.brain import scheduler as _scheduler

                    await _scheduler.ensure_tables(session)
                    from app.brain import outcomes as _outcomes

                    await _outcomes.ensure_tables(session)
                logging.getLogger(__name__).info(
                    "curriculum map loaded rows=%s chunks=%s internal=%s",
                    loaded, chunks, internal)
            except Exception as exc:  # noqa: BLE001 — الخدمة تفضل شغالة
                logging.getLogger(__name__).warning(
                    "startup seeding failed: %s: %s",
                    type(exc).__name__, exc)

        _asyncio_boot.create_task(_seed_everything_in_background())
    except Exception as exc:  # noqa: BLE001
        logging.getLogger(__name__).warning(
            "curriculum seed skipped: %s", type(exc).__name__
        )

    # جداول ذاكرة المساعد (حقائق/ملخصات/هويات/كيانات): الميجريشن 0353 بيعملها،
    # والنداء ده بيفضل للقواعد القديمة اللي اتعملت قبل الميجريشن. مكانه لوحده
    # عن قصد: كان جوه try تحميل المنهج، فلو المنهج وقع الجداول مااتعملتش وكل
    # كتابة ذاكرة بتفشل في صمت — يعني كيميت بينسى وهو شايف نفسه فاكر.
    try:  # pragma: no cover - يعتمد على قاعدة البيانات
        from app import runtime_settings

        try:
            await runtime_settings.refresh(session)
        except Exception:  # noqa: BLE001 — إعدادات مش متاحة ماتمنعش الإقلاع
            pass

        from app.brain import assistant_memory, entity_memory

        async with SessionFactory() as session:
            await assistant_memory.ensure_tables(session)
            await entity_memory.ensure_tables(session)
    except Exception as exc:  # noqa: BLE001
        logging.getLogger(__name__).warning(
            "memory tables ensure skipped: %s", type(exc).__name__
        )

    # تحذير مقصود: من غير KEMET_SETTINGS_SECRET المفتاح بيتولّد في ملف جوّه
    # مجلد البيانات. لو المجلد ده مش على volume، المفتاح بيتغير مع كل deploy
    # والمفتاح المحفوظ في قاعدة البيانات بيبقى غير مقروء.
    import os as _os
    from pathlib import Path as _Path

    if not str(getattr(settings, "settings_secret", "") or "").strip():
        data_dir = _Path(str(getattr(settings, "data_dir", "./data") or "./data"))
        logging.getLogger(__name__).warning(
            "KEMET_SETTINGS_SECRET مش متظبّط: مفتاح تشفير المفاتيح في %s — "
            "لازم يكون على volume ثابت أو الإعدادات هتضيع مع كل deploy.",
            data_dir / "settings.key",
        )

    # One conversation per person: point the owner's own Telegram chat and
    # WhatsApp number at the same person, so a question asked on any surface
    # is answered once and delivered on all of them. Off by default.
    logging.getLogger(__name__).info(
        "unified channels: %s",
        "on" if getattr(settings, "unified_channels", False) else "off",
    )

    # The surah route keeps mp3quran's reciter list in memory; warming it at
    # startup keeps the first request from paying for the fetch, and the log
    # line is how a running container can be checked from outside.
    if str(getattr(settings, "app_api_key", "") or "").strip():
        from app.quran_api import warm as warm_quran_reciters

        asyncio.create_task(warm_quran_reciters())

    if getattr(settings, "unified_channels", False):
        try:
            from sqlalchemy import text

            from app import unified

            async with SessionFactory() as session:
                # الويب هوك بيرد ٥٠٣ لو مفيش حساب تيليجرام نشط يتربط بيه،
                # فبنصلّح الصف قبل ما نربط القنوات. (١٨ ديسمبر ٢٠٢٦)
                await unified.ensure_telegram_connector(session, settings=settings)
                owners = (
                    await session.execute(
                        text("SELECT id FROM public.kemet_users")
                    )
                ).all()
                linked_owners = 0
                for (owner_id,) in owners:
                    if await unified.ensure_owner_channels(
                        session,
                        settings=settings,
                        owner_id=owner_id,
                    ):
                        linked_owners += 1
                await session.commit()
                logging.getLogger(__name__).info(
                    "unified channels linked for %s of %s owner(s)",
                    linked_owners,
                    len(owners),
                )
        except Exception as exc:  # pragma: no cover - startup must not die
            logging.getLogger(__name__).warning(
                "unified channel linking skipped: %s", type(exc).__name__
            )

    # مسودة ملف راجعة لشات صاحب الحساب نفسه مفيش حد يعتمدها غيره، وواحدة
    # اتحجزت قبل ما الإصلاح يتنشر بتقعد في الأوت بوكس للأبد. الاعتماد هنا
    # مقصور على شات صاحب الحساب المظبوط، وأي مستلم تاني مايتلمسش.
    # (١٩ ديسمبر ٢٠٢٦ — ملف الساعة ٠٦:٠٧ فضل draft.)
    try:
        from app.brain import own_chat_drafts

        async with SessionFactory() as session:
            await own_chat_drafts.approve_stale_own_chat_drafts(
                session,
                own_chat_id=str(
                    getattr(settings, "auto_reply_chat_id", "") or ""
                ).strip(),
            )
    except Exception as exc:  # pragma: no cover - startup must not die
        logging.getLogger(__name__).warning(
            "own-chat draft sweep skipped: %s", type(exc).__name__
        )

    worker_handle = embedded_worker.start(settings)
    nightly_handle = nightly_health.start()
    # منفّذ الجدولة: بيبعت اللي حان وقته على القناة المحفوظة ويسجل النتيجة.
    from app import memory_dream, schedule_runner

    schedule_handle = schedule_runner.start()
    dream_handle = memory_dream.start()

    try:
        yield
    finally:
        application.state.started = False
        await embedded_worker.shutdown(worker_handle)
        await nightly_health.shutdown(nightly_handle)
        await schedule_runner.shutdown(schedule_handle)
        await memory_dream.shutdown(dream_handle)
        await close_database()


app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
    lifespan=lifespan,
)


# ---------------------------------------------------------------------
# CORS
# ---------------------------------------------------------------------

if settings.allowed_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=[
            "GET",
            "POST",
            "PUT",
            "PATCH",
            "DELETE",
            "OPTIONS",
        ],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "X-Requested-With",
            # Must match the header security.py actually reads, otherwise
            # a cross-origin browser request fails CORS preflight before
            # the CSRF check ever runs.
            settings.csrf_header_name,
        ],
    )


# ---------------------------------------------------------------------
# API routers
# ---------------------------------------------------------------------

app.include_router(image_router)
app.include_router(video_router)
app.include_router(api_router)
app.include_router(ops_router)
app.include_router(runtime_settings_router)
app.include_router(reminders_router)
app.include_router(briefing_router)
app.include_router(settings_router)
app.include_router(connections_router)
app.include_router(media_router)
app.include_router(rings_router)
app.include_router(study_table_router)
app.include_router(auth_router)
app.include_router(whatsapp_webhook_router)
app.include_router(telegram_webhook_router)
app.include_router(account_router)
app.include_router(vault_router)
app.include_router(quran_router)
app.include_router(connector_router)


# ---------------------------------------------------------------------
# Health endpoints
# ---------------------------------------------------------------------

@app.exception_handler(IntegrityError)
async def handle_integrity_error(
    request: Request,
    exc: IntegrityError,
) -> JSONResponse:
    """
    A unique or foreign-key violation is a conflict in the request, not a
    server fault. Without this the exception escapes the ASGI layer, the
    client sees a 500 and the connection is reset, which looks like the
    server died.
    """
    return JSONResponse(
        status_code=409,
        content={
            "detail": {
                "error": {
                    "code": "conflict",
                    "message": (
                        "A record with these values already exists, or a "
                        "referenced record is missing."
                    ),
                }
            }
        },
    )



@app.get("/metrics/timing", tags=["system"])
async def stage_timings(session=Depends(get_session), recent: int = 0) -> dict:
    """
    How long each stage of a turn takes: p50 and p95 over the last 200 turns,
    plus the event-loop lag measured right now.

    Measurement only. Nothing reads this to decide anything yet, and a stage
    with no rows reports null instead of a zero that would look fast.
    """
    started = time.perf_counter()
    await asyncio.sleep(0.05)
    lag_ms = max(0.0, (time.perf_counter() - started) * 1000.0 - 50.0)

    rows = (
        await session.execute(
            text(
                """
                WITH recent AS (
                    SELECT * FROM public.kemet_turn_timings
                    ORDER BY recorded_at DESC
                    LIMIT 200
                )
                SELECT
                    count(*) AS turns,
                    percentile_cont(0.5) WITHIN GROUP (ORDER BY queue_ms) AS queue_p50,
                    percentile_cont(0.95) WITHIN GROUP (ORDER BY queue_ms) AS queue_p95,
                    percentile_cont(0.5) WITHIN GROUP (ORDER BY db_ms) AS db_p50,
                    percentile_cont(0.95) WITHIN GROUP (ORDER BY db_ms) AS db_p95,
                    percentile_cont(0.5) WITHIN GROUP (ORDER BY search_ms) AS search_p50,
                    percentile_cont(0.95) WITHIN GROUP (ORDER BY search_ms) AS search_p95,
                    percentile_cont(0.5) WITHIN GROUP (ORDER BY model_ms) AS model_p50,
                    percentile_cont(0.95) WITHIN GROUP (ORDER BY model_ms) AS model_p95,
                    percentile_cont(0.5) WITHIN GROUP (ORDER BY delivery_ms) AS delivery_p50,
                    percentile_cont(0.95) WITHIN GROUP (ORDER BY delivery_ms) AS delivery_p95,
                    percentile_cont(0.95) WITHIN GROUP (ORDER BY total_ms) AS total_p95
                FROM recent
                """
            )
        )
    ).mappings().first()

    stages = {}
    for stage in ("queue", "db", "search", "model", "delivery"):
        stages[stage] = {
            "p50_ms": None if rows[f"{stage}_p50"] is None else round(float(rows[f"{stage}_p50"]), 1),
            "p95_ms": None if rows[f"{stage}_p95"] is None else round(float(rows[f"{stage}_p95"]), 1),
        }

    return {
        "turns_sampled": int(rows["turns"] or 0),
        "stages": stages,
        "total_p95_ms": None if rows["total_p95"] is None else round(float(rows["total_p95"]), 1),
        "event_loop_lag_ms": round(lag_ms, 1),
        # A slow turn needs its own row, not the average: ask for `recent=N`
        # and each turn comes back with every stage it recorded, so the stage
        # that ate the time is named instead of guessed at. Additive and off
        # by default, so the aggregate stays exactly what it was.
        "recent": await _recent_turns(session, recent),
    }


async def _recent_turns(session, limit: int) -> list[dict]:
    """The last `limit` timed turns, newest first, with each stage in ms."""
    wanted = max(0, min(int(limit or 0), 50))
    if not wanted:
        return []
    rows = (
        await session.execute(
            text(
                """
                SELECT turn_id, recorded_at, queue_ms, db_ms, search_ms,
                       model_ms, delivery_ms, total_ms
                FROM public.kemet_turn_timings
                ORDER BY recorded_at DESC
                LIMIT :limit
                """
            ),
            {"limit": wanted},
        )
    ).mappings().all()
    out = []
    for row in rows:
        item = {"turn_id": str(row["turn_id"])}
        if row["recorded_at"] is not None:
            item["recorded_at"] = row["recorded_at"].isoformat()
        for stage in ("queue_ms", "db_ms", "search_ms", "model_ms", "delivery_ms", "total_ms"):
            value = row[stage]
            item[stage] = None if value is None else round(float(value), 1)
        out.append(item)
    return out


# Platform-attested first: Railway's own value names the commit it built, and
# an override that won over it could report a sha the platform never built.
_COMMIT_VARS = ("RAILWAY_GIT_COMMIT_SHA", "SOURCE_VERSION", "GIT_COMMIT", "KEMET_BUILD_COMMIT")


def _build_commit() -> str:
    """The commit this process was built from, or "unknown".

    Read from the environment at call time so any deploy can be proven from
    outside: a health check that says nothing about the build makes every
    deploy a matter of trust.
    """
    for name in _COMMIT_VARS:
        value = os.getenv(name)
        if value and value.strip():
            return value.strip()
    return "unknown"


def _prompt_signature() -> dict[str, object]:
    """بصمة البرومبت للـ/health — لو وقعت لأي سبب، الصحة تفضل شغالة."""
    try:
        from app import prompt_signature

        return prompt_signature.payload()
    except Exception:  # noqa: BLE001
        return {"version": "", "sections": {}}


_DB_SIZE_TTL = 60.0
_PROCESS_START = time.monotonic()
_DB_SIZE_CACHE: dict[str, object] = {"at": 0.0, "value": {}}


async def _db_size() -> dict[str, object]:
    """أحجام الداتابيز والفهارس، مقيسة مرة كل ١٠ دقايق.

    بتظهر في /health عشان تتقاس من برّه بـcurl من غير شيل جوّه الحاوية.
    أي فشل هنا مايوقّعش الصحة: بترجع status=error وبس.
    """
    now = time.monotonic()
    cached = _DB_SIZE_CACHE.get("value") or {}
    if cached and now - float(_DB_SIZE_CACHE.get("at") or 0.0) < _DB_SIZE_TTL:
        return cached  # type: ignore[return-value]
    try:
        from sqlalchemy import text

        async def _measure():
            async with engine.connect() as conn:
                totals = (
                    await conn.execute(
                        text(
                            "SELECT pg_size_pretty(pg_database_size(current_database())) AS database,"
                            " (SELECT pg_size_pretty(sum(pg_total_relation_size(relid)))"
                            "  FROM pg_stat_user_tables) AS tables_total,"
                            " (SELECT pg_size_pretty(sum(pg_relation_size(indexrelid)))"
                            "  FROM pg_stat_user_indexes) AS indexes_total"
                        )
                    )
                ).mappings().first()
                tables = (
                    await conn.execute(
                        text(
                            "SELECT relname, pg_size_pretty(pg_total_relation_size(oid)) AS total,"
                            " pg_size_pretty(pg_relation_size(oid)) AS heap,"
                            " pg_size_pretty(pg_indexes_size(oid)) AS indexes"
                            " FROM pg_class WHERE relkind = 'r'"
                            " AND relnamespace = 'public'::regnamespace"
                            " ORDER BY pg_total_relation_size(oid) DESC LIMIT 5"
                        )
                    )
                ).mappings().all()
                indexes = (
                    await conn.execute(
                        text(
                            "SELECT indexrelname, pg_size_pretty(pg_relation_size(indexrelid)) AS size"
                            " FROM pg_stat_user_indexes"
                            " ORDER BY pg_relation_size(indexrelid) DESC LIMIT 5"
                        )
                    )
                ).mappings().all()
                counts = (
                    await conn.execute(
                        text(
                            "SELECT count(*) AS documents,"
                            " count(*) FILTER (WHERE doc_id LIKE 'curriculum-text:%') AS curriculum,"
                            " count(*) FILTER (WHERE doc_id LIKE 'book-text:%') AS book_text"
                            " FROM public.kemet_documents"
                        )
                    )
                ).mappings().first()
                return (dict(totals or {}), [dict(r) for r in tables],
                        [dict(r) for r in indexes], dict(counts or {}))

        totals, tables, indexes, counts = await asyncio.wait_for(_measure(), timeout=8)
        value: dict[str, object] = {"status": "ok", "size": totals, "counts": counts,
                                    "tables": tables, "indexes": indexes}
        _DB_SIZE_CACHE["value"] = value
        _DB_SIZE_CACHE["at"] = now
        return value
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "error": type(exc).__name__}


_GROQ_MODELS_CACHE: dict[str, object] = {"at": 0.0, "value": []}


async def _groq_models() -> list[str]:
    """موديلات Groq المتاحة على المفتاح الحالي — تتقرأ مرة كل ١٠ دقايق."""
    now = time.monotonic()
    cached = _GROQ_MODELS_CACHE.get("value") or []
    if cached and now - float(_GROQ_MODELS_CACHE.get("at") or 0.0) < 600.0:
        return cached  # type: ignore[return-value]
    try:
        from app import providers as _providers

        value = await _providers.groq_model_ids()
    except Exception:  # noqa: BLE001
        value = []
    if value:
        _GROQ_MODELS_CACHE["value"] = value
        _GROQ_MODELS_CACHE["at"] = now
    return value


def _modules_state() -> dict[str, str]:
    """فحص سريع: كل ملف في app/brain فيه الدالة اللي المفروض تكون فيه."""
    try:
        from app.brain import sanity

        return sanity.check()
    except Exception:  # noqa: BLE001
        return {}


def _rag_enabled() -> bool:
    try:
        from app.brain import rag_chat

        return rag_chat.enabled()
    except Exception:  # noqa: BLE001
        return False


def _turn_debug_state() -> dict[str, object]:
    """آخر دور استرجاع: كام مقطع رجع وكام عدّى بوابة الصلة."""
    try:
        from app.brain import turn_debug

        return turn_debug.state()
    except Exception:  # noqa: BLE001
        return {}


async def _provider_usage_today() -> dict[str, int]:
    """استهلاك النهارده لكل مزوّد من دفتر الحصص — عشان يبان مين اتشال ليه.

    ١٦ ديسمبر ٢٠٢٦: groq كان ok 0 · fail 0 والسلسلة من غيره، والسبب إن
    `filter_chain` شاله لأن عدّاده اليومي وصل سقفه — وده مكانش ظاهر في /health.
    """
    try:
        from sqlalchemy import text

        async with engine.connect() as conn:
            rows = (
                await conn.execute(
                    text(
                        "SELECT provider, used FROM public.kemet_provider_usage "
                        "WHERE day = CURRENT_DATE"
                    )
                )
            ).fetchall()
        return {str(row[0]): int(row[1]) for row in rows}
    except Exception:  # noqa: BLE001 — الصحة مايوقعهاش حاجة
        return {}


def _providers_state(usage: dict[str, int] | None = None) -> dict[str, object]:
    """حالة المزوّدين من برّه: مين متاح، مين بيرفض، وعدّاد نجاح/فشل كل واحد."""
    try:
        from app import model_registry

        rows = model_registry.table()
        # سبب التخطي لازم يبان من برّه: «المزوّد مش بيتجرّب» كان سؤال مفتوح
        # كل مرة (١٦ ديسمبر ٢٠٢٦: groq بـok 0 · fail 0 والسلسلة بتقف).
        from app import circuit_breaker

        from app import provider_quota

        entries = {entry.key: entry for entry in model_registry.ordered()}
        spent = usage or {}
        providers = []
        for row in rows:
            key = row.get("key")
            model = str(row.get("model") or "")
            item = {k: row.get(k) for k in
                    ("key", "available", "verified", "ok", "fail", "status", "last_error")}
            # ليه المزوّد ده مش بيتجرّب؟ القاطع أو دفتر الحصص اليومي بيعدّوه من
            # غير ما يسجلوا محاولة، فالعدّاد لوحده مش بيقول السبب.
            entry = entries.get(key)
            try:
                cap = provider_quota.cap_for(entry)[0] if entry is not None else 0
            except Exception:  # noqa: BLE001
                cap = 0
            used = int(spent.get(key, 0))
            item["used_today"] = used
            item["daily_cap"] = cap
            blocked_until = float(getattr(entry, "blocked_until", 0.0) or 0.0)
            if blocked_until > time.time():
                item["blocked"] = "closed: " + str(getattr(entry, "blocked_reason", "") or "")[:80]
            elif circuit_breaker.is_open(key, model):
                item["blocked"] = "circuit"
            elif cap and used >= cap:
                item["blocked"] = "daily_cap"
            else:
                item["blocked"] = ""
            item["backoff_left"] = round(circuit_breaker.backoff_left(key, model), 1)
            providers.append(item)
        # السلسلة المعروضة = سلسلة الدرجة العادية (اللي الطلب بيمشي عليها
        # فعلًا)، مش كل مزوّد مسجّل. القراءتين المتضادتين في نفس الـendpoint
        # أسوأ من غياب الحقل. (١٦ ديسمبر ٢٠٢٦)
        from app import tiers

        # الدرجة نفسها (الخمسة المعلنين)، مش المزوّدين الزيادة اللي بيلزقوا
        # في آخر السلسلة.
        available_keys = {entry.key for entry in tiers.chain("standard")}
        graded = [key for key in tiers.TIERS["standard"]["keys"] if key in available_keys]
        return {
            "chain": graded,
            "chain_tier": "standard",
            "registered": [row["key"] for row in rows if row.get("available")],
            "providers": providers,
        }
    except Exception as exc:  # noqa: BLE001 — الصحة مايوقعهاش حاجة
        return {"error": type(exc).__name__}


def _last_app_failure() -> dict[str, object]:
    """Where the last app-chat failure came from, for diagnosis from outside."""
    try:
        from app.brain.drafting import LAST_APP_FAILURE

        return dict(LAST_APP_FAILURE)
    except Exception:  # noqa: BLE001
        return {}


def _study_lane() -> list[str]:
    """The models that may answer a study question."""
    try:
        from app import model_registry

        return model_registry.study_lane_models()
    except Exception:  # noqa: BLE001
        return []


def _verified_models() -> list[dict[str, object]]:
    """The models measured answering a real question, fastest first."""
    try:
        from app import model_registry

        return model_registry.verified_models()
    except Exception:  # noqa: BLE001 — الفحص مايقعش عشان رقم إحصائي
        return []


def _registry_last_ok() -> dict[str, object]:
    """The last provider and model that answered, for the health payload."""
    try:
        from app import model_registry

        return dict(model_registry.LAST_OK)
    except Exception:  # noqa: BLE001 — الفحص مايقعش عشان رقم إحصائي
        return {}


@app.exception_handler(Exception)
async def _record_unhandled(request, exc):  # noqa: ANN001
    """Record any unhandled exception so it can be read from outside.

    A 500 on «اسمي ايه؟» leaves nothing behind for the person asking and
    nothing readable for us when the route's own wrapper never runs. This
    keeps the type, the message and the frames. (١٨ ديسمبر ٢٠٢٦)
    """
    from app.brain.drafting import _note_app_failure

    _note_app_failure(exc)
    logger.exception("unhandled: %s on %s", type(exc).__name__, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": type(exc).__name__, "error": str(exc)[:300]},
    )


@app.get("/health/auto-reply", tags=["system"])
async def health_auto_reply(session=Depends(get_session)) -> dict[str, object]:
    """هل الردود الآلية رايحة لشات صاحب الحساب نفسه؟

    الاعتماد التلقائي لمسودة راجعة لشات صاحبه (`_auto_approve_own_chat`) بيشتغل
    بس لو `KEMET_AUTO_REPLY_CHAT_ID` مطابق للمستلم المسجّل. لو مش مطابق، أي
    مسودة — ومنها ملف التطبيق — بتقعد مستنية موافقة يدوية.
    (١٩ ديسمبر ٢٠٢٦ — الملف ماكانش بيوصل، والاحتمال الأول كان الرقم مش مطابق.)

    الأرقام نفسها مايخرجوش: الشاشة بتقول متظبّط ولا لأ، ومطابق ولا لأ، وطول الرقم.
    """
    configured = str(getattr(settings, "auto_reply_chat_id", "") or "").strip()
    recipient = None
    try:
        result = await session.execute(text(
            "SELECT provider_recipient_id FROM public.kemet_trusted_recipients "
            "WHERE provider = 'telegram' AND revoked_at IS NULL "
            "ORDER BY created_at DESC LIMIT 1"
        ))
        row = result.first()
        recipient = str(row[0]).strip() if row else None
    except Exception:  # noqa: BLE001 — التشخيص مايوقعش الصحة
        await session.rollback()
        recipient = None
    return {
        "configured": bool(configured),
        "configured_digits": len(configured),
        "telegram_recipient_known": recipient is not None,
        "matches_telegram_recipient": bool(configured and recipient and configured == recipient),
    }


@app.get("/health/delivery-queue", tags=["system"])
async def health_delivery_queue(session=Depends(get_session), limit: int = 8) -> dict[str, object]:
    """هل خرج الملف المُجدول فعلاً، وإذا لم يخرج فما قال المزوّد؟

    endpoint للقراءة فقط: لا نص رسالة ولا أي معرّف مستلم يخرج من الخدمة.
    """
    limit = max(1, min(limit, 20))
    try:
        rows_result = await session.execute(
            text(
                "SELECT provider, message_kind, status, delivery_outcome, "
                "COALESCE(defer_count, 0) AS defer_count, "
                "left(COALESCE(last_error, ''), 200) AS last_error, "
                "provider_message_id, "
                "created_at::text AS created_at, updated_at::text AS updated_at "
                "FROM public.kemet_connector_outbox "
                "ORDER BY created_at DESC "
                "LIMIT :limit"
            ),
            {"limit": limit},
        )
        rows = [dict(row._mapping) for row in rows_result.all()]
        events_result = await session.execute(
            text(
                "SELECT outbox_id::text AS outbox_id, provider, event_type, "
                "provider_message_id, "
                "event_payload ->> 'file_id' AS file_id, "
                "event_payload ->> 'file_size' AS file_size, "
                "occurred_at::text AS occurred_at "
                "FROM public.kemet_delivery_events "
                "ORDER BY occurred_at DESC "
                "LIMIT :limit"
            ),
            {"limit": limit},
        )
        events = [dict(row._mapping) for row in events_result.all()]

        counts_result = await session.execute(
            text(
                "SELECT provider, status, count(*) AS rows "
                "FROM public.kemet_connector_outbox "
                "GROUP BY provider, status "
                "ORDER BY provider, status"
            )
        )
        counts = [dict(row._mapping) for row in counts_result.all()]

        return {"rows": rows, "counts": counts, "events": events, "limit": limit}
    except Exception as exc:
        # noqa: BLE001
        await session.rollback()
        return {"rows": [], "counts": [], "error": type(exc).__name__}


@app.get("/health/memory", tags=["system"])
async def health_memory(session=Depends(get_session)) -> dict[str, object]:
    """تحقق من أن خط الذاكرة يعمل: عدد الحقائق والملخصات فقط، دون أي نص أو معرّف."""
    own_chat = str(getattr(settings, "auto_reply_chat_id", "") or "").strip()
    result: dict[str, object] = {
        "facts_total": 0,
        "fact_owners": 0,
        "summaries_total": 0,
        "summary_owners": 0,
        "newest_summary_at": None,
        "own_chat_configured": bool(own_chat),
        "own_facts": None,
        "own_summaries": None,
    }
    try:
        facts_row = (await session.execute(text("SELECT count(*) AS facts, count(DISTINCT user_id) AS owners FROM public.kemet_user_facts"))).mappings().one()
        summaries_row = (await session.execute(text("SELECT count(*) AS summaries, count(DISTINCT user_id) AS owners, max(updated_at)::text AS newest FROM public.kemet_session_summaries"))).mappings().one()
        result["facts_total"] = facts_row["facts"]
        result["fact_owners"] = facts_row["owners"]
        result["summaries_total"] = summaries_row["summaries"]
        result["summary_owners"] = summaries_row["owners"]
        result["newest_summary_at"] = summaries_row["newest"]
        if own_chat:
            own_row = (await session.execute(text("SELECT (SELECT count(*) FROM public.kemet_user_facts f WHERE f.user_id IN (SELECT owner_id::text FROM public.kemet_trusted_recipients WHERE provider = 'telegram' AND revoked_at IS NULL AND provider_recipient_id = :own_chat)) AS own_facts, (SELECT count(*) FROM public.kemet_session_summaries s WHERE s.user_id IN (SELECT owner_id::text FROM public.kemet_trusted_recipients WHERE provider = 'telegram' AND revoked_at IS NULL AND provider_recipient_id = :own_chat)) AS own_summaries"), {"own_chat": own_chat})).mappings().one()
            result["own_facts"] = own_row["own_facts"]
            result["own_summaries"] = own_row["own_summaries"]
        return result
    except Exception as exc:
        await session.rollback()
        result["facts_total"] = 0
        result["fact_owners"] = 0
        result["summaries_total"] = 0
        result["summary_owners"] = 0
        result["newest_summary_at"] = None
        result["own_facts"] = None
        result["own_summaries"] = None
        result["error"] = type(exc).__name__
        return result


@app.get("/health/answer-cache", tags=["system"])
async def health_answer_cache(session=Depends(get_session), hours: int = 168) -> dict[str, object]:
    """كاش الإجابات يعمل في وضع الظل ولا يخدم شيئًا، وهذه الأرقام هي اللي تقرر إن تفعيل الخدمة يستحق أم لا.

    لا يخرج أي نص سؤال من الخدمة (19 December 2026).
    """
    hours = max(1, min(720, hours))
    try:
        from app.brain import answer_cache

        result = await answer_cache.stats(session, hours=hours)
        # الأرقام الكلية مغلوبة بحملة الاختبارات، فشريحة صاحب الحساب بتتحسب
        # لوحدها عشان القرار يبقى على ترافيكه هو. (١٩ ديسمبر ٢٠٢٦)
        own_chat = str(
            getattr(settings, "auto_reply_chat_id", "") or ""
        ).strip()
        owner_row = None
        if own_chat:
            owner_row = (
                await session.execute(
                    text(
                        "SELECT owner_id "
                        "FROM public.kemet_trusted_recipients "
                        "WHERE provider = 'telegram' "
                        "AND revoked_at IS NULL "
                        "AND provider_recipient_id = :own_chat"
                    ),
                    {"own_chat": own_chat},
                )
            ).first()
        result["owner"] = (
            await answer_cache.owner_stats(
                session, owner_id=owner_row[0], hours=hours
            )
            if owner_row is not None
            else None
        )
        return result
    except Exception as exc:
        await session.rollback()
        return {"error": type(exc).__name__, "hours": hours}


@app.get("/health/tool-choice", tags=["system"])
async def health_tool_choice(session=Depends(get_session)) -> dict[str, object]:
    """الخطوة بتختار في وضع الظل ومابتشغّلش أدوات؛ دي عدّادات القرارات عشان المقارنة تبقى مقاسة مش محسوبة في اللوج (١٩ ديسمبر ٢٠٢٦)."""
    try:
        # الجدول بيتعمل عند أول اختيار؛ النقطة دي بتتأكد منه الأول عشان
        # ماترجعش خطأ قبل ما أول تيرن يتقاس. (١٩ ديسمبر ٢٠٢٦)
        from app.brain import tool_choice as _tool_choice

        await _tool_choice.ensure_table(session)
        totals_row = (await session.execute(
            text(
                "SELECT count(*) AS rows, "
                "count(*) FILTER (WHERE created_at >= now() - interval '24 hours') AS last_day, "
                "count(*) FILTER (WHERE picked IS NOT NULL AND heuristic IS NULL) AS model_only, "
                "count(*) FILTER (WHERE picked IS NOT NULL AND heuristic IS NOT NULL) AS both, "
                "count(*) FILTER (WHERE picked IS NULL AND heuristic IS NOT NULL) AS heuristic_only, "
                "count(*) FILTER (WHERE picked IS NULL AND heuristic IS NULL) AS neither "
                "FROM public.kemet_tool_choice_shadow"
            )
        )).mappings().first()
        totals = dict(totals_row) if totals_row else {}

        recent_rows = (await session.execute(
            text(
                "SELECT picked, heuristic, provider, created_at::text AS created_at "
                "FROM public.kemet_tool_choice_shadow "
                "ORDER BY created_at DESC "
                "LIMIT 8"
            )
        )).mappings().all()
        recent = [dict(row) for row in recent_rows]

        return {"totals": totals, "recent": recent, "shadow": True}
    except Exception as exc:
        try:
            await session.rollback()
        except Exception:
            pass
        return {"totals": {}, "recent": [], "error": type(exc).__name__}


@app.get("/health/tool-permissions", tags=["system"])
async def health_tool_permissions(session=Depends(get_session)) -> dict[str, object]:
    """أرقام بوابة الصلاحيات: كام سؤال مفتوح، وكام إذن فعّال، وآخر الطلبات. مفيش تشغيل أداة هنا (١٩ ديسمبر ٢٠٢٦)."""
    from app import tool_permissions_health as _tph

    return await _tph.snapshot(session)



def _image_gen_enabled() -> bool:
    """الرسم متظبّط ولا لأ — من غير ما نطلّع أي مفتاح."""
    try:
        from app import image_gen

        return bool(image_gen.enabled(settings))
    except Exception:  # noqa: BLE001 — التشخيص مايوقعش الصحة
        return False

@app.get("/health", tags=["system"])
async def health(lite: bool = False) -> dict[str, object]:
    """الفحص الكامل، ومسار خفيف `?lite=1` للتحقق من الهاش بس."""
    if lite:
        return {
            "status": "ok",
            "uptime_seconds": int(time.monotonic() - _PROCESS_START),
            "commit": _build_commit(),
            "code": code_hash(),
            # آخر مزوّد وموديل رد: من غيره كل رقم في الحملة منسوب للسلسلة
            # مش لموديل. (١٨ ديسمبر ٢٠٢٦)
            "last_model": dict(_registry_last_ok()),
            "verified_models": _verified_models(),
            "study_lane": _study_lane(),
            "last_app_failure": _last_app_failure(),
            "build": {
                "platform": (os.getenv("RAILWAY_GIT_COMMIT_SHA")
                             or os.getenv("SOURCE_VERSION") or "").strip(),
                "override": (os.getenv("KEMET_BUILD_COMMIT") or "").strip(),
            },
        }
    # The switch state is reported here so a running build can be checked
    # from outside, without a shell in the container.
    return {
        "status": "ok",
        # عمر العملية بالثواني: لو رجع صغير كل مرة يبقى فيه restart loop،
        # ولو ثبت يبقى الـ502 اللي الطلبة شافوه كان نافذة نشر مش انهيار.
        "uptime_seconds": int(time.monotonic() - _PROCESS_START),
        "application": settings.app_name,
        "unified_channels": bool(getattr(settings, "unified_channels", False)),
        # شات صاحب الحساب متظبط ولا لأ: البوابة على مسار الإرسال بتستثنيه،
        # ولو الإعداد فاضي كل إرسال تيليجرام بيطلب تذكرة. القيمة نفسها
        # ماتطلعش، صح/غلط بس. (١٩ ديسمبر ٢٠٢٦)
        # مفتاح الرسم: لو مقفول، «ارسملي» بيرجع وصف بالكلام مش صورة. القيمة
        # نفسها (المفتاح/التوكن) ماتطلعش، الحالة بس. (١٩ ديسمبر ٢٠٢٦.)
        "image_gen_enabled": _image_gen_enabled(),
        "telegram_own_chat_configured": bool(
            str(getattr(settings, "auto_reply_chat_id", "") or "").strip()
        ),
        "commit": _build_commit(),
        # A hash of the source that is actually running. The commit says a
        # deploy happened; this says what it contained.
        "code": code_hash(),
        # Both values, so a disagreement is visible instead of silently
        # resolved: "platform" is what the host attests, "override" is what
        # someone set by hand.
        "build": {
            "platform": (os.getenv("RAILWAY_GIT_COMMIT_SHA") or os.getenv("SOURCE_VERSION") or "").strip(),
            "override": (os.getenv("KEMET_BUILD_COMMIT") or "").strip(),
        },
        # توقيع البرومبت: أي نسخة من التعليمات هي اللي ردّت، وبصمة لكل قسم.
        "prompt": _prompt_signature(),
        # أحجام الداتابيز والفهارس — القرار «نحمّل كله ولا نختار» محتاج رقم.
        "db": await _db_size(),
        "providers": _providers_state(await _provider_usage_today()),
        "last_turn": _turn_debug_state(),
        "modules": _modules_state(),
        "rag_flag": {"enabled": _rag_enabled(), "value": os.environ.get("KEMET_CHAT_RAG", "")},
        "groq_models": await _groq_models(),
    }


_PROBE_CACHE: dict[str, object] = {"at": 0.0, "value": None}
_PROBE_TTL = 300.0


async def _probe_providers() -> list[dict]:
    """جدول المزوّدين: مين بيرد فعلاً، بكام ثانية، وبأي خطأ.

    ١٦ ديسمبر ٢٠٢٦ — أحمد طلب بلا حدود، والبلا حدود مش ممكن بمزوّد واحد
    بسقف ١٠٠/يوم. الجدول ده هو اللي بيقول أي مزوّد مجاني بيقبل ترافيك من
    سيرفر فعلاً، وبأي سقف — بدل ما نفترض.
    """
    from app import model_registry

    rows: list[dict] = []
    for entry in model_registry.usable():
        started = time.monotonic()
        verdict = {"key": entry.key, "model": entry.model, "ok": False,
                   "seconds": 0.0, "error": ""}
        try:
            provider = model_registry.build(entry)
            text = ""
            async for piece in provider.stream([{"role": "user", "text": "مرحبا"}]):
                text += str(piece or "")
                if len(text) > 20:
                    break
            verdict["ok"] = bool(text.strip())
            verdict["sample"] = text.strip()[:40]
        except Exception as exc:  # noqa: BLE001 — الفحص مايوقّعش الصحة
            verdict["error"] = (type(exc).__name__ + ": " + str(exc))[:200]
        verdict["seconds"] = round(time.monotonic() - started, 2)
        rows.append(verdict)
    return rows


@app.get("/health/providers/probe", tags=["system"])
async def provider_probe(key: str = "") -> dict[str, object]:
    """فحص حي لكل مزوّد متاح — محمي بمفتاح أو بهاش النسخة، ومحدود كل ٥ دقايق."""
    expected = (os.getenv("KEMET_PROBE_KEY") or "").strip()
    commit = _build_commit()
    if not (key and (key == expected or (commit and key == commit))):
        return {"error": "forbidden", "how": "?key=<KEMET_PROBE_KEY أو هاش النسخة>"}
    now = time.monotonic()
    cached = _PROBE_CACHE.get("value")
    if cached and now - float(_PROBE_CACHE.get("at") or 0.0) < _PROBE_TTL:
        return {"cached": True, "rows": cached}
    rows = await _probe_providers()
    _PROBE_CACHE.update({"at": now, "value": rows})
    return {"cached": False, "commit": commit, "rows": rows}


@app.get("/health/search", tags=["system"])
async def search_probe(q: str = "", k: int = 8) -> dict[str, object]:
    """فحص استرجاع: أعلى المقاطع للسؤال، بصفحاتها وترتيبها.

    ١٦ ديسمبر ٢٠٢٦ — عشان نفرّق بين «الاسترجاع مالقاش الصفحة» و«المطابقة
    رفضت الصفحة». الأول رقمه هنا، والتاني في الرد النهائي.
    """
    if not q.strip():
        return {"error": "q مطلوب"}
    from app.brain import retrieval

    try:
        async with SessionFactory() as session:
            hits = await retrieval.search(session, q, max(1, min(int(k), 20)),
                                          include_internal=True)
        return {"query": q, "count": len(hits),
                "hits": [{"doc_id": h.get("doc_id"), "page": h.get("page"),
                          "rank": round(float(h.get("rank") or 0.0), 3),
                          "coverage": round(float(h.get("coverage") or 0.0), 2),
                          "body": str(h.get("body") or "")[:80]} for h in hits]}
    except Exception as exc:  # noqa: BLE001
        return {"error": type(exc).__name__ + ": " + str(exc)[:200]}


@app.get("/health/image-quota", tags=["system"])
async def image_quota_state() -> dict[str, object]:
    """عدّاد الرسم النهاردة: كام صورة اترسمت وكام مستخدم، وحد كل مستخدم."""
    from app import image_quota

    try:
        async with SessionFactory() as session:
            return await image_quota.stats(session)
    except Exception as exc:  # noqa: BLE001
        return {"error": type(exc).__name__ + ": " + str(exc)[:200]}


@app.get("/health/books", tags=["system"])
async def books_state() -> dict[str, object]:
    """حضور الكتب في `book_text`: كم صف لكل كتاب، وفيه تكرار ولا لأ.

    ١٦ ديسمبر ٢٠٢٦ — خط الكتب بقى يوصل من أكتر من مسار، والتكرار بيخلّي
    كيميت يستشهد بنفس الفقرة مرتين كمصدرين. الفحص ده قبل أي تحميل.
    """
    from sqlalchemy import text

    try:
        async with engine.connect() as conn:
            per_book = (
                await conn.execute(
                    text(
                        "SELECT split_part(doc_id, ':', 2) AS book,"
                        " count(*) AS rows, count(DISTINCT page) AS pages"
                        " FROM public.kemet_documents"
                        " WHERE doc_id LIKE 'book-text:%'"
                        " GROUP BY 1 ORDER BY 2 DESC"
                    )
                )
            ).fetchall()
            dupes = (
                await conn.execute(
                    text(
                        "SELECT count(*) FROM ("
                        "  SELECT md5(body) AS h, page FROM public.kemet_documents"
                        "  WHERE doc_id LIKE 'book-text:%'"
                        "  GROUP BY 1, 2 HAVING count(DISTINCT doc_id) > 1) AS d"
                    )
                )
            ).scalar_one()
            total = (
                await conn.execute(
                    text("SELECT count(*) FROM public.kemet_documents"
                         " WHERE doc_id LIKE 'book-text:%'")
                )
            ).scalar_one()
        books = {}
        for row in per_book:
            key = str(row[0] or "")
            parts = key.rsplit("_", 2)
            name = parts[0] if len(parts) == 3 and parts[1].isdigit() else key
            bucket = books.setdefault(name, {"rows": 0, "pages": 0})
            bucket["rows"] += int(row[1])
            bucket["pages"] += int(row[2])
        return {"total_book_text": int(total), "duplicate_page_groups": int(dupes),
                "books": books}
    except Exception as exc:  # noqa: BLE001 — الصحة مايوقعهاش حاجة
        return {"error": type(exc).__name__ + ": " + str(exc)[:200]}


@app.get("/health/ready", tags=["system"])
async def readiness() -> dict[str, str]:
    await check_database_connection()

    return {
        "status": "ready",
        "database": "connected",
    }


# ---------------------------------------------------------------------
# Static PWA (mounted last: it owns "/" and must not shadow /health)
# ---------------------------------------------------------------------

mount_pwa(app)

"""تسخين عدّاد تكرار الكلمات مرة واحدة بدل ما أول طالب يدفع التمن.

١٧ ديسمبر ٢٠٢٦: القياس الحي على دُفعة عشر أسئلة — الكلمات المحفوظة بتتكلف
٢٤٨–٦٧٥ مللي، وأي سؤال بيجيب كلمات جديدة بيدفع ٣٫٨–٧٫٣ ثانية يحسبها. الحل
مش إعادة تصميم: نعدّ الكوربس كله مرة واحدة بـ`ts_stat` (مسحة واحدة على عمود
الـtsvector) ونكتب النتيجة في `kemet_term_df`.

بيشتغل في الخلفية بعد أول طلب في العملية، مرة واحدة، وبس لو الجدول فاضي أو
قديم. مش على مسار الطلب.
"""

from __future__ import annotations

import asyncio
import logging

from sqlalchemy import text

logger = logging.getLogger(__name__)

# سقف عمر العدادات قبل ما يتعاد التسخين (نفس TTL اللي في retrieval).
TTL_HOURS = 24
_warming = False
_done = False


async def _stale(session) -> bool:
    """الجدول فاضي أو أقدم من الـTTL؟ (المقارنة في بايثون — أنظف للدرايفر.)"""
    from datetime import datetime, timedelta, timezone

    row = (await session.execute(text(
        "SELECT count(*) AS n, max(computed_at) AS last FROM public.kemet_term_df"
    ))).mappings().first()
    if not row or int(row["n"] or 0) == 0:
        return True
    last = row["last"]
    if last is None:
        return True
    if last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)
    if last < datetime.now(timezone.utc) - timedelta(hours=TTL_HOURS):
        return True
    # ١٨ ديسمبر ٢٠٢٦ — الكوربس اتغيّر؟ الفوكابلاري بقى قديم حتى لو لسه طازة
    # بالساعة، والبحث بيسيب الأذرع كلها (مايصفيش) لحد ما يتعاد بناؤه.
    return (await _corpus_version(session)) != (await _vocab_version(session))


async def _corpus_version(session) -> str:
    """إصدار المحتوى الحالي — نفس اللي `curriculum` بيسجّله بعد التحميل."""
    try:
        value = (await session.execute(text(
            "SELECT version FROM public.kemet_content_version "
            "WHERE name = 'lesson_chunks'"))).scalar()
        return str(value or "")
    except Exception:  # noqa: BLE001 — الجدول لسه ماجاش
        return ""


async def _vocab_version(session) -> str:
    """الإصدار اللي الفوكابلاري اتبنى عليه."""
    try:
        value = (await session.execute(text(
            "SELECT version FROM public.kemet_content_version "
            "WHERE name = 'term_df'"))).scalar()
        return str(value or "")
    except Exception:  # noqa: BLE001
        return ""


async def _save_vocab_version(session) -> None:
    """يسجّل إن الفوكابلاري ده مبني على إصدار المحتوى الحالي."""
    version = await _corpus_version(session)
    if not version:
        return
    try:
        await session.execute(text(
            "CREATE TABLE IF NOT EXISTS public.kemet_content_version ("
            "name text PRIMARY KEY, version text NOT NULL, "
            "updated_at timestamptz NOT NULL DEFAULT now())"))
        await session.execute(text(
            "INSERT INTO public.kemet_content_version (name, version) "
            "VALUES ('term_df', :v) "
            "ON CONFLICT (name) DO UPDATE SET version = :v, updated_at = now()"),
            {"v": version})
        await session.commit()
    except Exception as error:  # noqa: BLE001 — التسجيل تحسين، مش شرط
        logger.warning("vocab version write failed: %s", error)
        await session.rollback()


async def warm(session) -> int:
    """يعدّ الكلمات كلها مرة واحدة ويكتبها. يرجّع عدد الصفوف المكتوبة."""
    rows = await session.execute(text(
        "SELECT word, ndoc FROM ts_stat("
        "'SELECT tsv FROM public.kemet_documents')"
    ))
    pairs = [(str(word), int(ndoc)) for word, ndoc in rows.fetchall() if word]
    if not pairs:
        return 0
    for start in range(0, len(pairs), 500):
        batch = pairs[start:start + 500]
        await session.execute(
            text(
                "INSERT INTO public.kemet_term_df (term, doc_count, computed_at) "
                "SELECT t.term, t.n, now() FROM unnest(CAST(:terms AS text[]), "
                "     CAST(:counts AS integer[])) AS t(term, n)"
                " ON CONFLICT (term) DO UPDATE SET doc_count = EXCLUDED.doc_count, "
                "   computed_at = EXCLUDED.computed_at"
            ),
            {"terms": [term for term, _ in batch],
             "counts": [count for _, count in batch]},
        )
    await session.commit()
    await _save_vocab_version(session)
    return len(pairs)


async def warm_if_stale(session_factory) -> None:
    """يشتغل في الخلفية: مرة واحدة لكل عملية، وبس لو الجدول فاضي أو قديم."""
    global _warming, _done
    if _warming or _done:
        return
    _warming = True
    try:
        async with session_factory() as session:
            if not await _stale(session):
                _done = True
                return
            written = await warm(session)
            logger.info("term df warmed: %s rows", written)
            _done = True
    except Exception as exc:  # noqa: BLE001 — التسخين تحسين، مش شرط للبحث
        logger.warning("term df warm failed: %s", exc)
        try:
            await session.rollback()
        except Exception:  # noqa: BLE001
            pass
    finally:
        _warming = False


def schedule(session_factory) -> None:
    """يبدأ التسخين في الخلفية من غير ما يستنى."""
    try:
        asyncio.get_running_loop().create_task(warm_if_stale(session_factory))
    except RuntimeError:  # noqa: BLE001 — مفيش loop (اختبار متزامن)
        pass

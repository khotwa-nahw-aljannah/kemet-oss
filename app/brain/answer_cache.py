"""كاش الإجابات — المرحلة الأولى: shadow.

المواصفات (`kemet-answer-cache-spec-v1.4.md`) بتقول: قِس نسبة التكرار الأول،
من غير ما تخدم حاجة. فالموديول ده في وضع shadow بيسجّل بس: بيحسب مفتاح
السؤال وملفه الشخصي، ويكتب صف في `kemet_answer_cache_lookups`. مفيش قراءة،
مفيش خدمة، مفيش تغيير في أي رد.

المفتاح: `repeat_detector.fingerprint` زي ما هو (تطبيع عربي + sha256) — مش
تطبيع تاني. (مواصفات §1.)
"""

from __future__ import annotations

import os

from sqlalchemy import text

from app.brain import repeat_detector

# off = مفيش تسجيل · shadow = تسجيل بس · serve = بيخدم من الكاش.
MODE = os.environ.get("KEMET_ANSWER_CACHE", "shadow")
# أقل عدد كلمات محتوى: سؤال من كلمة واحدة مالوش مفتاح. (مواصفات §1.)
MIN_CONTENT_WORDS = 3
# أطول سؤال نقبله كمفتاح — نفس سقف الإدخال في التطبيق.
MAX_KEY_CHARS = 2000

# كلمات بتخلّي السؤال «متغيّر» (سعر/وقت/جو) — مايتخدمنش أبدًا. (مواصفات §3.3.)
VOLATILE_WORDS = (
    "بكام", "السعر", "سعر", "النهاردة", "دلوقتي", "امتى", "موعد", "بكرة",
    "الأسبوع ده", "ساعة كام", "الجو", "الطقس",
)


def key_of(question: str) -> str:
    return repeat_detector.fingerprint(question)


def normalised(question: str) -> str:
    return repeat_detector.normalise_arabic(question)


def storable(question: str) -> bool:
    """السؤال يصلح مفتاح؟ (طويل/قصير/فاضي = لأ)"""
    body = str(question or "").strip()
    if not body or len(body) > MAX_KEY_CHARS:
        return False
    words = [w for w in normalised(body).split() if len(w) > 1]
    return len(words) >= MIN_CONTENT_WORDS


def looks_volatile(question: str) -> bool:
    body = normalised(question)
    return any(word in body for word in VOLATILE_WORDS)


def must_bypass(question: str) -> bool:
    """السؤال ده إجابته بتتغيّر (سعر · رقم حي · موعد · جو) ⇒ الكاش يتخطّاه.

    ١٧ ديسمبر ٢٠٢٦ — قرار الوالد: الحالات الحيّة ما تتخدمنش من الكاش أبدًا،
    والقاعدة دي مكتوبة كتست مش كتعليق. كل كاشف موجود بيتنادى (السعر، الأرقام
    الحية، الفترات الزمنية) وبعدهم قائمة كلمات للوقت والجو.
    """
    if looks_volatile(question):
        return True
    try:
        from app.brain import sourcing

        if sourcing.question_profile(question).intent == "price":
            return True
    except Exception:  # noqa: BLE001 — الكاشف وقع؟ قائمة الكلمات كفاية
        pass
    try:
        from app import web_search

        if web_search.wants_numbers(question):
            return True
    except Exception:  # noqa: BLE001
        pass
    try:
        from app.brain import followup

        if followup.periods_named(question):
            return True
    except Exception:  # noqa: BLE001
        pass
    return False


def profile_of(question: str) -> dict:
    """ملف السؤال اللي لازم يطابق عشان الصف يتخدم. (مواصفات §5.1.)

    أي حقل مش قادرين نحسبه بيرجّع `None` — والسؤال ساعتها بياخد مساره
    العادي، مش تخمين.
    """
    profile = {"sharia": None, "live": None, "mode": ""}
    try:
        from app.brain import sourcing

        profile["live"] = sourcing.question_profile(question).intent == "price"
    except Exception:  # noqa: BLE001 — مش قادر أحسبها؟ تبقى None
        profile["live"] = None
    try:
        # شكل السؤال الشرعي من السؤال لوحده (من غير مقاطع): نفس اللي
        # sharia_gate بيعمله قبل ما المقاطع توصل.
        from app.brain import sharia_gate

        profile["sharia"] = bool(sharia_gate.classify(question).get("religious"))
    except Exception:  # noqa: BLE001
        profile["sharia"] = None
    try:
        from app.brain import rag_chat

        profile["mode"] = "school" if rag_chat.is_school_shaped(question) else "general"
    except Exception:  # noqa: BLE001
        profile["mode"] = ""
    return profile


async def log_lookup(session, owner_id, question: str, subject: str = "",
                     outcome: str = "") -> int | None:
    """يسجّل نظرة واحدة. في shadow مابيقراش ومابيخدمش."""
    if MODE == "off" or not storable(question):
        return None
    profile = profile_of(question)
    if must_bypass(question):
        # الحالات الحيّة بتتسجل كـ«متحصلش» عشان الرقم يبان في التقرير.
        outcome = "blocked_by:volatile"
    if outcome == "":
        outcome = "shadow_would_hit" if await _seen_before(
            session, key_of(question), profile) else "shadow_miss"
    row = await session.execute(
        text(
            "INSERT INTO public.kemet_answer_cache_lookups "
            "(owner_id, question_key, outcome, subject, profile_mode) "
            "VALUES (:owner, :key, :outcome, :subject, :mode) RETURNING id"
        ),
        {"owner": owner_id, "key": key_of(question), "outcome": outcome,
         "subject": str(subject or "")[:80],
         "mode": str(profile.get("mode") or "")},
    )
    # الرقم بيتقرا **قبل** الـcommit: بعده النتيجة بتتقفل وscalar_one بترمي،
    # فالسطر اليومي كان بيطلع صفر لمزوّدين مكانوش صفر. (١٧ ديسمبر ٢٠٢٦.)
    try:
        lookup_id = int(row.scalar_one())
    except Exception:  # noqa: BLE001
        lookup_id = None
    await session.commit()
    return lookup_id


async def _seen_before(session, key: str, profile: dict) -> bool:
    """نفس المفتاح اتسجل قبل كده؟ (ده اللي بيتحسب «كان هيتحصل» في shadow)."""
    row = await session.execute(
        text(
            "SELECT 1 FROM public.kemet_answer_cache_lookups "
            "WHERE question_key = :key AND profile_mode = :mode LIMIT 1"
        ),
        {"key": key, "mode": str(profile.get("mode") or "")},
    )
    return row.first() is not None


async def stats(session, hours: int = 24) -> dict:
    """الأرقام اللي المواصفات بتطلبها: نظرات، مفاتيح مختلفة، ونسبة التكرار."""
    window = f"{int(hours)} hours"
    totals = (await session.execute(text(
        "SELECT count(*) AS lookups, count(DISTINCT question_key) AS keys,"
        " count(*) FILTER (WHERE outcome = 'shadow_would_hit') AS repeats"
        " FROM public.kemet_answer_cache_lookups"
        f" WHERE created_at >= now() - interval '{window}'"))).mappings().first()
    by_subject = (await session.execute(text(
        "SELECT subject, count(*) AS lookups,"
        " count(*) FILTER (WHERE outcome = 'shadow_would_hit') AS repeats"
        " FROM public.kemet_answer_cache_lookups"
        f" WHERE created_at >= now() - interval '{window}'"
        " GROUP BY subject ORDER BY lookups DESC LIMIT 10"))).mappings().all()
    lookups = int(totals["lookups"] or 0)
    repeats = int(totals["repeats"] or 0)
    stored = (await session.execute(text(
        "SELECT count(*) AS rows, count(*) FILTER (WHERE status = 'model') AS model_rows"
        " FROM public.kemet_answer_cache"))).mappings().first()
    return {
        "mode": MODE,
        "window_hours": int(hours),
        "lookups": lookups,
        "distinct_questions": int(totals["keys"] or 0),
        "would_hit": repeats,
        "repeat_rate": round(repeats / lookups, 3) if lookups else None,
        "stored_rows": int(stored["rows"] or 0),
        "stored_model_answers": int(stored["model_rows"] or 0),
        "by_subject": [dict(row) for row in by_subject],
    }


# ---------------------------------------------------------------- التخزين
SERVABLE_STATUSES = ("book_quote", "extractive", "model", "general")
REFUSAL_STATUSES = ("refused", "i3rab_no_source", "sharia_no_source",
                    "no_passage_in_subject", "no_name_in_source", "repeat",
                    "too_long", "limited", "timeout", "in_flight",
                    "provider_unavailable", "provider_quota", "name_blocked",
                    "took_too_long", "failed")
SHARIA_SERVABLE = ("book_quote", "extractive")


async def store(session, owner_id, question: str, answer: str, status: str,
                *, subject: str = "", book: str = "", page=None,
                person_specific: bool = False, model: str = "",
                provider_class: str = "") -> bool:
    """يكتب صف كاش بعد ما كل البوابات عدّت. False = ما اتكتبش."""
    if MODE == "off" or not storable(question):
        return False
    if not str(answer or "").strip():
        return False
    if str(status or "") in REFUSAL_STATUSES:
        return False
    if must_bypass(question):
        return False
    profile = profile_of(question)
    if profile.get("sharia") is None or profile.get("live") is None or not profile.get("mode"):
        return False
    from app.brain import versions

    await session.execute(
        text(
            "INSERT INTO public.kemet_answer_cache "
            "(question_norm, question_key, answer, status, book, page, subject,"
            " owner_id, person_specific, volatile, profile_sharia, profile_live,"
            " profile_mode, prompt_version, gate_version, model, provider_class) "
            "VALUES (:norm, :key, :answer, :status, :book, :page, :subject,"
            " :owner, :personal, false, :sharia, :live, :mode, :pv, :gv, :model, :cls) "
            "ON CONFLICT (question_key) DO NOTHING"
        ),
        {"norm": normalised(question), "key": key_of(question), "answer": answer,
         "status": str(status or ""), "book": str(book or ""), "page": page,
         "subject": str(subject or "")[:80], "owner": owner_id,
         "personal": bool(person_specific), "sharia": bool(profile["sharia"]),
         "live": bool(profile["live"]), "mode": profile["mode"],
         "pv": versions.prompt_version(), "gv": versions.gate_version(),
         "model": str(model or "")[:120], "cls": str(provider_class or "")[:20]},
    )
    await session.commit()
    return True


def row_is_servable(row: dict, owner_id, profile: dict) -> bool:
    """§3 + §5.1: الصف ده يتحصل للطالب ده في اللحظة دي؟"""
    if not row:
        return False
    status = str(row.get("status") or "")
    if status in REFUSAL_STATUSES or status not in SERVABLE_STATUSES:
        return False
    if row.get("volatile"):
        return False
    if profile.get("sharia") is None or profile.get("live") is None or not profile.get("mode"):
        return False
    if bool(row.get("profile_sharia")) != bool(profile["sharia"]):
        return False
    if bool(row.get("profile_live")) != bool(profile["live"]):
        return False
    if str(row.get("profile_mode") or "") != str(profile["mode"]):
        return False
    if row.get("person_specific") and str(row.get("owner_id") or "") != str(owner_id or ""):
        return False
    if profile["sharia"] and status not in SHARIA_SERVABLE:
        return False
    from app.brain import versions

    return versions.cache_row_is_current(row)


async def lookup(session, owner_id, question: str):
    """صف يتحصل، أو None. مفيش تخمين: أي شرط مش متأكدين منه = miss."""
    if MODE != "serve" or not storable(question) or must_bypass(question):
        return None
    profile = profile_of(question)
    row = (await session.execute(
        text("SELECT * FROM public.kemet_answer_cache WHERE question_key = :key"),
        {"key": key_of(question)},
    )).mappings().first()
    if not row_is_servable(dict(row), owner_id, profile):
        return None
    return dict(row)


async def finish_turn(session, lookup_id, provider_class: str = "",
                      turn_status: str = "") -> None:
    """يكمّل صف النظرة بعد ما الدور يخلص: مين رد، والحالة اللي الطالب شافها."""
    if not lookup_id:
        return
    try:
        await session.execute(
            text("UPDATE public.kemet_answer_cache_lookups"
                 " SET provider_class = :cls, turn_status = :status WHERE id = :id"),
            {"cls": str(provider_class or "")[:20],
             "status": str(turn_status or "")[:40], "id": int(lookup_id)},
        )
        await session.commit()
    except Exception:  # noqa: BLE001 — السطر اليومي مايكسرش الرد
        pass


def daily_line(numbers: dict) -> str:
    """السطر اليومي للمالك (§6): عربي، من غير مصطلحات مزوّدين ولا نسب.

    أي رقم مش مقيس بيقول «مش مقيس» — مش صفر.
    """
    def n(key: str) -> str:
        value = numbers.get(key)
        return "مش مقيس" if value is None else str(int(value))

    return ("النهاردة: **{total} سؤال**. **{inside}** منهم اتجاوبوا من غير ما "
            "يسيبوا السيرفر ({cache} من الكاش + {books} من كتبك). "
            "**{out}** خرجوا لمزوّد موديل: **{train}** لجوجل — وجوجل بتستخدم "
            "الداتا تحسّن منتجاتها في الطبقة المجانية — و**{open}** لخدمات "
            "مفتوحة (كيلو/هورْد) البرومبت بيتسجل عندها أو بيتشاف.").format(
                total=n("total"), inside=n("inside"), cache=n("cache"),
                books=n("books"), out=n("out"), train=n("train"),
                open=n("open"))


async def daily_numbers(session, hours: int = 24) -> dict:
    """الأرقام الخمسة اللي السطر محتاجها من سجل النظرات."""
    window = f"{int(hours)} hours"
    row = (await session.execute(text(
        "SELECT count(*) AS total,"
        " count(*) FILTER (WHERE outcome = 'shadow_would_hit') AS cache_hits,"
        " count(*) FILTER (WHERE turn_status IN ('book_quote','extractive')) AS books,"
        " count(*) FILTER (WHERE provider_class = ''"
        "   AND turn_status <> ''"
        "   AND turn_status NOT IN ('provider_unavailable','provider_quota',"
        "        'name_blocked','took_too_long','failed','timeout')) AS no_model,"
        " count(*) FILTER (WHERE provider_class = 'train') AS train,"
        " count(*) FILTER (WHERE provider_class = 'open') AS open,"
        " count(*) FILTER (WHERE provider_class = 'no_train') AS no_train"
        " FROM public.kemet_answer_cache_lookups"
        f" WHERE created_at >= now() - interval '{window}'"))).mappings().first()
    total = int(row["total"] or 0)
    # في وضع shadow مفيش خدمة من الكاش فعلًا: الرقم ده «كان هيتحصل»، ومكانه
    # stats مش السطر اليومي.
    cache_hits = int(row["cache_hits"] or 0) if MODE == "serve" else 0
    books = int(row["books"] or 0)
    # «اتجاوب من غير ما يسيب السيرفر» = كل دور مامشاش لمزوّد موديل وطلع رد
    # (مش رفض). الكتب والاقتباس جزء منه، مش كل الحالات المحلية.
    no_model = int(row["no_model"] or 0)
    return {
        "mode": MODE,
        "total": total,
        "cache": cache_hits,
        "books": books,
        "inside": cache_hits + no_model,
        "out": int(row["train"] or 0) + int(row["open"] or 0) + int(row["no_train"] or 0),
        "train": int(row["train"] or 0),
        "open": int(row["open"] or 0),
    }


async def owner_stats(session, *, owner_id, hours: int = 168) -> dict:
    """الأرقام الكلية كانت مغلوبة بحملة الاختبارات، فده شريحة صاحب الحساب وحده عشان القرار يبقى على ترافيكه هو (١٩ ديسمبر ٢٠٢٦)."""
    hours = max(1, min(720, hours))
    base = {
        "owner_lookups": 0,
        "owner_distinct_questions": 0,
        "owner_would_hit": 0,
        "owner_repeat_rate": None,
        "owner_blocked": 0,
        "window_hours": hours,
    }
    try:
        result = await session.execute(
            text(
                """
                SELECT
                    count(*) AS lookups,
                    count(DISTINCT question_key) AS keys,
                    count(*) FILTER (WHERE outcome = 'shadow_would_hit') AS repeats,
                    count(*) FILTER (WHERE outcome LIKE 'blocked_by:%') AS blocked
                FROM public.kemet_answer_cache_lookups
                WHERE owner_id = :owner
                  AND created_at >= now() - make_interval(hours => :hours)
                """
            ),
            {"owner": owner_id, "hours": hours},
        )
        row = result.mappings().first()
        if row is None:
            return base
        lookups = row["lookups"] or 0
        repeats = row["repeats"] or 0
        return {
            "owner_lookups": lookups,
            "owner_distinct_questions": row["keys"] or 0,
            "owner_would_hit": repeats,
            "owner_repeat_rate": round(repeats / lookups, 3) if lookups else None,
            "owner_blocked": row["blocked"] or 0,
            "window_hours": hours,
        }
    except Exception as exc:
        await session.rollback()
        return {**base, "error": type(exc).__name__}

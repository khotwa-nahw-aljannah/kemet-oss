"""ذاكرة المساعد: حقائق + ملخصات جلسات + هوية موحّدة عبر القنوات."""

from __future__ import annotations

import hashlib
import os
import re

MAX_FACTS_IN_PROMPT = 12
MIN_CONFIDENCE = float(os.environ.get("KEMET_MEMORY_MIN_CONFIDENCE", "0.4") or 0.4)

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS public.kemet_user_facts (
        id bigserial PRIMARY KEY,
        user_id text NOT NULL,
        fact text NOT NULL,
        kind text NOT NULL DEFAULT 'fact',
        confidence double precision NOT NULL DEFAULT 0.8,
        fact_key text NOT NULL,
        source_message text NOT NULL DEFAULT '',
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE (user_id, fact_key)
    )""",
    """CREATE TABLE IF NOT EXISTS public.kemet_session_summaries (
        id bigserial PRIMARY KEY,
        user_id text NOT NULL,
        session_id text NOT NULL,
        summary text NOT NULL,
        updated_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE (user_id, session_id)
    )""",
    """CREATE TABLE IF NOT EXISTS public.kemet_identities (
        id bigserial PRIMARY KEY,
        user_id text NOT NULL,
        channel text NOT NULL,
        handle text NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE (channel, handle)
    )""",
    "ALTER TABLE public.kemet_user_facts "
    "ADD COLUMN IF NOT EXISTS source_message text NOT NULL DEFAULT ''",
    "ALTER TABLE public.kemet_user_facts "
    "ADD COLUMN IF NOT EXISTS created_at timestamptz NOT NULL DEFAULT now()",
    "CREATE INDEX IF NOT EXISTS kemet_user_facts_user_idx "
    "ON public.kemet_user_facts (user_id, updated_at DESC)",
)


def fact_key(fact: str) -> str:
    """مفتاح ثابت للحقيقة: تطبيع + بصمة، عشان نفس الحقيقة ماتتكررش بصياغتين."""
    text = re.sub(r"[\u064B-\u0652\u0670\u0640]", "", str(fact or ""))
    text = text.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    text = text.replace("ى", "ي").replace("ة", "ه")
    text = re.sub(r"[^\u0621-\u064A0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip().lower()
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:32]


async def ensure_tables(session) -> None:
    from sqlalchemy import text

    for statement in SCHEMA:
        await session.execute(text(statement))
    await session.commit()


async def remember(session, user_id: str, fact: str, kind: str = "fact",
                   confidence: float = 0.8, source_message: str = "") -> dict:
    from sqlalchemy import text

    body = re.sub(r"\s+", " ", str(fact or "")).strip()
    if not body:
        raise ValueError("مفيش حقيقة أحفظها")
    if not str(user_id or "").strip():
        raise ValueError("مفيش صاحب حساب")
    key = fact_key(body)
    await session.execute(
        text(
            "INSERT INTO public.kemet_user_facts "
            "(user_id, fact, kind, confidence, fact_key, source_message) "
            "VALUES (:user_id, :fact, :kind, :confidence, :key, :source) "
            "ON CONFLICT (user_id, fact_key) DO UPDATE "
            "SET confidence = GREATEST(public.kemet_user_facts.confidence, EXCLUDED.confidence), "
            "    updated_at = now(), kind = EXCLUDED.kind"
        ),
        {"user_id": str(user_id), "fact": body, "kind": str(kind or "fact"),
         "confidence": float(confidence), "key": key,
         "source": str(source_message or "")[:500]},
    )
    await session.commit()
    # ربط الحقيقة بالكيانات اللي اسمها فيها — الفشل مايمنعش حفظ الحقيقة.
    try:
        from app.brain import entity_memory

        await entity_memory.link_fact(session, str(user_id), key, body)
    except Exception:  # noqa: BLE001
        pass
    return {"user_id": str(user_id), "fact": body, "kind": kind,
            "confidence": float(confidence), "key": key}


async def forget(session, user_id: str, needle: str) -> int:
    """بيمسح الحقائق اللي فيها النص ده — «انسَ كذا»."""
    from sqlalchemy import text

    body = str(needle or "").strip()
    if not body:
        return 0
    result = await session.execute(
        text("DELETE FROM public.kemet_user_facts "
             "WHERE user_id = :user_id AND fact ILIKE :needle"),
        {"user_id": str(user_id), "needle": f"%{body}%"},
    )
    await session.commit()
    return int(result.rowcount or 0)


async def correct(session, user_id: str, old: str, new: str) -> dict:
    """تصحيح حقيقة: بيمسح القديمة ويحفظ الجديدة."""
    removed = await forget(session, user_id, old)
    saved = await remember(session, user_id, new, kind="personal", confidence=0.95,
                           source_message=f"تصحيح: {old} -> {new}")
    return {"removed": removed, "saved": saved["fact"]}


async def facts(session, user_id: str, limit: int = MAX_FACTS_IN_PROMPT) -> list[dict]:
    from sqlalchemy import text

    rows = await session.execute(
        text(
            "SELECT fact, kind, confidence, created_at, source_message "
            "FROM public.kemet_user_facts "
            "WHERE user_id = :user_id AND confidence >= :min_confidence "
            "ORDER BY updated_at DESC LIMIT :limit"
        ),
        {"user_id": str(user_id), "min_confidence": MIN_CONFIDENCE, "limit": int(limit)},
    )
    # المصدر بيمشي مع الحقيقة: الحقيقة اللي من غير مصدر ماينفعش تتقال كأنها
    # من المنهج، واللي بيقراها لازم يعرف هي جاية من كلامه ولا من استخراج.
    return [{"fact": row[0], "kind": row[1], "confidence": float(row[2]),
             "learned_at": row[3].date().isoformat() if row[3] else "",
             "source": str(row[4] or "")}
            for row in rows.fetchall()]


async def remember_session(session, user_id: str, session_id: str, summary: str) -> None:
    from sqlalchemy import text

    body = re.sub(r"\s+", " ", str(summary or "")).strip()
    if not body:
        return
    await session.execute(
        text(
            "INSERT INTO public.kemet_session_summaries (user_id, session_id, summary) "
            "VALUES (:user_id, :session_id, :summary) "
            "ON CONFLICT (user_id, session_id) DO UPDATE "
            "SET summary = EXCLUDED.summary, updated_at = now()"
        ),
        {"user_id": str(user_id), "session_id": str(session_id), "summary": body},
    )
    await session.commit()


async def link_identity(session, user_id: str, channel: str, handle: str) -> str:
    """يربط (قناة، معرّف) بصاحب حساب، ويرجّع الحساب المعتمد.

    لو المعرّف مربوط بحساب تاني بيرجّع القديم ومش بيعيد الربط — إعادة الربط
    بتفتح باب اختلاط بيانات شخصين.
    """
    from sqlalchemy import text

    channel = str(channel or "").strip().lower()
    handle = str(handle or "").strip()
    if not channel or not handle:
        raise ValueError("محتاج قناة ومعرّف")
    row = (await session.execute(
        text("SELECT user_id FROM public.kemet_identities "
             "WHERE channel = :channel AND handle = :handle"),
        {"channel": channel, "handle": handle},
    )).fetchone()
    if row:
        return str(row[0])
    await session.execute(
        text("INSERT INTO public.kemet_identities (user_id, channel, handle) "
             "VALUES (:user_id, :channel, :handle)"),
        {"user_id": str(user_id), "channel": channel, "handle": handle},
    )
    await session.commit()
    return str(user_id)


async def resolve_identity(session, channel: str, handle: str) -> str | None:
    from sqlalchemy import text

    row = (await session.execute(
        text("SELECT user_id FROM public.kemet_identities "
             "WHERE channel = :channel AND handle = :handle"),
        {"channel": str(channel or "").lower(), "handle": str(handle or "")},
    )).fetchone()
    return str(row[0]) if row else None


def _overlap(fact: str, query: str) -> int:
    words = {word for word in re.split(r"\s+", str(query or "")) if len(word) > 2}
    return sum(1 for word in words if word in str(fact or ""))


async def prompt_block(session, user_id: str, query: str = "", limit: int = 3) -> str:
    """بلوك الحقائق: أقرب ٣ حقائق للرسالة الجاية، ومعاها تاريخ المعرفة."""
    try:
        rows = await facts(session, user_id, limit=MAX_FACTS_IN_PROMPT)
    except Exception:  # noqa: BLE001 — الذاكرة الواقعة ماتكسرش الرد
        return ""
    if not rows:
        return ""
    ranked = sorted(rows, key=lambda row: (_overlap(row["fact"], query),
                                           row["learned_at"]), reverse=True)[:limit]
    lines = ["حاجات معروفة عن صاحب الحساب (استخدمها من غير ما تسأل تاني):"]
    # تمييز المؤكد من المحتمل: الحقيقة الضعيفة الثقة مايتبناش عليها حكم نهائي.
    from kemet_ext.archive_export import confidence_flag

    for row in ranked:
        flag = confidence_flag(row["confidence"] >= 0.75)["label"]
        # المصدر في البلوك: اللي بيجاوب يقدر يقول الحقيقة جاية منين، مش
        # يعرضها كأنها معلومة عامة. المصدر هو جملة صاحب الحساب نفسها.
        source = re.sub(r"\s+", " ", str(row.get("source") or "")).strip()
        where = f" · من كلامك: «{source[:60]}»" if source else ""
        lines.append(f"- {row['fact']} (عرفتها {row['learned_at']} · {flag}{where})")
    lines.append("لو حقيقة منهم غلط، قول إنها قديمة ومحتاجة تصحيح.")
    return "\n".join(lines)


async def dream(session, user_id: str) -> dict:
    """مهمة ليلية: تشيل الحقائق الضعيفة. مش بتخترع حقائق جديدة."""
    from sqlalchemy import text

    dropped = await session.execute(
        text("DELETE FROM public.kemet_user_facts "
             "WHERE user_id = :user_id AND confidence < :min_confidence"),
        {"user_id": str(user_id), "min_confidence": MIN_CONFIDENCE},
    )
    await session.commit()
    remaining = (await session.execute(
        text("SELECT count(*) FROM public.kemet_user_facts WHERE user_id = :user_id"),
        {"user_id": str(user_id)},
    )).scalar()
    return {"user_id": str(user_id), "dropped": int(dropped.rowcount or 0),
            "remaining": int(remaining or 0)}


async def recent_session_lines(session, *, owner_id, limit: int = 3, max_chars: int = 280) -> str:
    """آخر ملخصات الجلسات في سطر واحد محدود، أو نص فارغ لما مفيش.

    الملخصات دي بتتكتب كل ليلة ومحدش كان بيقراها، فالجلسة الجديدة كانت
    بتبدأ من غير أي سياق. (١٩ ديسمبر ٢٠٢٦)
    """
    try:
        import re
        from sqlalchemy import text

        limit = max(1, min(5, int(limit)))
        max_chars = max(80, min(600, int(max_chars)))

        result = await session.execute(
            text(
                "SELECT session_id, summary FROM public.kemet_session_summaries "
                "WHERE user_id = :user_id ORDER BY updated_at DESC LIMIT :limit"
            ),
            {"user_id": str(owner_id), "limit": limit},
        )
        parts = []
        for row in result.fetchall():
            summary = (row.summary or "")
            summary = re.sub(r"\s+", " ", summary.strip())
            if summary:
                parts.append(summary)
        if not parts:
            return ""
        line = " · ".join(parts)
        if len(line) > max_chars:
            line = line[: max_chars - 1] + "…"
        return line
    except Exception as exc:
        try:
            await session.rollback()
        except Exception:
            pass
        logger.debug("recent_session_lines failed: %s", type(exc).__name__)
        return ""

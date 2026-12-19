"""ميزانية التوكنز اليومية للمستخدم: السقف بالبعد الصح.

الرسالة مش وحدة قياس: سؤال PDF طويل بيستهلك قد ٣٠ سؤال قصير. فالسقف هنا
بالـtokens (دخل + خروج)، افتراضي ١٥٠ ألف في اليوم، وبيتغيّر بـ
`KEMET_USER_DAILY_TOKENS`. وسقف تاني على توكنز الدخل لكل طلب
(`KEMET_MAX_INPUT_TOKENS`، افتراضي ٦٠٠٠) عشان طلب واحد ماياكلش يوم كامل.
"""

from __future__ import annotations

import os

from sqlalchemy import text

from app.brain.token_budget import estimate_tokens

DEFAULT_TOKENS = 150_000
DEFAULT_INPUT_CAP = 6_000


def _positive(name: str, fallback: int) -> int:
    raw = os.environ.get(name, "").strip()
    try:
        value = int(raw)
    except ValueError:
        return fallback
    return value if value > 0 else fallback


def cap_from_env() -> int:
    return _positive("KEMET_USER_DAILY_TOKENS", DEFAULT_TOKENS)


def input_cap_from_env() -> int:
    return _positive("KEMET_MAX_INPUT_TOKENS", DEFAULT_INPUT_CAP)


async def used_today(session, owner_id) -> tuple[int, int]:
    """(دخل, خروج) النهارده. جدول مش موجود أو صف مش موجود = صفر."""
    row = await session.execute(
        text(
            "SELECT tokens_in, tokens_out FROM public.kemet_user_usage "
            "WHERE owner_id = :owner AND day = CURRENT_DATE"
        ),
        {"owner": owner_id},
    )
    found = row.first()
    if not found:
        return 0, 0
    return int(found[0] or 0), int(found[1] or 0)


async def remaining(session, owner_id, cap: int | None = None) -> int:
    limit = cap if cap is not None else cap_from_env()
    try:
        spent_in, spent_out = await used_today(session, owner_id)
    except Exception:  # noqa: BLE001 — عدّاد وقع؟ منوقفش الشات بسببه
        return limit
    return max(0, limit - spent_in - spent_out)


async def charge(session, owner_id, tokens_in: int, tokens_out: int) -> int:
    """يسجل الاستهلاك ويرجّع المتبقي. الفشل مش بيكسر الرد."""
    spent_in = max(0, int(tokens_in or 0))
    spent_out = max(0, int(tokens_out or 0))
    if not spent_in and not spent_out:
        return await remaining(session, owner_id)
    try:
        await session.execute(
            text(
                "INSERT INTO public.kemet_user_usage "
                "(owner_id, day, used, tokens_in, tokens_out, updated_at) "
                "VALUES (:owner, CURRENT_DATE, 0, :tin, :tout, now()) "
                "ON CONFLICT (owner_id, day) DO UPDATE "
                "SET tokens_in = public.kemet_user_usage.tokens_in + :tin, "
                "    tokens_out = public.kemet_user_usage.tokens_out + :tout, "
                "    updated_at = now()"
            ),
            {"owner": owner_id, "tin": spent_in, "tout": spent_out},
        )
        await session.commit()
    except Exception:  # noqa: BLE001
        await session.rollback()
    return await remaining(session, owner_id)


def prompt_tokens(text: str | None) -> int:
    return estimate_tokens(text)


def over_input_cap(text: str | None, cap: int | None = None,
                   tier: str = "chat", window: int | None = None,
                   max_output: int | None = None) -> bool:
    """السقف الفعلي = min(سقف الطبقة، سقف البيئة) — الطبقة تحدد الشكل، والبيئة تحدّ الأعلى."""
    from app.brain import input_caps

    by_tier = input_caps.cap_for(tier, window, max_output)
    env_cap = cap if cap is not None else input_cap_from_env()
    limit = min(by_tier, env_cap)
    return estimate_tokens(text) > limit

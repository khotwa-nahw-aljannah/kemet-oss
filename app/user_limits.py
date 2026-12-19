"""عدّاد رسائل لكل مستخدم — **مش سقف** بشكل افتراضي.

١٦ ديسمبر ٢٠٢٦ — أحمد طلب «بلا حدود في كل حاجة» مرتين. القرار: السقف اليومي
اتشال (٠ = بلا سقف)، والعدّاد فضل للعرض والمتابعة بس. اللي بيمنع الخدمة إنها
تقع مش سقف على الطالب، ده التحكم في التزامن والطابور عند المزوّدين.
`KEMET_USER_DAILY_MESSAGES` لو اتحط برقم أكبر من صفر بيرجّع السقف يدويًا.
"""

from __future__ import annotations

import os

from sqlalchemy import text

# ٠ = بلا سقف. العدّاد بيفضل شغال، والقرار بيتاخد عند المزوّدين.
DEFAULT_CAP = 0


def cap_from_env() -> int:
    raw = os.environ.get("KEMET_USER_DAILY_MESSAGES", "").strip()
    try:
        value = int(raw)
    except ValueError:
        return DEFAULT_CAP
    return value if value > 0 else DEFAULT_CAP  # ٠ أو سالب = بلا سقف


async def used_today(session, owner_id) -> int:
    row = await session.execute(
        text("SELECT used FROM public.kemet_user_usage WHERE owner_id = :owner AND day = CURRENT_DATE"),
        {"owner": owner_id},
    )
    value = row.scalar_one_or_none()
    return int(value or 0)


async def consume(session, owner_id, cap: int | None = None) -> tuple[bool, int]:
    """يحجز رسالة واحدة. بيرجّع (مسموح؟، العدد بعد المحاولة)."""
    limit = cap if cap is not None else cap_from_env()
    try:
        current = await used_today(session, owner_id)
    except Exception:  # noqa: BLE001 — العدّاد وقع؟ منوقفش الشات بسببه
        return True, 0
    # limit == 0 ⇒ بلا سقف: بنعدّ ونكمل، ومابنرفضش طالب.
    if limit > 0 and current >= limit:
        return False, current
    try:
        row = await session.execute(
            text(
                "INSERT INTO public.kemet_user_usage (owner_id, day, used, updated_at) "
                "VALUES (:owner, CURRENT_DATE, 1, now()) "
                "ON CONFLICT (owner_id, day) DO UPDATE "
                "SET used = public.kemet_user_usage.used + 1, updated_at = now() "
                "RETURNING used"
            ),
            {"owner": owner_id},
        )
        await session.commit()
        return True, int(row.scalar_one())
    except Exception:  # noqa: BLE001 — عدّاد وقع؟ الشات بيكمل، والسقف مش حرج
        await session.rollback()
        return True, current

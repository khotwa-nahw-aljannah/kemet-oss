"""حصة الرسم اليومية لكل مستخدم.

كلاودفلير بيدّي ١٠٠٠٠ نيورون في اليوم (حوالي ١٥٠ صورة) للمنتج كله. من غير
حصة لكل مستخدم، واحد بيطلب ٢٠ صورة ويخلص نصيب اليوم كله على الباقي.
(قرار الوالد، ١٩ ديسمبر ٢٠٢٦.)
"""

from __future__ import annotations

import datetime as _dt
import logging

from sqlalchemy import text

logger = logging.getLogger(__name__)

DEFAULT_LIMIT = 5

SCHEMA = (
    "CREATE TABLE IF NOT EXISTS kemet_image_usage ("
    " owner_id text NOT NULL,"
    " day date NOT NULL,"
    " used integer NOT NULL DEFAULT 0,"
    " PRIMARY KEY (owner_id, day))",
)

LIMIT_LINE = (
    "وصلت حد الرسم النهاردة ({limit} صور في اليوم). الحد بيرجع بكرة، "
    "وأقدر أشرحلك الصورة بالكلام دلوقتي لو تحب."
)


def _today() -> _dt.date:
    return _dt.datetime.now(_dt.timezone.utc).date()


async def ensure_tables(session) -> None:
    try:
        for statement in SCHEMA:
            await session.execute(text(statement))
        await session.commit()
    except Exception as exc:  # noqa: BLE001 — الجدول مايمنعش الرد
        logger.info("image quota table not ready: %s: %s",
                    type(exc).__name__, exc)
        await session.rollback()


async def take(session, owner_id, limit: int = DEFAULT_LIMIT) -> dict:
    """يحجز صورة واحدة للمستخدم، ويرجّع مسموح/مستخدم/الحد."""
    try:
        await ensure_tables(session)
        row = (await session.execute(
            text("INSERT INTO kemet_image_usage (owner_id, day, used) "
                 "VALUES (:owner, :day, 0) "
                 "ON CONFLICT (owner_id, day) DO NOTHING "
                 "RETURNING used"),
            {"owner": str(owner_id), "day": _today()},
        )).first()
        used = int((row[0] if row else 0) or 0)
        if used >= limit:
            await session.commit()
            return {"allowed": False, "used": used, "limit": limit}
        await session.execute(
            text("UPDATE kemet_image_usage SET used = used + 1 "
                 "WHERE owner_id = :owner AND day = :day"),
            {"owner": str(owner_id), "day": _today()},
        )
        await session.commit()
        return {"allowed": True, "used": used + 1, "limit": limit}
    except Exception as exc:  # noqa: BLE001 — الحصة مايمنعش الرسم لو الجدول وقع
        logger.info("image quota check failed: %s: %s", type(exc).__name__, exc)
        await session.rollback()
        return {"allowed": True, "used": 0, "limit": limit, "error": True}


async def stats(session, limit: int = DEFAULT_LIMIT) -> dict:
    """عدّاد اليوم للمنتج كله — يظهر في /health عشان نعرف فضل كام."""
    try:
        await ensure_tables(session)
        row = (await session.execute(
            text("SELECT count(*) AS people, coalesce(sum(used), 0) AS drawn "
                 "FROM kemet_image_usage WHERE day = :day"),
            {"day": _today()},
        )).first()
        return {
            "day": str(_today()),
            "people_today": int(row[0] or 0) if row else 0,
            "drawn_today": int(row[1] or 0) if row else 0,
            "per_user_limit": limit,
        }
    except Exception as exc:  # noqa: BLE001
        logger.info("image quota stats failed: %s: %s", type(exc).__name__, exc)
        return {"error": type(exc).__name__, "per_user_limit": limit}


async def release(session, owner_id) -> None:
    """صورة فشلت مش بتتحسب على الطالب: الحصة للصور اللي اتسلّمت."""
    try:
        await session.execute(
            text("UPDATE kemet_image_usage SET used = greatest(used - 1, 0) "
                 "WHERE owner_id = :owner AND day = :day"),
            {"owner": str(owner_id), "day": _today()},
        )
        await session.commit()
    except Exception as exc:  # noqa: BLE001 — مايكسرش الرد
        logger.info("image quota release failed: %s: %s",
                    type(exc).__name__, exc)
        await session.rollback()

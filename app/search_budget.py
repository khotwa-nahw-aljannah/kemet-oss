"""سقف استخدام يومي ظاهر لمزوّد واحد بعينه.

Tavily بيدّي ألف بحث شهريًا على حساب أحمد، ونفس الحساب بيشغّل بوت خطوة. يعني
لو كيميت بحث براحته، بيقطع رزق مشروع تاني. فالعدّاد هنا مقصود: رقم واحد في
اليوم، ظاهر، ومحدود.

الجدول بيتعمل لوحده أول مرة (CREATE TABLE IF NOT EXISTS) عشان مايحتاجش
migration جديدة تتصادم مع شغل غيره.
"""

from __future__ import annotations

from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any

# الحساب واحد (ألف بحث في الشهر) وبيشغّل كمان بوت خطوة، فالحصة مقسومة
# بالاسم: كيميت ٤ في اليوم، وخطوة ٨. عدّاد كيميت مايقدرش ياكل حصة خطوة لأن
# كل منتج له صفّه وحدّه. (١٨ ديسمبر ٢٠٢٦ — الوالد طلب القسمة دي بالاسم.)
DAILY_LIMITS = {"kemet": 4, "khotwa": 8}

# بيتظبّط لحساب التحقيق بس (app/probe.py) عشان ماياخدش من حصة الطالب.
PROBE: ContextVar[bool] = ContextVar("kemet_search_probe", default=False)
DAILY_LIMIT = DAILY_LIMITS["kemet"]
TABLE = "public.kemet_search_budget_v2"


_TABLE_READY = False


async def ensure_table(session: Any) -> None:
    """الجدول بيتعمل مرة واحدة في العملية، مش مع كل بحث."""
    global _TABLE_READY
    if _TABLE_READY:
        return
    from sqlalchemy import text

    await session.execute(text(
        f"CREATE TABLE IF NOT EXISTS {TABLE} ("
        " day date NOT NULL,"
        " product text NOT NULL DEFAULT 'kemet',"
        " used integer NOT NULL DEFAULT 0,"
        " updated_at timestamptz NOT NULL DEFAULT now(),"
        " PRIMARY KEY (day, product))"
    ))
    _TABLE_READY = True


def limit_for(product: str) -> int:
    return int(DAILY_LIMITS.get(str(product or "kemet"), DAILY_LIMITS["kemet"]))


async def usage(session: Any, *, day: str | None = None,
                product: str = "kemet") -> dict[str, Any]:
    from sqlalchemy import text

    await ensure_table(session)
    limit = limit_for(product)
    row = (await session.execute(
        text(f"SELECT used FROM {TABLE} WHERE day = COALESCE(CAST(:day AS date), "
             "CURRENT_DATE) AND product = :product"),
        {"day": day, "product": product})).first()
    used = int(row[0]) if row else 0
    return {"used": used, "limit": limit, "left": max(0, limit - used)}


async def try_spend(day: str | None = None, product: str = "kemet") -> dict[str, Any]:
    """يحجز استدعاء واحد. `allowed=False` معناها السقف اتاخد — من غير استدعاء."""
    from sqlalchemy import text

    from app.db import SessionFactory

    limit = limit_for(product)
    if PROBE.get():
        # تحقيق من حساب اختبار: ماياخدش من حصة الطالب. (١٨ ديسمبر ٢٠٢٦)
        return {"allowed": True, "used": 0, "limit": limit, "left": limit}
    try:
        async with SessionFactory() as session:
            await ensure_table(session)
            row = (await session.execute(
                text(
                    f"INSERT INTO {TABLE} (day, product, used) "
                    "VALUES (COALESCE(CAST(:day AS date), CURRENT_DATE), :product, 1) "
                    "ON CONFLICT (day, product) DO UPDATE SET used = "
                    f"{TABLE.split('.')[-1]}.used + 1, updated_at = now() "
                    f"WHERE {TABLE.split('.')[-1]}.used < :limit "
                    "RETURNING used"
                ),
                {"day": day, "product": product, "limit": limit},
            )).first()
            await session.commit()
    except Exception:  # noqa: BLE001 — عدّاد واقف مايمنعش البحث المجاني
        return {"allowed": True, "used": 0, "limit": limit, "left": limit}
    if row is None:
        return {"allowed": False, "used": limit, "limit": limit, "left": 0}
    used = int(row[0])
    return {"allowed": True, "used": used, "limit": limit,
            "left": max(0, limit - used)}


def today() -> str:
    return datetime.now(timezone.utc).date().isoformat()

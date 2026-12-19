"""عدّاد رسائل واتساب الصادرة + السقف الشهري.

أول **١٠٠٠ رسالة خدمة** شهريًا لكل رقم مجانية، وبعدها كل رسالة بتتكلف. العدّاد
بيسجّل كل إرسال ناجح، والقرار بيتاخد قبل الإرسال.

قرار متعمّد: لو قراءة العدّاد فشلت (قاعدة بيانات واقعة) بنسمح بالإرسال مع
`degraded=True` وبنكتب تحذير في اللوج — الشات ميتقفلش بسبب عدّاد، والسقف
بيرجع يشتغل أول ما القاعدة ترجع. السقف نفسه بيتحسب على الشهر الميلادي.
"""

from __future__ import annotations

import logging
import os

from sqlalchemy import text

logger = logging.getLogger(__name__)

DEFAULT_CAP = 1000
DEFAULT_WARN_AT = 900


def cap() -> int:
    try:
        return int(os.environ.get("KEMET_WHATSAPP_MONTHLY_CAP", DEFAULT_CAP))
    except ValueError:
        return DEFAULT_CAP


def warn_at() -> int:
    try:
        return int(os.environ.get("KEMET_WHATSAPP_WARN_AT", DEFAULT_WARN_AT))
    except ValueError:
        return DEFAULT_WARN_AT


async def month_count() -> int:
    from app.db import SessionFactory

    async with SessionFactory() as session:
        row = await session.execute(
            text(
                "SELECT count(*) FROM public.kemet_whatsapp_outbound "
                "WHERE sent_at >= date_trunc('month', now())"
            )
        )
        return int(row.scalar_one() or 0)


async def record(kind: str = "text", ok: bool = True) -> None:
    from app.db import SessionFactory

    try:
        async with SessionFactory() as session:
            await session.execute(
                text(
                    "INSERT INTO public.kemet_whatsapp_outbound (kind, ok) "
                    "VALUES (:kind, :ok)"
                ),
                {"kind": str(kind)[:32], "ok": bool(ok)},
            )
            await session.commit()
    except Exception as exc:  # noqa: BLE001 — العدّاد مش حرج
        logger.warning("whatsapp quota record failed: %s", type(exc).__name__)


async def decision() -> dict:
    """هل نسمح بالإرسال؟ وكم باقي؟ وهل قربنا من السقف؟"""
    limit = cap()
    warn = warn_at()
    try:
        count = await month_count()
    except Exception as exc:  # noqa: BLE001
        logger.warning("whatsapp quota read failed: %s", type(exc).__name__)
        return {"allowed": True, "degraded": True, "count": 0, "cap": limit,
                "remaining": limit, "warn": False,
                "reason": "العدّاد مش متاح — الإرسال مسموح مع تحذير في اللوج"}
    remaining = max(0, limit - count)
    return {
        "allowed": count < limit,
        "degraded": False,
        "count": count,
        "cap": limit,
        "remaining": remaining,
        "warn": count >= warn,
        "reason": ("وصلنا سقف الرسائل الشهرية — الإرسال موقوف" if count >= limit
                   else (f"قربنا من السقف: {count}/{limit}" if count >= warn
                         else f"{count}/{limit}")),
    }

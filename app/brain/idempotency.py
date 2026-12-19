"""مفاتيح idempotency للأدوات اللي بتعمل فعل.

القفل الحالي (`reply_attempts`) بيحمي **نداءات الموديل** من التكرار. الأفعال
(إرسال، كتابة، دفع) محتاجة حاجة تانية: نفس الفعل مايتنفّذش مرتين لو الطلب
اتكرر أو الشبكة قطعت والعميل أعاد. المفتاح بيجي من اللي بينادي، والجدول
`kemet_tool_idempotency` هو الذاكرة المشتركة.

الصفوف الأقدم من يوم بيتشالوا مع كل تسجيل — مفيش نمو لا نهائي.
"""

from __future__ import annotations

from sqlalchemy import text

RETENTION = "1 day"


async def seen(key: str) -> bool:
    from app.db import SessionFactory

    async with SessionFactory() as session:
        row = await session.execute(
            text("SELECT 1 FROM public.kemet_tool_idempotency WHERE key = :key"),
            {"key": str(key)[:200]},
        )
        return row.first() is not None


async def remember(key: str, tool: str, owner_id: str = "") -> None:
    from app.db import SessionFactory

    async with SessionFactory() as session:
        await session.execute(
            text(
                "INSERT INTO public.kemet_tool_idempotency (key, tool, owner_id) "
                "VALUES (:key, :tool, :owner) ON CONFLICT (key) DO NOTHING"
            ),
            {"key": str(key)[:200], "tool": str(tool)[:80], "owner": str(owner_id)[:80]},
        )
        await session.execute(
            text(
                "DELETE FROM public.kemet_tool_idempotency "
                "WHERE created_at < now() - interval '" + RETENTION + "'"
            )
        )
        await session.commit()

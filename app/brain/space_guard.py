"""تنظيف مساحة عند الإقلاع مرة واحدة: صفوف الكتب اللي ماليّة القرص.

بوستجريس وقع في ١٩ ديسمبر ٢٠٢٦ بـ`No space left on device` بعد تحميل
٣٦٠٢ صفحة كتب كلاسيكية. الصفوف دي هي الزيادة اللي مالّت الـvolume، فبتتشال
مرة واحدة بعد ما القاعدة تقلع، والعلامة بتتسجّل عشان ماتتكررش.
"""

from __future__ import annotations

import logging

from sqlalchemy import text

logger = logging.getLogger(__name__)

MARKER = "classical-prune-v1"
PREFIXES = ("book-text:mubdic_%", "book-text:kafi_%")

SCHEMA = (
    "CREATE TABLE IF NOT EXISTS kemet_space_guard ("
    " name text PRIMARY KEY, done_at timestamptz NOT NULL DEFAULT now())",
)


async def prune_classical(session) -> int:
    """يحذف صفوف الكتب الكلاسيكية مرة واحدة، ويرجّع عدد الصفوف المحذوفة."""
    try:
        for statement in SCHEMA:
            await session.execute(text(statement))
        await session.commit()
        done = (await session.execute(
            text("SELECT 1 FROM kemet_space_guard WHERE name = :n"),
            {"n": MARKER},
        )).first()
        if done:
            return 0
        deleted = 0
        for prefix in PREFIXES:
            result = await session.execute(
                text("DELETE FROM public.kemet_documents WHERE doc_id LIKE :p"),
                {"p": prefix},
            )
            deleted += int(getattr(result, "rowcount", 0) or 0)
        await session.execute(
            text("INSERT INTO kemet_space_guard (name) VALUES (:n) "
                 "ON CONFLICT (name) DO NOTHING"),
            {"n": MARKER},
        )
        await session.commit()
        logger.info("space guard: pruned %s classical rows", deleted)
        return deleted
    except Exception as exc:  # noqa: BLE001 — التنظيف مايمنعش الإقلاع
        logger.warning("space guard skipped: %s: %s", type(exc).__name__, exc)
        await session.rollback()
        return 0

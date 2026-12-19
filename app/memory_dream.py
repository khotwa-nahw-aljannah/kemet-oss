"""مهمة dream الليلية: ترتيب ذاكرة المساعد مرة واحدة في اليوم."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
from datetime import datetime, timezone as _tz

logger = logging.getLogger(__name__)
HOUR = int(os.environ.get("KEMET_DREAM_HOUR", "3") or 3)


def enabled() -> bool:
    return os.environ.get("KEMET_MEMORY_DREAM", "1").strip().lower() not in (
        "0", "false", "off", "no")


async def users_with_facts(session) -> list[str]:
    from sqlalchemy import text

    rows = await session.execute(
        text("SELECT DISTINCT user_id FROM public.kemet_user_facts"))
    return [str(row[0]) for row in rows.fetchall()]


async def run_once(session, now: datetime | None = None) -> dict:
    """دورة واحدة: تنضيف الحقائق الضعيفة، وتسجيل ملخص."""
    from app.brain import assistant_memory

    moment = now or datetime.now(_tz.utc)
    await assistant_memory.ensure_tables(session)
    users = await users_with_facts(session)
    dropped = remaining = 0
    for user_id in users:
        result = await assistant_memory.dream(session, user_id)
        dropped += result["dropped"]
        remaining += result["remaining"]
        kept = await assistant_memory.facts(session, user_id, limit=20)
        if kept:
            summary = " · ".join(item["fact"] for item in kept[:5])
            await assistant_memory.remember_session(
                session, user_id, f"dream:{moment.date().isoformat()}",
                f"ذاكرة مرتبة: {summary}")
    # المالك اللي ذاكرته الحقيقية في kemet_memory_items كان مايتزارش خالص،
    # فالملخصات كانت بتتكتب لأربعة بس وهو صفر. (١٩ ديسمبر ٢٠٢٦)
    memory_summaries = 0
    for owner_id in await owners_with_memories(session):
        if await summarise_memories(session, owner_id, moment):
            memory_summaries += 1
    return {
        "users": len(users),
        "dropped": dropped,
        "remaining": remaining,
        "memory_summaries": memory_summaries,
    }


async def loop(stop: asyncio.Event, poll_seconds: int = 900) -> None:
    from app.db import SessionFactory

    last_run = None
    while not stop.is_set():
        try:
            now = datetime.now(_tz.utc)
            if last_run != now.date() and now.hour >= HOUR:
                async with SessionFactory() as session:
                    summary = await run_once(session, now=now)
                last_run = now.date()
                logger.info("memory dream done users=%s dropped=%s",
                            summary["users"], summary["dropped"])
        except Exception as error:  # noqa: BLE001
            logger.warning("memory dream failed: %s", type(error).__name__)
        with contextlib.suppress(asyncio.TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=poll_seconds)


def start() -> tuple[asyncio.Task, asyncio.Event] | None:
    if not enabled():
        return None
    stop = asyncio.Event()
    return asyncio.create_task(loop(stop)), stop


async def shutdown(handle: tuple[asyncio.Task, asyncio.Event] | None) -> None:
    if not handle:
        return
    task, stop = handle
    stop.set()
    with contextlib.suppress(asyncio.CancelledError, asyncio.TimeoutError):
        await asyncio.wait_for(task, timeout=5)


async def owners_with_memories(session) -> list[str]:
    """أصحاب لديهم ذاكرة حقيقية في kemet_memory_items، لأن الليل كان يزور أصحاب kemet_user_facts فقط (19 ديسمبر 2026)."""
    from sqlalchemy import text

    rows = await session.execute(text(
        "SELECT DISTINCT owner_id FROM public.kemet_memory_items "
        "WHERE deleted_at IS NULL AND archived_at IS NULL "
        "AND created_at > now() - interval '30 days'"
    ))
    return [str(row[0]) for row in rows.fetchall()]


async def summarise_memories(session, owner_id: str, moment: datetime) -> str | None:
    """يبني سطراً مختصراً من آخر ذكريات المالك في kemet_memory_items ويكتبه كملخص جلسة."""
    try:
        from sqlalchemy import text
        import re

        from app.brain import assistant_memory

        rows = await session.execute(text(
            "SELECT content FROM public.kemet_memory_items "
            "WHERE owner_id = :owner_id AND deleted_at IS NULL AND archived_at IS NULL "
            "ORDER BY created_at DESC LIMIT 6"
        ), {"owner_id": owner_id})

        parts: list[str] = []
        for row in rows.fetchall():
            content = re.sub(r"\s+", " ", str(row[0]).strip())
            if content:
                parts.append(content)

        if not parts:
            return None

        line = "آخر اللي فاكره منه: " + " · ".join(parts)
        if len(line) > 400:
            line = line[:400] + "…"

        await assistant_memory.remember_session(
            session, owner_id, f"mem:{moment.date().isoformat()}", line
        )
        return line
    except Exception as exc:
        await session.rollback()
        logger.warning("summarise_memories failed for %s: %s", owner_id, type(exc).__name__)
        return None

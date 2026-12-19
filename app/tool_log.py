"""سجل تنفيذ الأدوات: إيه اللي اتنفّذ، إمتى، ونجح ولا لأ.

الغرض إن صاحب الحساب يقدر يتابع. القاعدة: السجل بيحفظ **نوع** الفشل بس
(اسم الاستثناء)، مش النص التقني الكامل — عشان مايبقاش نسخة تانية من رسائل
المستخدم ولا يسرّب تفاصيل داخلية.
"""
from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import text

logger = logging.getLogger(__name__)

MAX_ROWS = 50


async def record(
    session: Any,
    *,
    owner_id: Any,
    tool: str,
    ok: bool,
    duration_ms: int,
    error_kind: str = "",
) -> None:
    """سطر واحد لكل استدعاء. الفشل في التسجيل مايوقفش الأداة نفسها."""
    try:
        await session.execute(
            text(
                """
                INSERT INTO public.kemet_tool_runs
                    (owner_id, tool, ok, duration_ms, error_kind)
                VALUES (:o, :t, :ok, :ms, :e)
                """
            ),
            {
                "o": owner_id,
                "t": str(tool or "")[:80],
                "ok": bool(ok),
                "ms": max(0, int(duration_ms)),
                "e": str(error_kind or "")[:80],
            },
        )
        await session.commit()
    except Exception as exc:  # noqa: BLE001 — السجل مش أهم من الأداة
        logger.warning("tool run not recorded: %s", type(exc).__name__)


async def recent(session: Any, *, owner_id: Any, limit: int = MAX_ROWS) -> list[dict]:
    """آخر الاستدعاءات لصاحب الحساب، الأحدث الأول."""
    rows = (
        await session.execute(
            text(
                """
                SELECT tool, ok, duration_ms, error_kind, created_at
                FROM public.kemet_tool_runs
                WHERE owner_id = :o
                ORDER BY created_at DESC
                LIMIT :n
                """
            ),
            {"o": owner_id, "n": max(1, min(int(limit or MAX_ROWS), MAX_ROWS))},
        )
    ).mappings().all()
    return [
        {
            "tool": row["tool"],
            "ok": bool(row["ok"]),
            "duration_ms": int(row["duration_ms"]),
            "error_kind": row["error_kind"],
            "at": row["created_at"].isoformat(),
        }
        for row in rows
    ]

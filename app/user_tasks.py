"""مهام المستخدم على السيرفر: قراءة، إنشاء، وتغيير حالة.

مصدر الحقيقة واحد: الجدولين `kemet_user_tasks` و`kemet_user_task_events`.
قواعد الانتقالات بتتاخد من نفس `kemet_ext.tasks.TRANSITIONS` اللي تطبيق
الديسكتوب بيستخدمها، فمفيش نسختين من القواعد.

مفيش حذف هنا: الشطب حالة (`dropped`)، والسجل بيفضل.
"""
from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from kemet_ext.tasks import TRANSITIONS


class TaskRefused(ValueError):
    """طلب مرفوض: انتقال مش مسموح، أو مهمة مش موجودة."""


GROUPS = ("today", "week", "no_due", "done")


def _as_datetime(value: Any) -> Any:
    """طابع زمني أو None. النص اللي مش وقت بيترفض، مش بيتحول لتخمين."""
    if value in (None, ""):
        return None
    if isinstance(value, str):
        from datetime import datetime

        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            raise TaskRefused("الوقت مش مفهوم") from None
    return value


def _row(item: Any) -> dict[str, Any]:
    return {
        "id": str(item["id"]),
        "title": item["title"],
        "status": item["status"],
        "priority": item["priority"],
        "due_at": item["due_at"].isoformat() if item["due_at"] else None,
        "source": item["source"],
        "created_at": item["created_at"].isoformat(),
        "updated_at": item["updated_at"].isoformat(),
    }


async def list_tasks(
    session: AsyncSession,
    *,
    owner_id: UUID,
    status: str | None = None,
    limit: int = 200,
) -> list[dict[str, Any]]:
    """All of one owner's tasks, soonest first, undated last."""
    sql = """
        SELECT id, title, status, priority, due_at, source, created_at, updated_at
        FROM public.kemet_user_tasks
        WHERE owner_id = :owner_id
    """
    params: dict[str, Any] = {"owner_id": owner_id, "limit": max(1, min(limit, 500))}
    if status:
        sql += " AND status = :status"
        params["status"] = status
    sql += " ORDER BY due_at NULLS LAST, created_at DESC LIMIT :limit"

    rows = (await session.execute(text(sql), params)).mappings().all()
    return [_row(row) for row in rows]


def group_of(task: dict[str, Any], *, now: Any) -> str:
    """Which group a task belongs to on the screen."""
    if task["status"] in ("done", "dropped"):
        return "done"
    if not task["due_at"]:
        return "no_due"
    from datetime import datetime

    due = datetime.fromisoformat(task["due_at"])
    end_of_today = now.replace(hour=23, minute=59, second=59, microsecond=0)
    if due <= end_of_today:
        return "today"
    return "week"


def grouped(tasks: list[dict[str, Any]], *, now: Any) -> dict[str, list[dict[str, Any]]]:
    """The four groups the screen reads, plus the flat list."""
    out: dict[str, list[dict[str, Any]]] = {name: [] for name in GROUPS}
    for task in tasks:
        out[group_of(task, now=now)].append(task)
    out["all"] = list(tasks)
    return out


async def add_task(
    session: AsyncSession,
    *,
    owner_id: UUID,
    title: str,
    due_at: Any = None,
    priority: str = "normal",
    source: str = "app",
) -> dict[str, Any]:
    """Create one task. A duplicate (same title, same time) returns the row."""
    clean = (title or "").strip()
    if not clean:
        raise TaskRefused("المهمة محتاجة عنوان")

    due_at = _as_datetime(due_at)

    existing = (
        await session.execute(
            text(
                """
                SELECT id, title, status, priority, due_at, source, created_at, updated_at
                FROM public.kemet_user_tasks
                WHERE owner_id = :owner_id
                  AND lower(btrim(title)) = lower(btrim(:title))
                  AND COALESCE(due_at, 'epoch'::timestamptz)
                      = COALESCE(:due_at, 'epoch'::timestamptz)
                """
            ),
            {"owner_id": owner_id, "title": clean, "due_at": due_at},
        )
    ).mappings().first()

    if existing is not None:
        return {**_row(existing), "created": False}

    row = (
        await session.execute(
            text(
                """
                INSERT INTO public.kemet_user_tasks (
                    owner_id, title, status, priority, due_at, source
                )
                VALUES (
                    :owner_id, :title, 'new', :priority, :due_at, :source
                )
                RETURNING id, title, status, priority, due_at, source,
                          created_at, updated_at
                """
            ),
            {
                "owner_id": owner_id,
                "title": clean,
                "priority": priority,
                "due_at": due_at,
                "source": source,
            },
        )
    ).mappings().first()

    await session.execute(
        text(
            """
            INSERT INTO public.kemet_user_task_events (
                task_id, owner_id, from_status, to_status, note
            )
            VALUES (:task_id, :owner_id, NULL, 'new', :note)
            """
        ),
        {
            "task_id": row["id"],
            "owner_id": owner_id,
            "note": json.dumps({"source": source}, ensure_ascii=False),
        },
    )

    return {**_row(row), "created": True}


async def set_status(
    session: AsyncSession,
    *,
    owner_id: UUID,
    task_id: UUID,
    status: str,
    note: str | None = None,
) -> dict[str, Any]:
    """Move a task along an allowed transition. Anything else is refused."""
    row = (
        await session.execute(
            text(
                """
                SELECT id, status
                FROM public.kemet_user_tasks
                WHERE id = :task_id AND owner_id = :owner_id
                FOR UPDATE
                """
            ),
            {"task_id": task_id, "owner_id": owner_id},
        )
    ).mappings().first()

    if row is None:
        raise TaskRefused("المهمة مش موجودة")

    allowed = TRANSITIONS.get(row["status"], ())
    if status not in allowed:
        raise TaskRefused(
            f"مش مسموح ننقل المهمة من {row['status']} لـ{status}"
        )

    updated = (
        await session.execute(
            text(
                """
                UPDATE public.kemet_user_tasks
                SET status = :status, updated_at = now()
                WHERE id = :task_id AND owner_id = :owner_id
                RETURNING id, title, status, priority, due_at, source,
                          created_at, updated_at
                """
            ),
            {"status": status, "task_id": task_id, "owner_id": owner_id},
        )
    ).mappings().first()

    await session.execute(
        text(
            """
            INSERT INTO public.kemet_user_task_events (
                task_id, owner_id, from_status, to_status, note
            )
            VALUES (:task_id, :owner_id, :from_status, :to_status, :note)
            """
        ),
        {
            "task_id": task_id,
            "owner_id": owner_id,
            "from_status": row["status"],
            "to_status": status,
            "note": note,
        },
    )

    return _row(updated)


async def history(
    session: AsyncSession, *, owner_id: UUID, task_id: UUID
) -> list[dict[str, Any]]:
    rows = (
        await session.execute(
            text(
                """
                SELECT from_status, to_status, note, created_at
                FROM public.kemet_user_task_events
                WHERE task_id = :task_id AND owner_id = :owner_id
                ORDER BY created_at
                """
            ),
            {"task_id": task_id, "owner_id": owner_id},
        )
    ).mappings().all()

    return [
        {
            "from": row["from_status"],
            "to": row["to_status"],
            "note": row["note"],
            "at": row["created_at"].isoformat(),
        }
        for row in rows
    ]

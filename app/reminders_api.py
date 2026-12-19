"""HTTP endpoints for reminders. Times in and out are Cairo wall-clock."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import _error, _get_owner_recipient, _iso, _owner_id
from app.db import get_session
from app.reminders import (
    DEFAULT_TIMEZONE,
    ReminderError,
    ReminderRepository,
    get_zone,
)
from app.security import get_current_user

router = APIRouter(prefix="/api/reminders", tags=["KEMET Reminders"])


class ReminderCreate(BaseModel):
    recipient_id: UUID
    message: str = Field(min_length=1, max_length=4000)
    # Local wall-clock start, e.g. "2026-12-06T09:00", in `timezone`.
    at: datetime
    recurrence: Literal["once", "daily", "weekly", "interval"] = "once"
    interval_minutes: int | None = Field(default=None, ge=5, le=525600)
    timezone: str = DEFAULT_TIMEZONE


class ReminderUpdate(BaseModel):
    message: str | None = Field(default=None, min_length=1, max_length=4000)
    at: datetime | None = None
    recurrence: Literal["once", "daily", "weekly", "interval"] | None = None
    interval_minutes: int | None = Field(default=None, ge=5, le=525600)
    timezone: str | None = None
    enabled: bool | None = None


def _local(value: datetime | None, zone_name: str) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(get_zone(zone_name)).strftime("%Y-%m-%d %H:%M")


def _json(row: dict[str, Any]) -> dict[str, Any]:
    zone_name = row["timezone"]
    return {
        "id": str(row["id"]),
        "recipient_id": str(row["recipient_id"]),
        "provider": row["provider"],
        "message": row["message"],
        "timezone": zone_name,
        "at": row["anchor_local"].strftime("%Y-%m-%dT%H:%M"),
        "recurrence": row["recurrence_kind"],
        "interval_minutes": row["interval_minutes"],
        "enabled": row["enabled"],
        "paused": not row["enabled"] and row["next_fire_at"] is not None,
        "completed": not row["enabled"] and row["next_fire_at"] is None,
        "next_fire_at": _iso(row["next_fire_at"]),
        "next_fire_local": _local(row["next_fire_at"], zone_name),
        "last_fired_at": _iso(row["last_fired_at"]),
        "fire_count": row["fire_count"],
        "last_error": row["last_error"],
    }


def _bad(exc: Exception):
    return _error("invalid_reminder", str(exc), 422)


@router.get("")
async def list_reminders(
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    rows = await ReminderRepository(session).list(owner_id=_owner_id(user))
    return {"count": len(rows), "items": [_json(r) for r in rows]}


@router.post("", status_code=201)
async def create_reminder(
    body: ReminderCreate,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)
    recipient = await _get_owner_recipient(
        session, owner_id=owner_id, recipient_id=body.recipient_id
    )
    if recipient is None:
        raise _error("recipient_not_found", "Recipient was not found.", 404)

    try:
        row = await ReminderRepository(session).create(
            owner_id=owner_id,
            recipient=dict(recipient),
            message=body.message,
            anchor_local=body.at,
            kind=body.recurrence,
            interval_minutes=body.interval_minutes,
            timezone_name=body.timezone,
        )
    except ReminderError as exc:
        raise _bad(exc)

    await session.commit()
    return _json(row)


@router.patch("/{reminder_id}")
async def update_reminder(
    reminder_id: UUID,
    body: ReminderUpdate,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    changes: dict[str, Any] = {}
    if body.message is not None:
        changes["message"] = body.message
    if body.at is not None:
        changes["anchor_local"] = body.at
    if body.recurrence is not None:
        changes["recurrence_kind"] = body.recurrence
    if body.interval_minutes is not None:
        changes["interval_minutes"] = body.interval_minutes
    if body.timezone is not None:
        changes["timezone"] = body.timezone
    if body.enabled is not None:
        changes["enabled"] = body.enabled

    try:
        row = await ReminderRepository(session).update(
            owner_id=_owner_id(user),
            reminder_id=reminder_id,
            changes=changes,
        )
    except ReminderError as exc:
        raise _bad(exc)

    if row is None:
        raise _error("reminder_not_found", "Reminder was not found.", 404)

    await session.commit()
    return _json(row)


@router.delete("/{reminder_id}")
async def delete_reminder(
    reminder_id: UUID,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    removed = await ReminderRepository(session).delete(
        owner_id=_owner_id(user), reminder_id=reminder_id
    )
    if not removed:
        raise _error("reminder_not_found", "Reminder was not found.", 404)
    await session.commit()
    return {"deleted": True}

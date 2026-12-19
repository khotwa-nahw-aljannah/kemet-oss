"""HTTP endpoints for the briefing: read it, and switch the push on or off."""

from __future__ import annotations

from datetime import time
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import _error, _get_owner_recipient, _owner_id
from app.briefing import BriefingRepository, collect
from app.db import get_session
from app.reminders import DEFAULT_TIMEZONE
from app.security import get_current_user

router = APIRouter(prefix="/api/briefing", tags=["KEMET Briefing"])


class BriefingSettings(BaseModel):
    enabled: bool = False
    recipient_id: UUID | None = None
    # "HH:MM" local wall-clock time.
    at: str = Field(default="07:30", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    timezone: str = DEFAULT_TIMEZONE


@router.get("")
async def briefing(
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)
    data = await collect(session, owner_id)
    data["push"] = await BriefingRepository(session).get(owner_id)
    return data


@router.put("/settings")
async def save_settings(
    body: BriefingSettings,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)
    if body.enabled:
        if body.recipient_id is None:
            raise _error("invalid_briefing", "اختار مين يستلم الملخص.", 422)
        recipient = await _get_owner_recipient(
            session, owner_id=owner_id, recipient_id=body.recipient_id
        )
        if recipient is None:
            raise _error("invalid_briefing", "جهة الاتصال دي مش موجودة.", 422)
    hour, minute = (int(part) for part in body.at.split(":"))
    try:
        await BriefingRepository(session).save(
            owner_id,
            enabled=body.enabled,
            recipient_id=body.recipient_id,
            at=time(hour, minute),
            timezone_name=body.timezone,
        )
    except Exception as exc:
        await session.rollback()
        raise _error("invalid_briefing", str(exc)[:200], 422)
    await session.commit()
    return await BriefingRepository(session).get(owner_id)

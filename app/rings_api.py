"""HTTP endpoints for rings.

Starting a ring is one approval for the whole ring: the person named, the
words, the interval and the cap. Every repeat after that is delivered
under that single decision. Cancelling stops it immediately.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app import tts
from app.api import _error, _iso, _owner_id
from app.db import get_session
from app.rings import (
    MAX_INTERVAL_MINUTES,
    MAX_MESSAGE,
    MAX_REPEATS,
    MIN_INTERVAL_MINUTES,
    RingError,
    RingRepository,
)
from app.security import get_current_user

router = APIRouter(prefix="/api/rings", tags=["KEMET Rings"])


class RingCreate(BaseModel):
    recipient_id: UUID
    message: str = Field(min_length=1, max_length=MAX_MESSAGE)
    interval_minutes: int = Field(
        default=5, ge=MIN_INTERVAL_MINUTES, le=MAX_INTERVAL_MINUTES
    )
    max_repeats: int = Field(default=5, ge=1, le=MAX_REPEATS)


def _json(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(row["id"]),
        "recipient_id": str(row["recipient_id"]),
        "provider": row["provider"],
        "message": row["message"],
        "interval_minutes": row["interval_minutes"],
        "max_repeats": row["max_repeats"],
        "sent_count": row["sent_count"],
        "status": row["status"],
        "started_at": _iso(row["started_at"]),
        "next_at": _iso(row["next_at"]),
        "ended_at": _iso(row["ended_at"]),
        "last_error": row["last_error"],
        "has_voice": row["media_id"] is not None,
    }


@router.get("/capabilities")
async def ring_capabilities(user=Depends(get_current_user)):
    """Whether spoken rings are available on this machine."""
    return {
        "speech": tts.installed(),
        "ffmpeg": tts.ffmpeg_path() is not None,
        "voice": tts.DEFAULT_VOICE,
        "fallback": "text",
    }


@router.get("")
async def list_rings(
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    rows = await RingRepository(session).active(owner_id=_owner_id(user))
    return {"count": len(rows), "items": [_json(r) for r in rows]}


@router.post("", status_code=201)
async def start_ring(
    body: RingCreate,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    try:
        row = await RingRepository(session).start(
            owner_id=_owner_id(user),
            recipient_id=body.recipient_id,
            message=body.message,
            interval_minutes=body.interval_minutes,
            max_repeats=body.max_repeats,
        )
    except RingError as exc:
        raise _error("invalid_ring", str(exc), 422)

    await session.commit()
    return _json(row)


@router.post("/{ring_id}/cancel")
async def cancel_ring(
    ring_id: UUID,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    row = await RingRepository(session).cancel(
        owner_id=_owner_id(user), ring_id=ring_id
    )
    if row is None:
        raise _error("ring_not_found", "Ring was not found or already ended.", 404)
    await session.commit()
    return _json(row)

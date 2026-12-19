"""Ask KEMET for a video: draw the pictures, cut them into a reel.

There is no free text-to-video model (Workers AI lists none, Pollinations
serves images and text only), so the honest free video is motion on
stills: a few pictures drawn through the normal image path, then local
ffmpeg pushes, crossfades and draws the Arabic line. This router connects
that to the same storage, draft and delivery the app already has for
images, so a reel is a file like any other.

The build takes tens of seconds, so a chat reply cannot wait for it. The
routes here are for a caller that can: the app, or a background job.
"""

from __future__ import annotations

import logging
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app import image_gen, video_gen
from app.api import _error, _get_owner_recipient, _owner_id
from app.config import settings
from app.db import get_session
from app.media import MediaError, MediaStore, media_payload
from app.outbox_repository import (
    OutboxConflict,
    OutboxError,
    OutboxNotFound,
    OutboxRepository,
)
from app.security import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["KEMET Video"])

MAX_PICTURES = 6


class ReelRequest(BaseModel):
    prompts: list[str] = Field(min_length=1, max_length=MAX_PICTURES)
    text: str = Field(default="", max_length=400)
    seconds_per_picture: float = Field(default=4.0, ge=2.0, le=8.0)


async def _build(body: ReelRequest) -> tuple[bytes, list[str]]:
    """One shared build, so a reel is made the same way everywhere."""
    return await video_gen.build_from_prompts(
        body.prompts,
        text=body.text,
        seconds_per_picture=body.seconds_per_picture,
        settings=settings,
    )


@router.get("/video/status")
async def video_status(user=Depends(get_current_user)):
    """What the video path can and cannot do right now, honestly."""
    report = video_gen.status()
    report["drawing_enabled"] = image_gen.enabled(settings)
    return report


@router.post("/video/reel", status_code=201)
async def make_reel(
    body: ReelRequest,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """Make one reel and keep it. Nothing is sent by this call."""
    owner_id = _owner_id(user)
    if not image_gen.enabled(settings):
        raise _error(
            "image_gen_disabled",
            "Image generation is off. Set KEMET_IMAGE_GEN=on to use it.",
            409,
        )

    try:
        data, captions = await _build(body)
    except image_gen.ImageRefused as exc:
        raise _error("image_refused", exc.reason_ar, 422)
    except image_gen.ImageUnavailable as exc:
        logger.info("reel drawing failed: %s", exc)
        raise _error("image_unavailable", str(exc), 503)
    except video_gen.VideoError as exc:
        logger.info("reel build failed: %s", exc)
        raise _error("video_unavailable", str(exc), 503)

    try:
        record = await MediaStore(session, data_dir=settings.data_dir).save(
            owner_id=owner_id,
            kind="video",
            filename=f"kemet-reel{uuid4().hex[:8]}.mp4",
            mime_type="video/mp4",
            data=data,
            source="video_gen",
        )
        await session.commit()
    except MediaError as exc:
        await session.rollback()
        raise _error("invalid_media", str(exc), 422)

    return {
        "media": {
            "id": str(record["id"]),
            "kind": record["kind"],
            "filename": record["filename"],
            "mime_type": record["mime_type"],
            "byte_size": record["byte_size"],
            "sha256": record["sha256"],
        },
        "pictures": len(body.prompts),
        "captions_ar": captions,
        "size": f"{video_gen.REEL_SIZE[0]}x{video_gen.REEL_SIZE[1]}",
        "fps": video_gen.REEL_FPS,
        "cannot": video_gen.status()["cannot"],
    }


@router.post("/conversations/{conversation_id}/video-draft", status_code=201)
async def create_video_draft(
    conversation_id: UUID,
    body: ReelRequest,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """Make a reel and draft it into a conversation for approval."""
    owner_id = _owner_id(user)
    if not image_gen.enabled(settings):
        raise _error(
            "image_gen_disabled",
            "Image generation is off. Set KEMET_IMAGE_GEN=on to use it.",
            409,
        )

    recipient = await _get_owner_recipient(
        session, owner_id=owner_id, recipient_id=conversation_id
    )
    if recipient is None:
        raise _error("conversation_not_found", "Conversation was not found.", 404)

    try:
        data, captions = await _build(body)
    except image_gen.ImageRefused as exc:
        raise _error("image_refused", exc.reason_ar, 422)
    except image_gen.ImageUnavailable as exc:
        logger.info("reel drawing failed: %s", exc)
        raise _error("image_unavailable", str(exc), 503)
    except video_gen.VideoError as exc:
        logger.info("reel build failed: %s", exc)
        raise _error("video_unavailable", str(exc), 503)

    caption = body.text.strip() or (captions[0] if captions else "الفيديو جاهز.")
    try:
        record = await MediaStore(session, data_dir=settings.data_dir).save(
            owner_id=owner_id,
            kind="video",
            filename=f"kemet-reel{uuid4().hex[:8]}.mp4",
            mime_type="video/mp4",
            data=data,
            source="video_gen",
        )
        created = await OutboxRepository(session).create_draft(
            owner_id=owner_id,
            connector_account_id=UUID(str(recipient["connector_account_id"])),
            recipient_id=conversation_id,
            provider=str(recipient["provider"]),
            message_kind="video",
            payload=media_payload(record, caption),
            idempotency_key=f"video-draft:{uuid4().hex}",
        )
        await session.commit()
    except MediaError as exc:
        await session.rollback()
        raise _error("invalid_media", str(exc), 422)
    except OutboxConflict as exc:
        await session.rollback()
        raise _error("outbox_conflict", str(exc), 409)
    except OutboxNotFound as exc:
        await session.rollback()
        raise _error("not_found", str(exc), 404)
    except OutboxError as exc:
        await session.rollback()
        raise _error("outbox_error", str(exc), 400)

    return {
        "id": str(created["id"]),
        "status": created.get("status", "draft"),
        "delivery_outcome": created.get("delivery_outcome", "pending"),
        "payload_digest": created["payload_digest"],
        "message_kind": "video",
        "media_id": str(record["id"]),
        "caption_ar": caption,
    }

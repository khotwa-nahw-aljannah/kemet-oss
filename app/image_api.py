"""Ask KEMET for an image: make one, or draft it into a conversation.

The generation itself is free and lives in app/image_gen.py, which also
records what free actually means. This router only connects it to the
storage, approval and delivery the app already has: a generated image is a
file like any other, so the same outbox row, the same digest and the same
worker send it.
"""

from __future__ import annotations

import logging
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app import image_gen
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

router = APIRouter(prefix="/api", tags=["KEMET Images"])


class ImageRequest(BaseModel):
    prompt: str = Field(min_length=2, max_length=image_gen.MAX_PROMPT_CHARACTERS)
    size: int = Field(default=1024, ge=256, le=2048)
    # "auto" reads the words of the request; "vertical" is a reel frame.
    aspect: str = Field(default="auto", pattern="^(auto|square|vertical)$")


def _extension(mime_type: str) -> str:
    return ".png" if mime_type == "image/png" else ".jpg"


@router.get("/image/status")
async def image_status(user=Depends(get_current_user)):
    """What the image path can and cannot do right now, honestly."""
    return image_gen.status(settings)


@router.post("/image/generate", status_code=201)
async def generate_image(
    body: ImageRequest,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """Make one image and keep it. Nothing is sent by this call."""
    owner_id = _owner_id(user)
    if not image_gen.enabled(settings):
        raise _error(
            "image_gen_disabled",
            "Image generation is off. Set KEMET_IMAGE_GEN=on to use it.",
            409,
        )

    try:
        generated, spec = await image_gen.generate_for_text(
            body.prompt,
            size=body.size,
            vertical=body.aspect == "vertical",
            settings=settings,
        )
    except image_gen.ImageRefused as exc:
        raise _error("image_refused", exc.reason_ar, 422)
    except image_gen.ImageUnavailable as exc:
        logger.info("image generation failed: %s", exc)
        raise _error("image_unavailable", str(exc), 503)

    try:
        record = await MediaStore(session, data_dir=settings.data_dir).save(
            owner_id=owner_id,
            kind="image",
            filename=f"kemet-image{uuid4().hex[:8]}{_extension(generated.mime_type)}",
            mime_type=generated.mime_type,
            data=generated.data,
            source="image_gen",
        )
    except MediaError as exc:
        raise _error("invalid_media", str(exc), 422)

    await session.commit()
    return {
        "media": {
            "id": str(record["id"]),
            "kind": record["kind"],
            "filename": record["filename"],
            "mime_type": record["mime_type"],
            "byte_size": record["byte_size"],
            "sha256": record["sha256"],
        },
        "provider": generated.provider,
        "prompt_en": spec.prompt_en,
        "caption_ar": spec.caption_ar,
        "width": generated.width,
        "height": generated.height,
        "limits_ar": image_gen.HONEST_LIMITS_AR,
    }


@router.post("/conversations/{conversation_id}/image-draft", status_code=201)
async def create_image_draft(
    conversation_id: UUID,
    body: ImageRequest,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """Generate an image and draft it into a conversation for approval."""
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
        generated, spec = await image_gen.generate_for_text(
            body.prompt,
            size=body.size,
            vertical=body.aspect == "vertical",
            settings=settings,
        )
    except image_gen.ImageRefused as exc:
        raise _error("image_refused", exc.reason_ar, 422)
    except image_gen.ImageUnavailable as exc:
        logger.info("image draft failed: %s", exc)
        raise _error("image_unavailable", str(exc), 503)

    try:
        record = await MediaStore(session, data_dir=settings.data_dir).save(
            owner_id=owner_id,
            kind="image",
            filename=f"kemet-image{uuid4().hex[:8]}{_extension(generated.mime_type)}",
            mime_type=generated.mime_type,
            data=generated.data,
            source="image_gen",
        )
        created = await OutboxRepository(session).create_draft(
            owner_id=owner_id,
            connector_account_id=UUID(str(recipient["connector_account_id"])),
            recipient_id=conversation_id,
            provider=str(recipient["provider"]),
            message_kind="image",
            payload=media_payload(record, spec.caption_ar),
            idempotency_key=f"image-draft:{uuid4().hex}",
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
        "message_kind": "image",
        "media_id": str(record["id"]),
        "provider": generated.provider,
        "prompt_en": spec.prompt_en,
        "caption_ar": spec.caption_ar,
    }

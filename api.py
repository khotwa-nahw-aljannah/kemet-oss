from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app import unified
from app.brain.drafting import BrainService
from app.config import settings
from app.db import get_session
from app.memory_repository import MemoryRepository
from app.security import get_current_user
from app.outbox_repository import (
    OutboxConflict,
    OutboxError,
    OutboxNotFound,
    OutboxRepository,
)


router = APIRouter(prefix="/api", tags=["KEMET Mobile API"])


def _sse_frame(payload: dict) -> str:
    """إطار SSE واحد. مساعد مستقل عشان يُستخدم قبل ما `chunks` تتعرف."""
    import json as _j

    return "data: " + _j.dumps(payload, ensure_ascii=False) + "\n\n"

logger = logging.getLogger(__name__)


def _owner_id(user: Any) -> UUID:
    value = getattr(user, "id", None)
    if value is None:
        raise HTTPException(
            status_code=401,
            detail={
                "error": {
                    "code": "unauthenticated",
                    "message": "Authentication is required.",
                }
            },
        )
    return UUID(str(value))


def _error(
    code: str,
    message: str,
    http_status: int,
) -> HTTPException:
    return HTTPException(
        status_code=http_status,
        detail={
            "error": {
                "code": code,
                "message": message,
            }
        },
    )


def _field(record: Any, name: str, default=None):
    if isinstance(record, dict):
        return record.get(name, default)
    if hasattr(record, name):
        return getattr(record, name)
    try:
        return record[name]
    except (KeyError, TypeError, IndexError):
        return default


def _iso(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def _message_text(payload: Any) -> str:
    if not isinstance(payload, dict):
        return ""
    value = payload.get("text")
    return value if isinstance(value, str) else ""


_MEDIA_KINDS = {"image", "document", "audio", "voice", "video", "sticker"}


def _media_json(kind, *, filename=None, mime=None, size=None):
    """What arrived or was sent as a file. The bytes are not stored for
    inbound messages yet, only what the provider told us about them."""
    if kind not in _MEDIA_KINDS:
        return None
    return {
        "kind": kind,
        "filename": filename,
        "mime_type": mime,
        "byte_size": size,
    }


def _message_json(row: Any) -> dict:
    payload = _field(row, "payload", {}) or {}

    return {
        "id": str(_field(row, "id")),
        "conversation_id": str(_field(row, "recipient_id")),
        "provider": _field(row, "provider"),
        "message_kind": _field(row, "message_kind"),
        "text": _message_text(payload)
        or (
            payload.get("caption", "")
            if isinstance(payload, dict) and payload.get("media_id")
            else ""
        ),
        "status": _field(row, "status"),
        "delivery_outcome": _field(row, "delivery_outcome"),
        "provider_message_id": _field(row, "provider_message_id"),
        "created_at": _iso(_field(row, "created_at")),
        "sent_at": _iso(_field(row, "sent_at")),
        "direction": "outbound",
        "media": _media_json(
            _field(row, "message_kind"),
            filename=payload.get("filename") if isinstance(payload, dict) else None,
            mime=payload.get("mime_type") if isinstance(payload, dict) else None,
            size=payload.get("byte_size") if isinstance(payload, dict) else None,
        ),
        "template_name": (
            payload.get("name")
            if _field(row, "message_kind") == "template"
            and isinstance(payload, dict)
            else None
        ),
    }


def _inbound_json(row: Any) -> dict:
    return {
        "id": str(_field(row, "id")),
        "conversation_id": str(_field(row, "recipient_id")),
        "provider": _field(row, "provider"),
        "message_kind": _field(row, "message_kind"),
        "text": _field(row, "body") or _field(row, "transcript") or "",
        "transcript": _field(row, "transcript"),
        "status": "received",
        "delivery_outcome": None,
        "provider_message_id": _field(row, "provider_message_id"),
        "created_at": _iso(_field(row, "created_at")),
        "sent_at": None,
        "direction": "inbound",
        "media": _media_json(
            _field(row, "message_kind"),
            filename=_field(row, "media_filename"),
            mime=_field(row, "media_mime"),
            size=_field(row, "media_size"),
        ),
        "template_name": None,
    }


class DraftRequest(BaseModel):
    connector_account_id: UUID
    recipient_id: UUID
    provider: str = Field(min_length=1, max_length=32)
    message_kind: str = Field(min_length=1, max_length=32)
    payload: dict
    idempotency_key: str = Field(min_length=8, max_length=200)


class DraftReplyRequest(BaseModel):
    instruction: str | None = Field(default=None, max_length=500)


class ApproveRequest(BaseModel):
    expected_payload_digest: str = Field(min_length=32, max_length=128)


class SendTextRequest(BaseModel):
    connector_account_id: UUID
    recipient_id: UUID
    provider: str = Field(min_length=1, max_length=32)
    text: str = Field(min_length=1, max_length=4096)
    idempotency_key: str = Field(min_length=8, max_length=200)


def _validate_provider(provider: str):
    if provider not in {"telegram", "whatsapp"}:
        raise _error(
            "invalid_provider",
            "Provider must be telegram or whatsapp.",
            400,
        )


def _validate_message_kind(message_kind: str):
    if message_kind not in {"text", "template"}:
        raise _error(
            "invalid_message_kind",
            "Unsupported message kind.",
            400,
        )


async def _get_owner_recipient(
    session: AsyncSession,
    *,
    owner_id: UUID,
    recipient_id: UUID,
):
    result = await session.execute(
        text(
            """
            SELECT id, owner_id, connector_account_id, provider,
                   display_name, provider_recipient_id
            FROM kemet_trusted_recipients
            WHERE id = :recipient_id
              AND owner_id = :owner_id
              AND revoked_at IS NULL
            """
        ),
        {
            "recipient_id": recipient_id,
            "owner_id": owner_id,
        },
    )
    return result.mappings().first()


async def _person_conversations(
    session: AsyncSession,
    *,
    owner_id: UUID,
    limit: int,
    before: datetime | None,
):
    """
    One row per person, not per channel.

    Every trusted recipient carries the person it belongs to (its own id when
    nobody linked it), so a question answered on WhatsApp and Telegram shows
    as one conversation with the channels it reached.
    """
    result = await session.execute(
        text(
            """
            WITH recipients AS (
                SELECT
                    id,
                    connector_account_id,
                    provider,
                    display_name,
                    COALESCE(person_id, id) AS person_id
                FROM public.kemet_trusted_recipients
                WHERE owner_id = :owner_id
                  AND revoked_at IS NULL
            ),
            messages AS (
                SELECT
                    r.person_id,
                    r.provider,
                    o.id AS message_id,
                    o.message_kind,
                    o.payload,
                    o.status,
                    o.delivery_outcome,
                    o.provider_message_id,
                    o.created_at,
                    o.sent_at,
                    'outbound'::text AS direction
                FROM recipients AS r
                JOIN public.kemet_connector_outbox AS o
                  ON o.recipient_id = r.id
                 AND o.owner_id = :owner_id
                UNION ALL
                SELECT
                    r.person_id,
                    r.provider,
                    i.id,
                    i.message_kind,
                    jsonb_build_object(
                        'text',
                        COALESCE(i.body, i.transcript, '')
                    ),
                    'received'::text,
                    NULL::text,
                    i.provider_message_id,
                    i.created_at,
                    NULL::timestamptz,
                    'inbound'::text
                FROM recipients AS r
                JOIN public.kemet_inbound_messages AS i
                  ON i.recipient_id = r.id
                 AND i.owner_id = :owner_id
            ),
            newest AS (
                SELECT DISTINCT ON (person_id) *
                FROM messages
                ORDER BY person_id, created_at DESC, message_id DESC
            )
            SELECT
                n.person_id,
                n.provider,
                n.message_id,
                n.message_kind,
                n.payload,
                n.status,
                n.delivery_outcome,
                n.provider_message_id,
                n.created_at,
                n.sent_at,
                n.direction
            FROM newest AS n
            WHERE (
                CAST(:before AS timestamptz) IS NULL
                OR n.created_at < CAST(:before AS timestamptz)
            )
            ORDER BY n.created_at DESC, n.message_id DESC
            LIMIT :limit
            """
        ),
        {"owner_id": owner_id, "before": before, "limit": limit},
    )

    rows = result.mappings().all()

    channel_rows = (
        await session.execute(
            text(
                """
                SELECT
                    COALESCE(person_id, id) AS person_id,
                    id,
                    provider,
                    connector_account_id,
                    display_name,
                    provider_recipient_id
                FROM public.kemet_trusted_recipients
                WHERE owner_id = :owner_id
                  AND revoked_at IS NULL
                ORDER BY
                    CASE provider WHEN 'telegram' THEN 0 ELSE 1 END,
                    created_at
                """
            ),
            {"owner_id": owner_id},
        )
    ).mappings().all()

    by_person: dict[str, list[dict]] = {}
    seen_channels: set[tuple[str, tuple[str, str]]] = set()
    for channel in channel_rows:
        # One entry per reachable channel: two rows for the same number would
        # otherwise show as two channels in the same conversation.
        key = (str(channel["person_id"]), unified.channel_key(
            channel["provider"], channel["provider_recipient_id"]
        ))
        if key in seen_channels:
            continue
        seen_channels.add(key)
        by_person.setdefault(str(channel["person_id"]), []).append(dict(channel))

    items = []
    for row in rows:
        channels = by_person.get(str(row["person_id"]), [])
        primary = channels[0] if channels else None

        items.append(
            {
                "id": str(row["person_id"]),
                "person_id": str(row["person_id"]),
                "recipient_id": str(primary["id"]) if primary else None,
                "connector_account_id": (
                    str(primary["connector_account_id"]) if primary else None
                ),
                "provider": primary["provider"] if primary else row["provider"],
                "title": (
                    "كيميت"
                    if str(row["person_id"]) == str(owner_id)
                    else (primary or {}).get("display_name") or "محادثة"
                ),
                "unified": True,
                "channels": [
                    {
                        "recipient_id": str(channel["id"]),
                        "provider": channel["provider"],
                        "connector_account_id": str(
                            channel["connector_account_id"]
                        ),
                    }
                    for channel in channels
                ],
                "last_message": {
                    "id": str(row["message_id"]),
                    "text": _message_text(row["payload"]),
                    "message_kind": row["message_kind"],
                    "status": row["status"],
                    "delivery_outcome": row["delivery_outcome"],
                    "provider_message_id": row["provider_message_id"],
                    "created_at": _iso(row["created_at"]),
                    "direction": row["direction"],
                },
                "updated_at": _iso(row["created_at"]),
            }
        )

    next_before = None
    if len(items) == limit:
        oldest = min(row["created_at"] for row in rows)
        next_before = _iso(oldest)

    return {"items": items, "next_before": next_before}


async def _person_thread(
    session: AsyncSession,
    *,
    owner_id: UUID,
    person_id: UUID,
    limit: int,
    before: datetime | None,
    before_id: UUID | None,
):
    """
    The whole thread with one person: both channels, in one list.

    Returns None when the id is not a person this owner has, so the caller
    keeps its existing not-found behaviour.
    """
    channels = await unified.channels_for_person(
        session,
        owner_id=owner_id,
        person_id=person_id,
    )
    if not channels:
        return None

    result = await session.execute(
        text(
            """
            WITH person_recipients AS (
                SELECT id
                FROM public.kemet_trusted_recipients
                WHERE owner_id = :owner_id
                  AND COALESCE(person_id, id) = :person_id
                  AND revoked_at IS NULL
            )
            SELECT *
            FROM (
                SELECT
                    o.id,
                    o.recipient_id,
                    o.provider,
                    o.message_kind,
                    o.payload,
                    o.status,
                    o.delivery_outcome,
                    o.provider_message_id,
                    o.created_at,
                    o.sent_at,
                    'outbound'::text AS direction,
                    NULL::text AS body,
                    NULL::text AS transcript,
                    NULL::text AS media_mime,
                    NULL::bigint AS media_size,
                    NULL::text AS media_filename
                FROM public.kemet_connector_outbox AS o
                WHERE o.owner_id = :owner_id
                  AND o.recipient_id IN (
                      SELECT id FROM person_recipients
                  )
                UNION ALL
                SELECT
                    i.id,
                    i.recipient_id,
                    i.provider,
                    i.message_kind,
                    NULL::jsonb,
                    'received'::text,
                    NULL::text,
                    i.provider_message_id,
                    i.created_at,
                    NULL::timestamptz,
                    'inbound'::text,
                    i.body,
                    i.transcript,
                    i.media_mime,
                    i.media_size,
                    i.media_filename
                FROM public.kemet_inbound_messages AS i
                WHERE i.owner_id = :owner_id
                  AND i.recipient_id IN (
                      SELECT id FROM person_recipients
                  )
            ) AS thread
            WHERE (
                CAST(:before AS timestamptz) IS NULL
                OR (created_at, id) < (
                    CAST(:before AS timestamptz),
                    COALESCE(
                        :before_id,
                        '00000000-0000-0000-0000-000000000000'::uuid
                    )
                )
            )
            ORDER BY created_at DESC, id DESC
            LIMIT :limit
            """
        ),
        {
            "owner_id": owner_id,
            "person_id": person_id,
            "before": before,
            "before_id": before_id,
            "limit": limit,
        },
    )

    rows = result.mappings().all()

    items = [
        _inbound_json(row) if row["direction"] == "inbound" else _message_json(row)
        for row in rows
    ]
    items.sort(key=lambda item: (item["created_at"] or "", item["id"]))

    return {
        "conversation_id": str(person_id),
        "unified": True,
        "delivery": await _turn_delivery(
            session,
            owner_id=owner_id,
            person_id=person_id,
            limit=limit,
        ),
        "channels": [
            {
                "provider": channel["provider"],
                "recipient_id": str(channel["id"]),
            }
            for channel in channels
        ],
        "items": items,
        "next_before": (
            _iso(rows[-1]["created_at"]) if len(rows) == limit else None
        ),
        "next_before_id": (
            str(rows[-1]["id"]) if len(rows) == limit else None
        ),
    }


async def _turn_delivery(
    session: AsyncSession,
    *,
    owner_id: UUID,
    person_id: UUID,
    limit: int,
) -> list[dict[str, Any]]:
    """What each recent turn was delivered on, and what it skipped.

    The fan-out writes one draft per channel of the person and records a skip
    with its reason when a channel cannot take the reply at all - WhatsApp
    outside the 24-hour service window is the one that happens. The turn row
    kept that note and nothing read it, so the app showed a question with no
    sign that one surface never received the answer, and a working skip looked
    like a fault. Nothing here changes a reply; it only shows what happened.
    """
    rows = (
        await session.execute(
            text(
                """
                SELECT id, status, delivery_note, created_at, answered_at
                FROM public.kemet_turns
                WHERE owner_id = :owner_id
                  AND person_id = :person_id
                ORDER BY created_at DESC
                LIMIT :limit
                """
            ),
            {
                "owner_id": owner_id,
                "person_id": person_id,
                "limit": limit,
            },
        )
    ).mappings().all()

    turns: list[dict[str, Any]] = []
    for row in rows:
        note = row["delivery_note"] or {}
        if isinstance(note, str):
            try:
                note = json.loads(note)
            except ValueError:
                note = {}
        channels: list[dict[str, Any]] = []
        for draft in note.get("drafts", []) or []:
            if not isinstance(draft, dict):
                continue
            channels.append(
                {
                    "provider": draft.get("provider"),
                    "recipient_id": draft.get("recipient_id"),
                    "status": draft.get("status") or "drafted",
                    "reason": draft.get("error"),
                }
            )
        for skip in note.get("skipped", []) or []:
            if not isinstance(skip, dict):
                continue
            channels.append(
                {
                    "provider": skip.get("provider"),
                    "recipient_id": skip.get("recipient_id"),
                    "status": "skipped",
                    "reason": skip.get("reason"),
                }
            )
        turns.append(
            {
                "turn_id": str(row["id"]),
                "status": row["status"],
                "at": _iso(row["created_at"]),
                "answered_at": _iso(row["answered_at"])
                if row["answered_at"]
                else None,
                "channels": channels,
            }
        )
    return turns


async def _get_owner_message(
    session: AsyncSession,
    *,
    owner_id: UUID,
    message_id: UUID,
):
    result = await session.execute(
        text(
            """
            SELECT *
            FROM kemet_connector_outbox
            WHERE id = :message_id
              AND owner_id = :owner_id
            """
        ),
        {
            "message_id": message_id,
            "owner_id": owner_id,
        },
    )
    return result.mappings().first()


@router.get("/health")
async def health():
    return {
        "ok": True,
        "service": "kemet-api",
    }


@router.post(
    "/messages/drafts",
    status_code=status.HTTP_201_CREATED,
)
async def create_message_draft(
    body: DraftRequest,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)
    _validate_provider(body.provider)
    _validate_message_kind(body.message_kind)

    if body.message_kind == "text":
        if not isinstance(body.payload.get("text"), str):
            raise _error(
                "invalid_payload",
                "Text messages require payload.text.",
                400,
            )
        if not body.payload["text"].strip():
            raise _error(
                "invalid_payload",
                "Message text cannot be empty.",
                400,
            )

    try:
        repository = OutboxRepository(session)
        created = await repository.create_draft(
            owner_id=owner_id,
            connector_account_id=body.connector_account_id,
            recipient_id=body.recipient_id,
            provider=body.provider,
            message_kind=body.message_kind,
            payload=body.payload,
            idempotency_key=body.idempotency_key,
        )

        await session.commit()

        return {
            "id": str(_field(created, "id")),
            "status": _field(created, "status", "draft"),
            "delivery_outcome": _field(
                created,
                "delivery_outcome",
                "pending",
            ),
            "payload_digest": _field(created, "payload_digest"),
        }

    except OutboxConflict as exc:
        await session.rollback()
        raise _error("outbox_conflict", str(exc), 409)
    except OutboxNotFound as exc:
        await session.rollback()
        raise _error("not_found", str(exc), 404)
    except OutboxError as exc:
        await session.rollback()
        raise _error("outbox_error", str(exc), 400)


@router.post("/messages/{message_id}/approve")
async def approve_message(
    message_id: UUID,
    body: ApproveRequest,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)
    repository = OutboxRepository(session)

    try:
        result = await repository.approve(
            owner_id=owner_id,
            outbox_id=message_id,
            expected_payload_digest=body.expected_payload_digest,
        )
        await session.commit()

        row = await _get_owner_message(
            session,
            owner_id=owner_id,
            message_id=message_id,
        )

        return {
            "id": str(message_id),
            "status": _field(row, "status", "approved"),
            "delivery_outcome": _field(
                row,
                "delivery_outcome",
                "pending",
            ),
        }

    except OutboxNotFound as exc:
        await session.rollback()
        raise _error("not_found", str(exc), 404)
    except OutboxConflict as exc:
        await session.rollback()
        raise _error("outbox_conflict", str(exc), 409)
    except OutboxError as exc:
        await session.rollback()
        raise _error("outbox_error", str(exc), 400)


@router.post(
    "/messages",
    status_code=status.HTTP_202_ACCEPTED,
)
async def send_text_message(
    body: SendTextRequest,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)
    _validate_provider(body.provider)

    if not body.text.strip():
        raise _error(
            "invalid_text",
            "Message text cannot be empty.",
            400,
        )

    repository = OutboxRepository(session)

    try:
        created = await repository.create_draft(
            owner_id=owner_id,
            connector_account_id=body.connector_account_id,
            recipient_id=body.recipient_id,
            provider=body.provider,
            message_kind="text",
            payload={"text": body.text},
            idempotency_key=body.idempotency_key,
        )

        message_id = UUID(str(_field(created, "id")))
        payload_digest = _field(created, "payload_digest")

        if not payload_digest:
            raise _error(
                "missing_payload_digest",
                "The outbox did not return a payload digest.",
                500,
            )

        await repository.approve(
            owner_id=owner_id,
            outbox_id=message_id,
            expected_payload_digest=payload_digest,
        )

        await session.commit()

        row = await _get_owner_message(
            session,
            owner_id=owner_id,
            message_id=message_id,
        )

        return {
            "id": str(message_id),
            "status": _field(row, "status", "approved"),
            "delivery_outcome": _field(
                row,
                "delivery_outcome",
                "pending",
            ),
        }

    except OutboxNotFound as exc:
        await session.rollback()
        raise _error("not_found", str(exc), 404)
    except OutboxConflict as exc:
        await session.rollback()
        raise _error("outbox_conflict", str(exc), 409)
    except OutboxError as exc:
        await session.rollback()
        raise _error("outbox_error", str(exc), 400)


@router.get("/conversations")
async def list_conversations(
    limit: int = Query(default=50, ge=1, le=100),
    before: datetime | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)

    if unified.enabled(settings):
        try:
            return await _person_conversations(
                session,
                owner_id=owner_id,
                limit=limit,
                before=before,
            )
        except Exception as exc:  # the per-recipient list must still load
            logger.warning(
                "unified conversation list failed, falling back: %s",
                type(exc).__name__,
            )
            await session.rollback()

    result = await session.execute(
        text(
            """
            WITH outbound AS (
                SELECT
                    r.id AS recipient_id,
                    o.id AS message_id,
                    o.message_kind,
                    o.payload,
                    o.status,
                    o.delivery_outcome,
                    o.provider_message_id,
                    o.created_at,
                    o.sent_at,
                    'outbound'::text AS direction,
                    ROW_NUMBER() OVER (
                        PARTITION BY r.id
                        ORDER BY o.created_at DESC, o.id DESC
                    ) AS rn
                FROM kemet_trusted_recipients AS r
                JOIN kemet_connector_outbox AS o
                  ON o.recipient_id = r.id
                 AND o.owner_id = r.owner_id
                 AND o.connector_account_id = r.connector_account_id
                WHERE r.owner_id = :owner_id
                  AND r.revoked_at IS NULL
            ),
            inbound AS (
                SELECT
                    r.id AS recipient_id,
                    i.id AS message_id,
                    i.message_kind,
                    jsonb_build_object(
                        'text',
                        COALESCE(i.body, i.transcript, '')
                    ) AS payload,
                    'received'::text AS status,
                    NULL::text AS delivery_outcome,
                    i.provider_message_id,
                    i.created_at,
                    NULL::timestamptz AS sent_at,
                    'inbound'::text AS direction,
                    ROW_NUMBER() OVER (
                        PARTITION BY r.id
                        ORDER BY i.created_at DESC, i.id DESC
                    ) AS rn
                FROM kemet_trusted_recipients AS r
                JOIN kemet_inbound_messages AS i
                  ON i.recipient_id = r.id
                 AND i.owner_id = r.owner_id
                 AND i.connector_account_id = r.connector_account_id
                WHERE r.owner_id = :owner_id
                  AND r.revoked_at IS NULL
            ),
            latest AS (
                SELECT * FROM outbound WHERE rn = 1
                UNION ALL
                SELECT * FROM inbound WHERE rn = 1
            ),
            newest AS (
                SELECT DISTINCT ON (recipient_id) *
                FROM latest
                ORDER BY recipient_id, created_at DESC, message_id DESC
            )
            SELECT
                n.recipient_id,
                n.message_id,
                n.message_kind,
                n.payload,
                n.status,
                n.delivery_outcome,
                n.provider_message_id,
                n.created_at,
                n.sent_at,
                n.direction,
                r.connector_account_id,
                r.provider,
                r.display_name
            FROM newest AS n
            JOIN kemet_trusted_recipients AS r
              ON r.id = n.recipient_id
            WHERE (
                CAST(:before AS timestamptz) IS NULL
                OR n.created_at < CAST(:before AS timestamptz)
            )
            ORDER BY n.created_at DESC, n.message_id DESC
            LIMIT :limit
            """
        ),
        {
            "owner_id": owner_id,
            "before": before,
            "limit": limit,
        },
    )

    rows = result.mappings().all()

    items = []
    for row in rows:
        last_message = {
            "id": str(row["message_id"]),
            "text": _message_text(row["payload"]),
            "message_kind": row["message_kind"],
            "status": row["status"],
            "delivery_outcome": row["delivery_outcome"],
            "provider_message_id": row["provider_message_id"],
            "created_at": _iso(row["created_at"]),
        }

        items.append(
            {
                "id": str(row["recipient_id"]),
                "recipient_id": str(row["recipient_id"]),
                "connector_account_id": str(
                    row["connector_account_id"]
                ),
                "provider": row["provider"],
                "title": row["display_name"] or "Conversation",
                "last_message": last_message,
                "updated_at": _iso(row["created_at"]),
            }
        )

    # The page is ordered by recipient, so the only cursor that can continue
    # it is the oldest last-message time on this page. Without it the client
    # could never ask for the next page.
    next_before = None
    if len(items) == limit:
        oldest = min(row["created_at"] for row in rows)
        next_before = _iso(oldest)

    return {
        "items": items,
        "next_before": next_before,
    }


@router.get("/conversations/{conversation_id}/messages")
async def read_conversation(
    conversation_id: UUID,
    limit: int = Query(default=50, ge=1, le=100),
    before: datetime | None = None,
    before_id: UUID | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)

    if unified.enabled(settings):
        try:
            thread = await _person_thread(
                session,
                owner_id=owner_id,
                person_id=conversation_id,
                limit=limit,
                before=before,
                before_id=before_id,
            )
        except Exception as exc:  # the per-recipient thread must still load
            logger.warning(
                "unified conversation thread failed, falling back: %s",
                type(exc).__name__,
            )
            await session.rollback()
            thread = None
        if thread is not None:
            return thread

    recipient = await _get_owner_recipient(
        session,
        owner_id=owner_id,
        recipient_id=conversation_id,
    )
    if recipient is None:
        raise _error(
            "conversation_not_found",
            "Conversation was not found.",
            404,
        )

    result = await session.execute(
        text(
            """
            SELECT *
            FROM kemet_connector_outbox
            WHERE owner_id = :owner_id
              AND recipient_id = :recipient_id
              AND connector_account_id = :account_id
              AND (
                    CAST(:before AS timestamptz) IS NULL
                    OR (created_at, id) < (
                        CAST(:before AS timestamptz),
                        COALESCE(
                            :before_id,
                            '00000000-0000-0000-0000-000000000000'::uuid
                        )
                    )
              )
            ORDER BY created_at DESC, id DESC
            LIMIT :limit
            """
        ),
        {
            "owner_id": owner_id,
            "recipient_id": conversation_id,
            "account_id": recipient["connector_account_id"],
            "before": before,
            "before_id": before_id,
            "limit": limit,
        },
    )

    rows = result.mappings().all()

    # Inbound messages belong in the same thread: they are what opens the
    # WhatsApp service window, so the app has to show them next to the
    # replies they allow.
    inbound_result = await session.execute(
        text(
            """
            SELECT id, recipient_id, provider, message_kind, body,
                   provider_message_id, provider_event_at, created_at,
                   media_mime, media_size, media_filename,
                   transcript
            FROM public.kemet_inbound_messages
            WHERE owner_id = :owner_id
              AND recipient_id = :recipient_id
              AND connector_account_id = :account_id
            ORDER BY created_at DESC, id DESC
            LIMIT :limit
            """
        ),
        {
            "owner_id": owner_id,
            "recipient_id": conversation_id,
            "account_id": recipient["connector_account_id"],
            "limit": limit,
        },
    )

    items = [_message_json(row) for row in rows]
    items.extend(
        _inbound_json(row)
        for row in inbound_result.mappings().all()
    )
    items.sort(key=lambda item: (item["created_at"] or "", item["id"]))

    return {
        "conversation_id": str(conversation_id),
        "items": items,
        "next_before": (
            _iso(rows[-1]["created_at"])
            if len(rows) == limit
            else None
        ),
        # Messages sharing the cursor timestamp would be skipped by a
        # timestamp-only cursor, so the id is returned with it.
        "next_before_id": (
            str(rows[-1]["id"])
            if len(rows) == limit
            else None
        ),
    }


# ---------------------------------------------------------------------------
# المهام: مصدر الحقيقة على السيرفر، والديسكتوب عميل على نفس المسارات.
# ---------------------------------------------------------------------------


@router.get("/tasks")
async def list_user_tasks(
    status: str | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """كل مهام المالك، مجمّعة زي ما الشاشة بتقراها."""
    from app import user_tasks

    owner_id = _owner_id(user)
    tasks = await user_tasks.list_tasks(session, owner_id=owner_id, status=status)
    groups = user_tasks.grouped(tasks, now=datetime.now(timezone.utc))
    return {"items": tasks, "groups": groups}


@router.post("/tasks")
async def create_user_task(
    payload: dict | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """إضافة مهمة. جملة عربية بتتحول لمهمة، والوقت الغامض بيرجع سؤال."""
    from app import user_tasks

    owner_id = _owner_id(user)
    body = payload or {}
    title = str(body.get("title") or "").strip()
    due_at = body.get("due_at")
    priority = str(body.get("priority") or "normal")

    if not title:
        raise HTTPException(status_code=400, detail="المهمة محتاجة عنوان")

    # الوقت بيتسجل بس لما ييجي صريح. الجملة العربية فيها «بكرة» بتتحسب على
    # الشاشة؛ هنا مفيش تحويل تقريبي لطابع زمني، عشان مفيش وقت مخترع.

    try:
        task = await user_tasks.add_task(
            session,
            owner_id=owner_id,
            title=title,
            due_at=due_at,
            priority=priority,
            source=str(body.get("source") or "app"),
        )
    except user_tasks.TaskRefused as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    await session.commit()
    return task


# ---------------------------------------------------------------------------
# الأدوات: قراءة بس، وتنفيذ حقيقي (مش mock).
# ---------------------------------------------------------------------------


@router.get("/tools")
async def list_tools(user=Depends(get_current_user)):
    """الأدوات المتاحة. كلها قراءة — مفيش أداة كتابة أو إرسال أو دفع."""
    from app import tool_executor

    return {"tools": tool_executor.catalogue()}


@router.get("/skills")
async def list_skills(user=Depends(get_current_user)):
    """المهارات: الشغالة اللي الوكيل بيشوفها، المخفية ومتطلباتها الناقصة، والمكسورة وسببها.

    الفلترة بتحصل قبل ما الوكيل يشوف حاجة: الـskill اللي متغيّر بيئته أو جسره
    مش موجود مابيدخلش البرومبت أصلاً، والـSKILL.md المكسور بيفضل ظاهر هنا
    بسببه بدل ما يختفي.
    """
    import os

    from app import skills as skills_module

    # الجسور = الأدوات المسجّلة فعلًا؛ مهارة محتاجة أداة مش موجودة بتتشال قبل البرومبت.
    from app import tool_executor

    bridges = sorted(tool_executor.TOOLS)
    return skills_module.catalogue(
        skills_module.default_root(), env=os.environ, bridges=bridges)


@router.post("/tools/{name}")
async def run_tool_endpoint(
    name: str,
    payload: dict | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """تنفيذ أداة قراءة ورد عربي موحّد.

    الفشل بيرجع 200 مع `ok=false` ورسالة عربية، والنص التقني في `technical`
    للسجل بس — عشان الواجهة تعرض جملة مفهومة مش stack trace.
    """
    import time as _time

    from app import tool_log, tool_runner

    started = _time.monotonic()
    result = await tool_runner.run_read_tool(name, payload or {})
    elapsed_ms = int((_time.monotonic() - started) * 1000)
    await tool_log.record(
        session,
        owner_id=_owner_id(user),
        tool=name,
        ok=bool(result.get("ok")),
        duration_ms=elapsed_ms,
        error_kind="" if result.get("ok") else str(result.get("message") or "")[:80],
    )
    return result


async def _attachment_context(session, owner_id, media_ids) -> tuple[str, str]:
    """نص الملفات المرفقة + سطر يقول للمستخدم إيه اللي اتقرا فعلًا.

    الرفع بيحفظ الملف؛ هنا بنقراه ونحوّله لنص قبل الموديل. الصورة اللي مفيش
    فيها نص بتتقال صريح — ممنوع ندّي إحساس إننا قريناها.
    """
    from app import extract as extract_module
    from app.media import MediaError, MediaStore

    store = MediaStore(session, data_dir=settings.data_dir)
    texts: list[str] = []
    notes: list[str] = []
    for raw in list(media_ids)[:5]:
        try:
            media_id = UUID(str(raw))
        except (TypeError, ValueError):
            continue
        try:
            record, data = await store.read(
                owner_id=owner_id, media_id=media_id, expected_sha256=None
            )
        except MediaError:
            continue
        extracted = extract_module.extract(data, record["mime_type"])
        name = record.get("filename") or "ملف"
        if extracted.text.strip():
            texts.append(f"[{name}]\n{extracted.text}")
            notes.append(f"{name}: {extracted.note()}")
        else:
            notes.append(f"{name}: مفيش نص مقروء فيه — مش هبعت للموديل حاجة منه.")
    if not texts and not notes:
        return "", ""
    header = "محتوى الملفات اللي الطالب رفعها (نص مستخرج، مش تخمين):"
    body = header + "\n\n" + "\n\n".join(texts) if texts else ""
    return body, " · ".join(notes)


async def _image_payloads(session, owner_id, media_ids) -> list[tuple[str, bytes]]:
    """الصور المرفقة نفسها (مش نصها) — للرؤية. النوع والحجم بيتفلتروا هنا."""
    from app import vision
    from app.media import MediaError, MediaStore

    store = MediaStore(session, data_dir=settings.data_dir)
    images: list[tuple[str, bytes]] = []
    for raw in list(media_ids or [])[:5]:
        try:
            media_id = UUID(str(raw))
        except (TypeError, ValueError):
            continue
        try:
            record, data = await store.read(
                owner_id=owner_id, media_id=media_id, expected_sha256=None
            )
        except MediaError:
            continue
        images.append((record.get("mime_type") or "", data))
    return vision.usable_images(images)


@router.post("/chat/stream")
async def chat_stream(
    payload: dict | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """رد متدفّق (SSE) — الكلام بيظهر وهو بيتولّد، مش حرف حرف بعد ما يخلص.

    الشكل: `data: {"delta": "..."}` لكل جزء، و`data: [DONE]` في الآخر.
    لو الرسالة طلب أداة، الجواب بيتدفّق من نتيجة الأداة الحقيقية؛ وإلا
    بيتدفّق من الموديل لو فيه مفتاح، وغير كده رسالة عربية واضحة.
    """
    import asyncio
    import json as _json

    from fastapi.responses import StreamingResponse

    from app import tool_intent

    body = payload or {}
    text = str(body.get("message") or "").strip()
    if not text:
        raise HTTPException(status_code=422, detail="مفيش رسالة")

    # كاشف الحلقة: نفس السؤال ٥ مرات ورا بعض = سطر واحد، مش ٥ نداءات للموديل.
    from app.brain import repeat_detector

    if repeat_detector.is_stuck(body.get("history") or [], text):
        def _stuck():
            yield _sse_frame({"delta": repeat_detector.LINE})
            yield _sse_frame({"status": "repeat", "done": True})
            yield "data: [DONE]\n\n"

        return StreamingResponse(_stuck(), media_type="text/event-stream",
                                 headers={"cache-control": "no-cache"})

    # سقف توكنز الدخل لكل طلب: طلب واحد ضخم ماياكلش ميزانية اليوم كله.
    from app import user_budget

    if user_budget.over_input_cap(text):
        def _too_long():
            yield _sse_frame({"delta": (
                "الطلب ده أطول من اللي أقدر أستوعبه في مرة واحدة. "
                "قسّمه على جزئين أو ابعت الملف على حلقات وأنا أكمّل.")})
            yield _sse_frame({"status": "too_long", "done": True})
            yield "data: [DONE]\n\n"

        return StreamingResponse(_too_long(), media_type="text/event-stream",
                                 headers={"cache-control": "no-cache"})

    # سقف يومي لكل مستخدم: حد واضح بدل ما حساب واحد يسحب حصة المزوّدين كلها.
    from app import user_limits

    allowed, used_count = await user_limits.consume(session, _owner_id(user))
    if not allowed:
        # إطارات SSE من المساعد المستقل: مساعد `frame` معرّف جوه `chunks` تحت،
        # فاستخدامه هنا كان بيرمي NameError ويرجّع 500 بدل رسالة السقف.
        def _limited():
            yield _sse_frame({"delta": (
                f"وصلت حدّك اليومي ({used_count} رسالة). جرّب تاني بكرة — "
                "ولو محتاج دلوقتي اكتب /rescue في أول الرسالة.")})
            yield _sse_frame({"status": "limited", "done": True})
            yield "data: [DONE]\n\n"

        return StreamingResponse(_limited(), media_type="text/event-stream",
                                 headers={"cache-control": "no-cache"})
    attachment_text, attachment_note = await _attachment_context(
        session, _owner_id(user), body.get("media_ids") or []
    )
    from app import vision

    images = await _image_payloads(session, _owner_id(user), body.get("media_ids") or [])
    vision_entry = vision.available_entry() if images else None

    from app.brain import source_line

    async def chunks():
        def frame(delta: str | None = None, **fields) -> str:
            payload = dict(fields)
            if delta is not None:
                payload["delta"] = delta
            return "data: " + _json.dumps(payload, ensure_ascii=False) + "\n\n"

        # المستخدم لازم يشوف إيه اللي اتقرا من ملفه قبل أي كلام من الموديل.
        if attachment_note:
            yield frame(attachment_note=attachment_note)

        # سؤال ناقص؟ بنسأل توضيح واحد بدل ما الموديل يخترع تفاصيل — ومش
        # بنستهلك مزوّد بطيء على سؤال ملهوش موضوع أصلًا.
        if not attachment_text and not images:
            from app.question_guard import clarifying_question

            clarify = clarifying_question(text)
            if clarify:
                yield frame(delta=clarify)
                yield frame(status="needs_clarification", done=True)
                yield "data: [DONE]\n\n"
                return
        model_text = text if not attachment_text else (
            attachment_text + "\n\nسؤال الطالب: " + text)

        # صورة مرفقة: بتروح للموديل اللي بيشوف هي نفسها. لو مفيش مزوّد
        # بيشوف متاح، بنقول للمستخدم بصراحة إنها مش هتتبعت — ممنوع إحساس كاذب.
        if images:
            yield frame(attachment_note=vision.note_for(images, vision_entry))
        if images and vision_entry is not None:
            collected_vision = ""
            try:
                vision_client = vision.build_client(vision_entry)
                async for piece in vision_client.stream(
                        vision.messages_for(model_text, images)):
                    collected_vision += piece
                    yield frame(delta=piece)
            except Exception:  # noqa: BLE001 — الرؤية مااتكسرش الشات
                yield frame(delta="مش قادر أوصف الصورة دلوقتي — جرّب تاني بعد شوية.")
                yield frame(status="failed", done=True, vision=True)
                yield "data: [DONE]\n\n"
                return
            correction = _chat_reply_correction(collected_vision, text, attachment_text)
            if correction:
                yield frame(correction=correction)
            yield frame(status="done", done=True, vision=True,
                        source=source_line.payload(source_line.MODEL))
            yield "data: [DONE]\n\n"
            return

        detected = tool_intent.detect(text)
        tool_name = detected[0] if detected else ""
        try:
            answer = await tool_intent.handle(text)
        except Exception:  # noqa: BLE001 — الأداة الواقعة ماتكسرش الستريم
            answer = None
        if answer:
            # التدفّق هنا تقطيع الرد الجاهز: المستخدم بيشوفه وهو بينزل،
            # ومفيش انتظار لحد ما الجواب يخلص.
            # تقطيع بالكلمات مش بالحروف: الحروف العربية بتتقص غلط
            # (وعلامات اتجاه الأرقام بتتكسر لو اتقسمت).
            words = answer.split(" ")
            for index in range(0, len(words), 2):
                piece = " ".join(words[index:index + 2])
                if index:
                    piece = " " + piece
                yield frame(piece)
                await asyncio.sleep(0.03)
            yield frame(source=source_line.payload(source_line.TOOL, tool_name))
            yield "data: [DONE]\n\n"
            return

        # مفيش أداة جاوبت: نجرب مزوّدي الموديل بالترتيب. لو واحد وقع أو خلصت
        # كوتاه، بننتقل للي بعده في نفس الطلب — مش بنوقف ومش بنقول للمستخدم
        # «محتاج مفتاح». الرسالة دي آخر حل بس لما كل المزوّدين يرفضوا.
        from app import model_registry, tiers

        # درجة الطلب: تجاوز اختياري من المستخدم، وإلا العادية.
        tier = tiers.normalise(body.get("tier"))
        # أوامر صريحة: /deep و/rescue — الخانتين الاحتياطيتين بأمر المستخدم بس.
        from app.brain import commands

        command, text_without_command = commands.parse(text)
        if text_without_command:
            # بنشيل الأمر من النص اللي بيروح للموديل، من غير ما نلمس المتغيّر
            # الخارجي (الحراس بيقروا `text` من الإسكوب اللي فوق).
            model_text = text_without_command
        if command == "deep":
            tier = "deep"
        elif command == "rescue":
            tier = "rescue"
        chain = tiers.chain(tier)
        # دفتر الحصص اليومي: أي مزوّد خلص سقفه النهارده بيتشال قبل أي محاولة.
        from app import provider_quota

        degraded = False
        if command == "rescue":
            chain = list(chain)
        else:
            chain = await provider_quota.filter_chain(session, chain)
            if not chain:
                # تدهور لطيف: بدل رسالة خطأ، جرّب أي مزوّد سليم وقول للمستخدم.
                fallback_chain = model_registry.usable()
                if fallback_chain:
                    chain = fallback_chain
                    degraded = True
        if not chain:
            yield frame(delta="مفيش مزوّد موديل متاح دلوقتي — جرّب تاني بعد شوية.")
            yield frame(status="disabled", done=True)
            yield "data: [DONE]\n\n"
            return

        # الستريم شرط: أول توكن بينزل فورًا. الفحص بيشتغل بالتوازي — بنجمع
        # الرد وهو نازل، وبعد ما يخلص بنبعت تصحيح لو فيه رقم من غير مصدر،
        # بدل ما نستنى الرد كله قبل ما المستخدم يشوف حاجة.
        # حارس الحقن: المحتوى الجاي من صفحة/ملف بيانات مش تعليمات. الأوامر
        # المدسوسة بتتشال من النص، وسطر نظام بيوضّح إن اللي فاضل بيانات.
        from app.brain import injection_shield

        model_text, _removed = injection_shield.neutralise(model_text)
        messages = [{"role": "user", "text": model_text}]
        # المهارات الشغالة بس (المتطلبات الناقصة بتتشال قبل كده)، ولو مفيش
        # ولا مهارة شغالة مفيش رسالة system — الرسائل زي ما هي بالحرف.
        from app import skills as skills_module
        from app import tool_executor

        skills_block = skills_module.prompt_block_cached(
            bridges=sorted(tool_executor.TOOLS))
        if skills_block:
            messages.insert(0, {"role": "system", "text": skills_block})
        # «المدرس قال»: اطلب الدليل بدل الجدال — سطر نظام قبل الرد، والستريم زي ما هو.
        from app.brain import authority

        authority_hint = authority.hint_for(text)
        if authority_hint:
            messages.insert(0, {"role": "system", "text": authority_hint})

        # «آخر كلمة»: نفس الكلام بعد الشرح = جملة قصيرة وخطوة، مش شرح جديد.
        from app.brain import repeat_guard

        repeat_hint = repeat_guard.hint_for(text, body.get("history") or [])
        if repeat_hint:
            messages.insert(0, {"role": "system", "text": repeat_hint})

        # «فك الاشتباك»: مثال مضاد واحد ونقطة خلاف واحدة، مش جدال أطول.
        from app.brain import dispute

        dispute_hint = dispute.hint_for(text)
        if dispute_hint:
            messages.insert(0, {"role": "system", "text": dispute_hint})

        # حارس الفتوى: سؤال حكم شرعي = تحويل صريح لدار الإفتاء، مفيش حكم من نفسنا.
        from app.brain import fatwa_guard

        fatwa_hint = fatwa_guard.hint_for(text)
        if fatwa_hint:
            messages.insert(0, {"role": "system", "text": fatwa_hint})

        # حارس السعر: مفيش رقم من غير مصدر موثوق في نفس الطلب.
        from app.brain import price_guard

        price_hint = price_guard.hint_for(text)
        if price_hint:
            messages.insert(0, {"role": "system", "text": price_hint})

        # حارس الأمانة: «متأكد؟» مش سبب لادعاء يقين من غير مصدر.
        from app.brain import certainty_guard

        certainty_hint = certainty_guard.hint_for(text)
        if certainty_hint:
            messages.insert(0, {"role": "system", "text": certainty_hint})

        # حارس الحقن: كشف التعليمات أو أوامر مدسوسة في المحتوى.
        shield_hint = injection_shield.hint_for(text)
        if shield_hint:
            messages.insert(0, {"role": "system", "text": shield_hint})

        # حارس الواجب: هيكل وخطوة أولى، مش نص جاهز يتسلّم (وبيسقّف طول الرد).
        from app.brain import homework_guard

        homework_hint = homework_guard.hint_for(text)
        if homework_hint:
            messages.insert(0, {"role": "system", "text": homework_hint})
        if tier != "deep":
            messages.insert(0, {"role": "system", "text": tiers.ESCALATION_HINT})
        # «ميزانية رموز البرومبت»: التعليمات بتتقص لو عدّت الحد، وسؤال الطالب زي ما هو.
        from app.brain import token_budget

        messages = token_budget.fit(messages)

        delivered = False
        last_error = ""
        collected = ""
        head = ""            # أول جزء محتجز لحد ما نتأكد إنه مش علامة تصعيد
        streaming_head = False
        escalated = False
        from app import rate_governor

        governor = rate_governor.governor()
        for entry in chain:
            if command == "rescue":
                ticket = None
            else:
                ticket = governor.try_acquire(
                    entry.key, getattr(entry, "model", ""),
                    rate_governor.prompt_tokens(messages))
            from app import circuit_breaker

            if circuit_breaker.is_open(entry.key, getattr(entry, "model", "")):
                last_error = "المزوّد مقفول بعد رفضات متكررة"
                continue
            if ticket is not None and not ticket.granted:
                # البكت دقيق ممتلئ: منحرقش الطلب على 429 — بننتقل للي بعده.
                last_error = "المعدّل في الدقيقة ممتلئ"
                continue
            try:
                provider = model_registry.build(entry)
                _cap, _source = provider_quota.cap_for(entry)
                await provider_quota.consume(session, entry.key, _source)
                async for piece in provider.stream(messages):
                    delivered = True
                    collected += piece
                    if streaming_head:
                        yield frame(delta=piece)
                        continue
                    head += piece
                    if head.strip().startswith(tiers.ESCALATION_MARKER[:2]):
                        # ممكن تكون علامة تصعيد: منعرضهاش للمستخدم
                        continue
                    streaming_head = True
                    yield frame(delta=head)
                    head = ""
            except Exception as exc:  # noqa: BLE001 — بننتقل للي بعده
                last_error = str(exc)[:120]
                _status = getattr(exc, "status_code", None)
                model_registry.record(entry.key, False, _status)
                if circuit_breaker.record(entry.key, getattr(entry, "model", ""), _status):
                    # ٣ رفضات متتالية: المزوّد مقفول لباقي اليوم، والسقف بقى `observed`.
                    try:
                        await provider_quota.note_source(session, entry.key, "observed")
                    except Exception:  # noqa: BLE001
                        pass
                if delivered:
                    break      # نزل نص خلاص: مش هنعيده من مزوّد تاني
                continue
            circuit_breaker.record(entry.key, getattr(entry, "model", ""), None)
            from app import why

            why.remember(_owner_id(user), {
                "provider": entry.key,
                "model": getattr(entry, "model", ""),
                "tier": tier,
                "degraded": degraded,
                "command": command,
            })
            model_registry.record(entry.key, True)
            break

        # اللي اتحجز ومطلعش علامة تصعيد: بينزل زي ما هو.
        if head and not collected.strip().startswith(tiers.ESCALATION_MARKER):
            yield frame(delta=head)

        # الموديل طلب درجة أعمق؟ بنعيد السؤال مرة واحدة على deep وننزّل ردها.
        if (delivered and tier != "deep"
                and collected.strip().startswith(tiers.ESCALATION_MARKER)):
            deep_chain = tiers.chain("deep")
            if deep_chain:
                escalated = True
                tier = "deep"
                delivered = False
                collected = ""
                last_error = ""
                for entry in deep_chain:
                    try:
                        provider = model_registry.build(entry)
                        async for piece in provider.stream(
                                [{"role": "user", "text": model_text}]):
                            delivered = True
                            collected += piece
                            if not piece.strip() == tiers.ESCALATION_MARKER:
                                yield frame(delta=piece)
                    except Exception as exc:  # noqa: BLE001 — بننتقل للي بعده
                        last_error = str(exc)[:120]
                        model_registry.record(entry.key, False,
                                              getattr(exc, "status_code", None))
                        if ticket is not None:
                            governor.settle(ticket, 0)
                        status = getattr(exc, "status_code", None)
                        if circuit_breaker.record(entry.key, getattr(entry, "model", ""), status):
                            # القاطع اتقفل: السقف ده بقى `observed` مش `published`.
                            try:
                                await provider_quota.note_source(session, entry.key, "observed")
                            except Exception:  # noqa: BLE001
                                pass
                        if delivered:
                            break
                        continue
                    if ticket is not None:
                        governor.settle(ticket, rate_governor.estimate_tokens(collected))
                    circuit_breaker.record(entry.key, getattr(entry, "model", ""), None)
                    from app import why

                    why.remember(_owner_id(user), {
                        "provider": entry.key,
                        "model": getattr(entry, "model", ""),
                        "tier": tier,
                        "degraded": degraded,
                        "command": command,
                    })
                    model_registry.record(entry.key, True)
                    break

        # تصحيح بعد الستريم: الرقم اللي مالوش مصدر بيتشطب، والرد المصحح هو
        # اللي يفضل. لو الرد كله كان أرقام مخترعة، سطر صريح بدل الأرقام.
        if delivered:
            correction = _chat_reply_correction(collected, text, attachment_text)
            if correction:
                yield frame(correction=correction)

        if delivered and (degraded or command):
            # تاج صغير للتدهور بس — المسار العادي مابيتكلمش عن نفسه.
            note = ("(رد سريع — الخدمة مضغوطة دلوقتي. التفاصيل في /why)"
                    if degraded else commands.hint_for(command))
            if note:
                yield frame(delta="\n" + note)

        if delivered:
            # ميزانية التوكنز: بنسجل بعد ما الرد ينزل، والفشل مش بيكسر الرد.
            try:
                await user_budget.charge(
                    session, _owner_id(user),
                    user_budget.prompt_tokens(text),
                    user_budget.prompt_tokens(collected))
            except Exception:  # noqa: BLE001
                pass

        if not delivered and last_error:
            yield frame(delta="مزوّدين الموديل رفضوا الطلب دلوقتي. آخر سبب: " + last_error)
        yield frame(status="done" if delivered else "failed", done=True,
                    tier=tier, escalated=escalated,
                    source=source_line.payload(source_line.MODEL))
        yield "data: [DONE]\n\n"

    return StreamingResponse(chunks(), media_type="text/event-stream",
                             headers={"cache-control": "no-cache",
                                      "x-accel-buffering": "no"})


_ARABIC_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
_ASCII_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def _figure_forms(figure: str) -> list[str]:
    """الرقم بالصيغتين: ٤٩٩ و 499 — عشان الشطب يلاقي الرقم زي ما الموديل كتبه."""
    forms = [figure]
    latin = figure.translate(_ASCII_DIGITS)
    arabic = figure.translate(_ARABIC_DIGITS)
    for form in (latin, arabic):
        if form and form != figure and form not in forms:
            forms.append(form)
    return forms


def _chat_reply_correction(reply: str, question: str,
                           attachment_text: str = "") -> dict | None:
    """تصحيح للرد بعد ما ينزل: مفيش رقم من غير مصدر في كلام المستخدم نفسه.

    الشاشة مالهاش بحث ورا الرد، فأي رقم مش في سؤاله ولا في الملف اللي رفعه
    بيبقى مخترع. بترجع None لو مفيش حاجة تتصلح، وإلا:
      text    = الرد المصحح (اللي يفضل في التاريخ)
      struck  = الأرقام اللي اتشالت
      note    = سطر التصحيح اللي يظهر للمستخدم
    """
    from app.brain import grounding

    sources = [question, attachment_text]
    cleaned, removed = grounding.strip_unsupported(reply, sources)
    cleaned, removed_words = grounding.strip_unsupported_word_numbers(cleaned, sources)
    struck: list[str] = []
    for item in list(removed or []) + list(removed_words or []):
        for form in _figure_forms(str(item)):
            if form not in struck:
                struck.append(form)
    if not struck:
        # مفيش أرقام مخترعة — بس ممكن يكون فيه نسبة لجهة من غير مصدر.
        from app.brain import hallucination

        attributed = hallucination.attributions(cleaned or reply)
        if attributed:
            return {
                "text": (cleaned or reply).strip(),
                "struck": attributed,
                "note": hallucination.NOTE,
            }
        return None
    corrected = (cleaned or "").strip()
    if not corrected:
        return {
            "text": grounding.HONEST_UNCERTAIN,
            "struck": struck,
            "note": "الرقم ده مش متأكد منه، فمش هقوله.",
        }
    return {
        "text": corrected,
        "struck": struck,
        "note": "الرقم ده مش متأكد منه، فشطبته.",
    }


async def _plain_reply(text: str, *, tier: str = "standard") -> str:
    """رد نصي عادي لسؤال واحد — لمسار المكالمة اللي مش محتاج ستريم."""
    from app import model_registry, tiers, tool_intent

    body = str(text or "").strip()
    if not body:
        return ""
    try:
        answer = await tool_intent.handle(body)
    except Exception:  # noqa: BLE001 — الأداة الواقعة ماتكسرش المكالمة
        answer = None
    if answer:
        return str(answer)

    for entry in tiers.chain(tiers.normalise(tier)):
        try:
            provider = model_registry.build(entry)
            pieces = []
            async for piece in provider.stream([{"role": "user", "text": body}]):
                pieces.append(piece)
            reply = "".join(pieces).strip()
        except Exception:  # noqa: BLE001 — ننتقل للمزوّد اللي بعده
            model_registry.record(entry.key, False)
            continue
        model_registry.record(entry.key, True)
        if reply:
            return reply
    return "مش قادر أرد دلوقتي — جرّب تاني بعد شوية."


@router.get("/why")
async def why_last(user=Depends(get_current_user)):
    """تفاصيل آخر مسار رد: المزوّد والموديل والدرجة وسبب التدهور لو حصل."""
    from app import circuit_breaker, why

    return {
        "last": why.last(_owner_id(user)),
        "open_breakers": {key: value for key, value in circuit_breaker.snapshot().items()
                          if value.get("open")},
    }


@router.get("/usage/today")
async def usage_today(session: AsyncSession = Depends(get_session),
                      user=Depends(get_current_user)):
    """استهلاك النهارده: لكل مزوّد (عدّاد + سقفه + حالته + مصدره) ولكل مستخدم."""
    from app import provider_limits, provider_quota, user_limits

    spent = await provider_quota.usage(session)
    rows = []
    for row in provider_limits.summarise()["rows"]:
        rows.append({
            "provider": row["provider"],
            "model": row["model"],
            "used": spent.get(row["provider"], 0),
            "cap": row["rpd"],
            "state": row["state"],
            "source": row["source"],
        })
    return {
        "day": "today",
        "providers": rows,
        "user": {
            "used": await user_limits.used_today(session, _owner_id(user)),
            "cap": user_limits.cap_from_env(),
        },
    }


@router.get("/claims/repeated")
async def repeated_claims(
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """الادعاءات اللي اتكررت من غير مصدر في آخر ٣٠ يوم."""
    from app.brain import claim_ledger

    found = await claim_ledger.repeated_unsourced(
        session, owner_id=_owner_id(user))
    return {"count": len(found),
            "claims": [{"sentence": item.sentence, "times": item.times,
                        "line": item.line()} for item in found]}


@router.get("/tools/log")
async def tool_log_endpoint(
    limit: int = 50,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """آخر استدعاءات الأدوات لصاحب الحساب."""
    from app import tool_log

    return {"runs": await tool_log.recent(session, owner_id=_owner_id(user), limit=limit)}


# ---------------------------------------------------------------------------
# الشكل: كل الثيمات متاحة، والاختيار بيتحفظ لصاحب الحساب.
# ---------------------------------------------------------------------------


def _settings_store():
    """مخزن إعدادات الشخص. مسار الملف من البيئة، والافتراضي جنب التطبيق."""
    import os

    from kemet_ext import settings as person_settings

    # إعدادات الشخص لازم تعيش جوّه مجلد البيانات: مسار نسبي في جذر الحاوية
    # بيتمسح مع كل deploy، فالاختيارات (الثيم/الأسلوب) بترجع للافتراضي.
    from pathlib import Path

    configured = (os.environ.get("KEMET_SETTINGS_DB") or "").strip()
    if configured:
        path = configured
    else:
        data_dir = Path(str(getattr(settings, "data_dir", "./data") or "./data"))
        data_dir.mkdir(parents=True, exist_ok=True)
        path = str(data_dir / "kemet-settings.sqlite")
    return person_settings.SettingsStore(path)


_STYLE_LABELS = {
    "kemet": "زي ما هو",
    "brief": "أقصر وأسرع",
    "teacher": "معلّم خطوة بخطوة",
}


async def _owner_style(session, owner_id) -> str:
    """أسلوب الرد المحفوظ لصاحب الحساب (من Postgres). أي فشل بيرجّع الافتراضي."""
    from app import person_settings as people
    from kemet_ext import settings as fallback_settings

    try:
        return (await people.load_with_fallback(session, owner_id)).style
    except Exception:  # noqa: BLE001 — الإعداد مالوش حق يوقف الرد
        return fallback_settings.DEFAULT_STYLE


@router.get("/persona")
async def get_persona(
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """أسلوب الرد: اللي متحفظ، والقايمة المتاحة بأسماء عربية."""
    from kemet_ext import settings as person_settings

    from app import person_settings as people

    current = await people.load_with_fallback(session, _owner_id(user))
    return {
        "style": current.style,
        "styles": [
            {"key": key, "label": _STYLE_LABELS.get(key, key)}
            for key in person_settings.STYLES
        ],
    }


@router.post("/persona")
async def set_persona(
    payload: dict | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """تغيير أسلوب الرد. القيمة الغلط بترجع 400 برسالة عربية."""
    from app import person_settings as people
    from kemet_ext.settings import SettingsError

    style = str((payload or {}).get("style") or "").strip().lower()
    try:
        current = await people.set_style(session, _owner_id(user), style)
    except SettingsError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    await session.commit()
    return {"style": current.style}


@router.get("/appearance")
async def get_appearance(
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """الثيمات المتاحة والاختيار الحالي — الافتراضي كليوباترا الملكي."""
    from app import person_settings as people
    from kemet_ext import appearance

    current = await people.load_with_fallback(session, _owner_id(user))
    themes = []
    for palette in appearance.PALETTES.values():
        for mode in appearance.MODES:
            key = appearance.theme_key(palette.key, mode)
            bg, fg, accent, surface = appearance.colors(palette.key, mode)
            themes.append({
                "key": key,
                "palette": palette.key,
                "mode": mode,
                "label": appearance.labels()[key],
                "label_en": f"{palette.label_en} ({mode})",
                "colors": {"bg": bg, "fg": fg, "accent": accent, "surface": surface},
            })
    return {
        "themes": themes,
        "current": {"palette": current.palette, "mode": current.mode},
        "default": {"palette": appearance.DEFAULT_PALETTE,
                    "mode": appearance.DEFAULT_MODE},
    }


@router.post("/appearance")
async def set_appearance(
    payload: dict | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """اختيار ثيم. الباليت والوضع لازم يكونوا معروفين، وإلا رفض واضح."""
    from app import person_settings as people
    from kemet_ext import appearance
    from kemet_ext.settings import SettingsError

    body = payload or {}
    palette = str(body.get("palette") or "").strip()
    mode = str(body.get("mode") or "").strip()
    try:
        appearance.theme_key(palette, mode)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    try:
        current = await people.set_appearance(session, _owner_id(user),
                                              palette=palette, mode=mode)
    except SettingsError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    await session.commit()
    bg, fg, accent, surface = appearance.colors(current.palette, current.mode)
    return {
        "palette": current.palette,
        "mode": current.mode,
        "colors": {"bg": bg, "fg": fg, "accent": accent, "surface": surface},
    }


@router.patch("/tasks/{task_id}")
async def move_user_task(
    task_id: UUID,
    payload: dict | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """تغيير حالة المهمة، بالانتقالات المسموحة بس."""
    from app import user_tasks

    owner_id = _owner_id(user)
    status = str((payload or {}).get("status") or "").strip()
    if status not in ("new", "active", "blocked", "done", "dropped"):
        raise HTTPException(status_code=400, detail="حالة مش معروفة")

    try:
        task = await user_tasks.set_status(
            session, owner_id=owner_id, task_id=task_id, status=status
        )
    except user_tasks.TaskRefused as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    await session.commit()
    return task


@router.get("/tasks/{task_id}/history")
async def read_user_task_history(
    task_id: UUID,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    from app import user_tasks

    owner_id = _owner_id(user)
    return {"items": await user_tasks.history(session, owner_id=owner_id, task_id=task_id)}


@router.post("/app-conversations")
async def create_app_conversation(
    payload: dict | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """Start a conversation inside the app, with no channel behind it."""
    owner_id = _owner_id(user)
    title = str((payload or {}).get("title") or "").strip()[:120]
    row = await session.execute(
        text(
            "INSERT INTO kemet_app_conversations (owner_id, title) "
            "VALUES (:o, :t) RETURNING id, title, created_at"
        ),
        {"o": owner_id, "t": title},
    )
    created = row.mappings().one()
    await session.commit()
    return {
        "id": str(created["id"]),
        "title": created["title"],
        "created_at": created["created_at"].isoformat(),
    }


@router.get("/app-conversations/search")
async def search_app_messages(
    q: str = Query(min_length=1, max_length=200),
    limit: int = Query(default=30, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """بحث في نص الرسائل نفسها (مش في العناوين بس) — مقيّد بصاحب الحساب."""
    owner_id = _owner_id(user)
    rows = await session.execute(
        text(
            "SELECT m.id, m.conversation_id, m.direction, m.body, m.created_at, c.title "
            "FROM kemet_app_messages AS m "
            "JOIN kemet_app_conversations AS c ON c.id = m.conversation_id "
            "WHERE c.owner_id = :o AND m.body ILIKE :like "
            "ORDER BY m.created_at DESC LIMIT :limit"
        ),
        {"o": owner_id, "like": f"%{q}%", "limit": limit},
    )
    items = [
        {
            "id": str(row["id"]),
            "conversation_id": str(row["conversation_id"]),
            "conversation_title": row["title"] or "",
            "direction": row["direction"],
            "body": row["body"],
            "created_at": row["created_at"].isoformat(),
        }
        for row in rows.mappings().all()
    ]
    return {"query": q, "count": len(items), "items": items}


@router.get("/app-conversations")
async def list_app_conversations(
    limit: int = Query(default=50, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)
    rows = await session.execute(
        text(
            """
            SELECT c.id, c.title, c.created_at, c.updated_at,
                   count(m.id) AS message_count
            FROM kemet_app_conversations AS c
            LEFT JOIN kemet_app_messages AS m ON m.conversation_id = c.id
            WHERE c.owner_id = :o
            GROUP BY c.id
            ORDER BY c.updated_at DESC
            LIMIT :limit
            """
        ),
        {"o": owner_id, "limit": limit},
    )
    return {
        "items": [
            {
                "id": str(row["id"]),
                "title": row["title"],
                "created_at": row["created_at"].isoformat(),
                "updated_at": row["updated_at"].isoformat(),
                "message_count": int(row["message_count"] or 0),
            }
            for row in rows.mappings().all()
        ]
    }


@router.post("/app-conversations/{conversation_id}/ask")
async def ask_in_app_conversation(
    conversation_id: UUID,
    payload: dict | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """Write a reply inside an app conversation. It lands as a draft.

    The app conversation is not a side door around the approval rule: the
    reply is stored with status 'draft' and the owner approves it in the app
    before it counts as an answer.
    """
    owner_id = _owner_id(user)
    question = str((payload or {}).get("text") or "").strip()
    if not question:
        raise HTTPException(status_code=400, detail="Empty message")

    owns = await session.execute(
        text("SELECT 1 FROM kemet_app_conversations WHERE id = :c AND owner_id = :o"),
        {"c": conversation_id, "o": owner_id},
    )
    if owns.first() is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    from app.brain.drafting import BrainService

    brain = BrainService(session, settings=settings)
    result = await brain.answer_in_app(
        owner_id=owner_id,
        conversation_id=conversation_id,
        inbound_text=question,
    )
    return result


@router.post("/app-conversations/{conversation_id}/ask/stream")
async def ask_in_app_conversation_stream(
    conversation_id: UUID,
    payload: dict | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """نفس `/ask` بس متدفّق: الرد بينزل وهو بيتكتب بدل ما يستنى كله.

    الشكل زي `/api/chat/stream`: `data: {"delta": "..."}` لكل جزء، وإطار
    أخير `{"done": true, "status": ..., "message_id": ...}`، وبعده
    `data: [DONE]`. المسار القديم `/ask` فاضل زي ما هو (fallback).
    """
    import asyncio
    import json as _json

    from fastapi.responses import StreamingResponse

    owner_id = _owner_id(user)
    question = str((payload or {}).get("text") or "").strip()
    if not question:
        raise HTTPException(status_code=400, detail="Empty message")

    owns = await session.execute(
        text("SELECT 1 FROM kemet_app_conversations WHERE id = :c AND owner_id = :o"),
        {"c": conversation_id, "o": owner_id},
    )
    if owns.first() is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    return StreamingResponse(
        _stream_app_answer(session, owner_id, conversation_id, question),
        media_type="text/event-stream",
        headers={"cache-control": "no-cache", "x-accel-buffering": "no"},
    )


async def _stream_app_answer(session, owner_id, conversation_id, question,
                             supersede: bool = False):
    """الرد المتدفّق على سؤال في محادثة التطبيق — مسار واحد للسؤال والإعادة."""
    import asyncio
    import json as _json

    if True:
        def frame(**fields) -> str:
            return "data: " + _json.dumps(fields, ensure_ascii=False) + "\n\n"

        # إطار أول: الواجهة تعرف إن الشغل بدأ قبل ما أول كلمة تنزل.
        yield frame(status="drafting")
        if supersede:
            # الرد القديم بيتعلّم "superseded" — التاريخ بيفضل كامل.
            await session.execute(
                text(
                    "UPDATE kemet_app_messages SET status = 'superseded' "
                    "WHERE id = (SELECT id FROM kemet_app_messages "
                    "  WHERE conversation_id = :c AND direction = 'outbound' "
                    "  ORDER BY created_at DESC LIMIT 1)"
                ),
                {"c": conversation_id},
            )
            await session.commit()
        try:
            from app.brain.drafting import BrainService

            brain = BrainService(session, settings=settings)
            result = await brain.answer_in_app(
                owner_id=owner_id,
                conversation_id=conversation_id,
                inbound_text=question,
                style=await _owner_style(session, owner_id),
            )
        except Exception as exc:  # noqa: BLE001 — الواجهة لازم تقفل بنظافة
            yield frame(status="failed", detail=type(exc).__name__)
            yield "data: [DONE]\n\n"
            return

        status = str(result.get("status") or "")
        reply = str(result.get("reply") or "")
        if not reply:
            message = ("الرد الآلي مش مضبوط: محتاج مفتاح الموديل من الإعدادات."
                       if status == "disabled" else "مش قادر أجهّز رد دلوقتي.")
            yield frame(delta=message)
            yield frame(status=status or "failed", done=True)
            yield "data: [DONE]\n\n"
            return

        # تقطيع بالكلمات مش بالحروف: الحروف العربية بتتقص غلط، وعلامات
        # اتجاه الأرقام بتتكسر لو اتقسمت في نصها.
        words = reply.split(" ")
        for index in range(0, len(words), 2):
            piece = " ".join(words[index:index + 2])
            if index:
                piece = " " + piece
            yield frame(delta=piece)
            await asyncio.sleep(0.03)
        yield frame(status=status or "drafted", done=True,
                    message_id=str(result.get("message_id") or ""))
        yield "data: [DONE]\n\n"


@router.post("/app-conversations/{conversation_id}/regenerate/stream")
async def regenerate_app_answer_stream(
    conversation_id: UUID,
    payload: dict | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """إعادة توليد آخر رد: بيسأل آخر سؤال تاني ويرجّع رد جديد متدفّق.

    `payload.supersede` (افتراضي true) بيعلّم الرد السابق إنه اتستبدل بدل ما
    يتشال — فالتاريخ بيفضل كامل.
    """
    owner_id = _owner_id(user)
    owns = await session.execute(
        text("SELECT 1 FROM kemet_app_conversations WHERE id = :c AND owner_id = :o"),
        {"c": conversation_id, "o": owner_id},
    )
    if owns.first() is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    last = await session.execute(
        text(
            "SELECT body FROM kemet_app_messages "
            "WHERE conversation_id = :c AND direction = 'inbound' "
            "ORDER BY created_at DESC LIMIT 1"
        ),
        {"c": conversation_id},
    )
    row = last.first()
    if row is None:
        raise HTTPException(status_code=400, detail="مفيش سؤال تعيد عليه")
    question = str(row[0])

    supersede = bool((payload or {}).get("supersede", True))

    from fastapi.responses import StreamingResponse

    return StreamingResponse(
        _stream_app_answer(session, owner_id, conversation_id, question,
                           supersede=supersede),
        media_type="text/event-stream",
        headers={"cache-control": "no-cache", "x-accel-buffering": "no"},
    )


@router.post("/app-messages/{message_id}/approve")
async def approve_app_message(
    message_id: UUID,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)
    row = await session.execute(
        text(
            "UPDATE kemet_app_messages SET status = 'approved' "
            "WHERE id = :m AND owner_id = :o AND status = 'draft' "
            "RETURNING id, turn_id"
        ),
        {"m": message_id, "o": owner_id},
    )
    approved = row.mappings().first()
    if approved is None:
        raise HTTPException(status_code=404, detail="Draft not found")

    # One yes for the whole turn: the app message is approved above, and the
    # channel drafts of the same turn come back with their digests so the app
    # can approve them in the same decision. The digest gate stays.
    pending_channels: list[dict] = []
    if unified.enabled(settings) and approved["turn_id"]:
        result = await unified.approve_turn(
            session, owner_id=owner_id, turn_id=approved["turn_id"]
        )
        pending_channels = result.get("pending_channels", [])

    await session.commit()
    return {"approved": True, "pending_channels": pending_channels}


@router.get("/app-conversations/{conversation_id}/messages")
async def read_app_conversation(
    conversation_id: UUID,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)
    owns = await session.execute(
        text(
            "SELECT 1 FROM kemet_app_conversations WHERE id = :c AND owner_id = :o"
        ),
        {"c": conversation_id, "o": owner_id},
    )
    if owns.first() is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    rows = await session.execute(
        text(
            "SELECT id, direction, body, status, created_at, delivery_note "
            "FROM kemet_app_messages "
            "WHERE conversation_id = :c ORDER BY created_at"
        ),
        {"c": conversation_id},
    )
    return {
        "items": [
            {
                "id": str(row["id"]),
                "direction": row["direction"],
                "body": row["body"],
                "status": row["status"],
                "created_at": row["created_at"].isoformat(),
                "delivery_note": row["delivery_note"],
            }
            for row in rows.mappings().all()
        ]
    }


@router.get("/app-conversations/{conversation_id}/export.md")
async def export_app_conversation_markdown(
    conversation_id: UUID,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """تصدير المحادثة Markdown من السيرفر — ملف ينزل زي ما هو، مش JSON من المتصفح."""
    from fastapi.responses import Response

    owner_id = _owner_id(user)
    owned = (
        await session.execute(
            text(
                "SELECT title, created_at FROM kemet_app_conversations"
                " WHERE id = :c AND owner_id = :o"
            ),
            {"c": conversation_id, "o": owner_id},
        )
    ).mappings().first()
    if owned is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    rows = (
        await session.execute(
            text(
                "SELECT direction, body, status, created_at"
                " FROM kemet_app_messages WHERE conversation_id = :c"
                " ORDER BY created_at"
            ),
            {"c": conversation_id},
        )
    ).mappings().all()

    title = (owned["title"] or "").strip() or "محادثة كيميت"
    lines = ["# " + title, ""]
    if owned["created_at"]:
        lines.append("_اتفتحت: " + owned["created_at"].strftime("%Y-%m-%d %H:%M") + "_")
        lines.append("")
    for row in rows:
        who = "كيميت" if row["direction"] == "outbound" else "أنت"
        stamp = row["created_at"].strftime("%Y-%m-%d %H:%M") if row["created_at"] else ""
        marker = " (مسودة)" if row["status"] == "draft" else ""
        lines.append(f"**{who}**{marker} · {stamp}")
        lines.append("")
        lines.append(str(row["body"] or "").strip())
        lines.append("")
    if not rows:
        lines.append("_مفيش رسايل في المحادثة دي._")
        lines.append("")

    filename = "kemet-" + str(conversation_id)[:8] + ".md"
    return Response(
        content="\n".join(lines),
        media_type="text/markdown; charset=utf-8",
        headers={"content-disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/conversations/{conversation_id}/regenerate")
async def regenerate_reply(
    conversation_id: UUID,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """Write a new preview for the newest inbound message, and supersede the old one.

    The old preview is not deleted: it is cancelled, so the conversation
    keeps a record of what was written and that it was never sent. Nothing
    leaves the app until the owner approves the new preview.
    """
    owner_id = _owner_id(user)
    recipient = (
        await session.execute(
            text(
                "SELECT id, connector_account_id, provider "
                "FROM kemet_trusted_recipients "
                "WHERE id = :id AND owner_id = :owner AND revoked_at IS NULL"
            ),
            {"id": conversation_id, "owner": owner_id},
        )
    ).mappings().first()
    if recipient is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    cancelled = await OutboxRepository(session).cancel_pending_for_recipient(
        owner_id=owner_id, recipient_id=recipient["id"]
    )

    from app.brain.drafting import BrainService

    brain = BrainService(session, settings=settings)
    result = await brain.draft_for_conversation(
        owner_id=owner_id,
        connector_account_id=recipient["connector_account_id"],
        recipient_id=recipient["id"],
        provider=recipient["provider"],
    )
    await session.commit()
    return {"cancelled": cancelled, "result": result}


@router.get("/messages/{message_id}/delivery")
async def read_delivery_state(
    message_id: UUID,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)

    row = await _get_owner_message(
        session,
        owner_id=owner_id,
        message_id=message_id,
    )
    if row is None:
        raise _error(
            "message_not_found",
            "Message was not found.",
            404,
        )

    repository = OutboxRepository(session)
    events = await repository.list_delivery_events(message_id)

    return {
        "id": str(message_id),
        "status": row["status"],
        "delivery_outcome": row["delivery_outcome"],
        "provider_message_id": row["provider_message_id"],
        "events": [
            {
                "event_type": _field(event, "event_type"),
                "provider_message_id": _field(
                    event,
                    "provider_message_id",
                ),
                "occurred_at": _iso(
                    _field(event, "occurred_at")
                    or _field(event, "created_at")
                ),
            }
            for event in events
        ],
    }


# ---------------------------------------------------------------------
# Brain: drafting, memory, and whether the brain is on
# ---------------------------------------------------------------------


def _public_base_url(value: str) -> str | None:
    """
    The provider host only.

    The key never leaves the server, and the full base URL can carry a
    project path that is nobody else's business.
    """
    value = (value or "").strip()
    if not value:
        return None
    parts = urlsplit(value)
    if parts.netloc:
        return f"{parts.scheme}://{parts.netloc}"
    return None


@router.get("/brain/status")
async def read_brain_status(
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """
    Whether KEMET can draft a reply right now, and with which model.

    The app shows this as a chip so a missing key is visible instead of
    looking like a broken inbox. A key saved on the settings screen wins
    over the environment.
    """
    from app.settings_repository import SettingsRepository

    view = await SettingsRepository(
        session, app_settings=settings
    ).public_view(_owner_id(user))

    if view["key_source"] == "app":
        enabled = bool(view["base_url"] and view["model"])
        model = view["model"]
        base_url = view["base_url"]
    else:
        enabled = settings.brain_enabled
        model = settings.llm_model or None
        base_url = settings.llm_base_url

    return {
        "enabled": enabled,
        "model": model or None,
        "base_url": _public_base_url(base_url),
        "key_source": view["key_source"],
        "memory_extraction": settings.llm_extract_memory,
        "history_turns": settings.brain_history_turns,
        "memory_items": settings.brain_memory_items,
        "note": (
            "المسودات شغالة: أي رسالة جاية هيتعمل لها رد جاهز للموافقة."
            if enabled
            else (
                "المسودات مقفولة: افتح الإعدادات واكتب المفتاح المجاني."
            )
        ),
    }


def _memory_item(item: dict) -> dict:
    meta = item.get("metadata") or {}
    return {
        "id": str(item["id"]),
        "memory_type": item["memory_type"],
        "content": item["content"],
        "source": meta.get("source") or "",
        # إمتى اتقالت الحقيقة (من الرسالة نفسها)، مش وقت ما اتخزنت.
        "said_at": meta.get("said_at") or _iso(item["created_at"]),
        "source_message_id": meta.get("source_message_id") or "",
        "created_at": _iso(item["created_at"]),
        "updated_at": _iso(item["updated_at"]),
    }


@router.get("/memory")
async def read_memory(
    q: str = Query(default="", max_length=500),
    limit: int = Query(default=20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """Search what KEMET remembers, owner-scoped, newest first when empty."""
    owner_id = _owner_id(user)

    items = await MemoryRepository(session).search(
        owner_id=owner_id,
        query=q,
        limit=limit,
    )

    return {
        "query": q,
        "count": len(items),
        "items": [_memory_item(item) for item in items],
    }


class MemoryCreateRequest(BaseModel):
    memory_type: str = Field(min_length=1, max_length=40)
    content: str = Field(min_length=2, max_length=1000)
    source: str | None = Field(default=None, max_length=120)


class MemoryUpdateRequest(BaseModel):
    content: str = Field(min_length=2, max_length=1000)


@router.post("/memory", status_code=201)
async def add_memory_item(
    body: MemoryCreateRequest,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """إضافة بند للذاكرة — مكرر؟ بيترجّع الموجود بدل ما يتكرر."""
    from app.memory_repository import MemoryRepositoryError

    try:
        item = await MemoryRepository(session).create(
            owner_id=_owner_id(user),
            memory_type=body.memory_type,
            content=body.content,
            metadata={"source": (body.source or "user"),
                      "said_at": datetime.now(timezone.utc).isoformat()},
        )
    except MemoryRepositoryError as exc:
        raise _error("memory_refused", str(exc), 422)
    return {"item": {**_memory_item(item)}, "deduped": bool(item.get("deduped"))}


@router.patch("/memory/{memory_id}")
async def edit_memory_item(
    memory_id: UUID,
    body: MemoryUpdateRequest,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """تعديل بند — المستخدم بيصحّح المعلومة مش بيمسحها بس."""
    from app.memory_repository import MemoryRepositoryError

    try:
        item = await MemoryRepository(session).update(
            owner_id=_owner_id(user), memory_id=memory_id, content=body.content
        )
    except MemoryRepositoryError as exc:
        raise _error("memory_refused", str(exc), 422)
    if item is None:
        raise _error("memory_not_found", "البند ده مش موجود.", 404)
    return {"item": _memory_item(item)}


@router.delete("/memory/{memory_id}")
async def forget_memory_item(
    memory_id: UUID,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """المستخدم بيمسح بند من اللي كيميت فاكره — مسح ناعم، مش محو من السجل."""
    deleted = await MemoryRepository(session).delete(
        owner_id=_owner_id(user), memory_id=memory_id
    )
    if not deleted:
        raise _error("memory_not_found", "البند ده مش موجود.", 404)
    return {"deleted": True, "id": str(memory_id)}


@router.post(
    "/conversations/{conversation_id}/draft",
    status_code=status.HTTP_201_CREATED,
)
async def draft_conversation_reply(
    conversation_id: UUID,
    body: DraftReplyRequest | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """
    Draft a reply to the newest inbound message in a conversation.

    Same path as an inbound draft: it lands in the outbox as a draft and
    waits for approval. This is also how a Telegram conversation gets a
    draft, since Telegram inbound is recorded but not shown as a thread.
    """
    owner_id = _owner_id(user)

    recipient = await _get_owner_recipient(
        session,
        owner_id=owner_id,
        recipient_id=conversation_id,
    )
    if recipient is None:
        raise _error(
            "conversation_not_found",
            "Conversation was not found.",
            404,
        )

    result = await BrainService(
        session,
        settings=settings,
    ).draft_for_conversation(
        owner_id=owner_id,
        connector_account_id=UUID(str(recipient["connector_account_id"])),
        recipient_id=conversation_id,
        provider=str(recipient["provider"]),
        instruction=body.instruction if body else None,
    )

    if result["status"] == "disabled":
        raise _error(
            "brain_disabled",
            "Drafting is off: add the model key in Settings (or set "
            "KEMET_LLM_API_KEY).",
            503,
        )

    if result["status"] == "failed":
        raise _error(
            "brain_failed",
            str(result.get("error") or "The model did not answer."),
            502,
        )

    if result["status"] == "skipped":
        return {
            "status": "skipped",
            "reason": result.get("reason"),
        }

    return {
        "status": "drafted",
        "id": result.get("outbox_id"),
        "text": result.get("reply"),
        "payload_digest": result.get("payload_digest"),
    }


class AskRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4096)


@router.post(
    "/conversations/{conversation_id}/ask",
    status_code=status.HTTP_202_ACCEPTED,
)
async def ask_in_conversation(
    conversation_id: UUID,
    body: AskRequest,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """
    A message he types in the app, taken as his turn in the conversation.

    With one-conversation mode on it is answered once and the answer is
    drafted for every channel he can be reached on, so the app, WhatsApp and
    Telegram carry the same exchange.
    """
    owner_id = _owner_id(user)

    if not unified.enabled(settings):
        raise _error(
            "unified_disabled",
            "One conversation across channels is switched off.",
            409,
        )

    text_body = body.text.strip()

    if not text_body:
        raise _error("invalid_text", "Message text cannot be empty.", 400)

    channels = await unified.channels_for_person(
        session,
        owner_id=owner_id,
        person_id=conversation_id,
    )
    if not channels:
        raise _error(
            "conversation_not_found",
            "Conversation was not found.",
            404,
        )

    primary = channels[0]
    provider_message_id = f"app:{uuid4().hex}"

    # His side of the thread. The provider column records where it was typed;
    # the answer still leaves on the person's own channels.
    await session.execute(
        text(
            """
            INSERT INTO public.kemet_inbound_messages (
                owner_id,
                connector_account_id,
                recipient_id,
                provider,
                provider_message_id,
                message_kind,
                body,
                provider_event_at,
                created_at
            )
            VALUES (
                :owner_id,
                :account_id,
                :recipient_id,
                'app',
                :provider_message_id,
                'text',
                :body,
                now(),
                now()
            )
            """
        ),
        {
            "owner_id": owner_id,
            "account_id": primary["connector_account_id"],
            "recipient_id": primary["id"],
            "provider_message_id": provider_message_id,
            "body": text_body[:4096],
        },
    )
    await session.commit()

    result = await BrainService(
        session,
        settings=settings,
    ).draft_for_inbound(
        account={
            "id": str(primary["connector_account_id"]),
            "owner_id": str(owner_id),
        },
        recipient_id=primary["id"],
        inbound_text=text_body,
        provider_message_id=provider_message_id,
        provider=str(primary["provider"]),
    )

    if result.get("status") == "disabled":
        raise _error(
            "brain_disabled",
            "Drafting is off: add the model key in Settings (or set "
            "KEMET_LLM_API_KEY).",
            503,
        )

    return {
        "status": result.get("status"),
        "reason": result.get("reason"),
        "turn_id": result.get("turn_id"),
        "reply": result.get("reply"),
        "drafts": result.get("drafts", []),
        "skipped": result.get("skipped", []),
    }

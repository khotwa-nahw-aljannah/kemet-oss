"""Rings: say something out loud, repeat it until the person answers.

Starting a ring is the owner's one approval for the whole ring. Each
repeat is an ordinary outbox draft created and then approved under that
one decision, using the same OutboxRepository.create_draft and .approve
the app uses for any other message. The outbox, approval and delivery
state machine is not modified here.

How a repeat goes out:
  1. The text is spoken (app/tts.py) the first time and the audio is saved
     as a voice file; later repeats reuse it.
  2. A draft is created carrying that voice file, and approved.
  3. The worker delivers it exactly like any other approved message.

If speech is unavailable the repeat goes out as text instead, so the
alert still arrives.

The ring stops when:
  * the person replies (an inbound message after the ring started),
  * it reaches its repeat cap (hard maximum MAX_REPEATS),
  * the owner cancels it,
  * or the provider refuses (for example the WhatsApp 24-hour window has
    closed and no template can carry a voice note).
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app import tts
from app.media import MediaError, MediaStore, media_payload
from app.outbox_repository import OutboxRepository

logger = logging.getLogger(__name__)

MIN_INTERVAL_MINUTES = 2
MAX_INTERVAL_MINUTES = 60
MAX_REPEATS = 10
MAX_MESSAGE = 500

STATUS_ACTIVE = "active"
STATUS_ANSWERED = "answered"
STATUS_EXHAUSTED = "exhausted"
STATUS_CANCELLED = "cancelled"
STATUS_FAILED = "failed"


class RingError(ValueError):
    """The ring as asked for cannot be started."""


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def validate(
    *, message: str, interval_minutes: int, max_repeats: int
) -> tuple[str, int, int]:
    message = (message or "").strip()
    if not message:
        raise RingError("There is nothing to say.")
    if len(message) > MAX_MESSAGE:
        raise RingError(f"The message is longer than {MAX_MESSAGE} characters.")
    if not MIN_INTERVAL_MINUTES <= interval_minutes <= MAX_INTERVAL_MINUTES:
        raise RingError(
            f"The interval must be {MIN_INTERVAL_MINUTES} to "
            f"{MAX_INTERVAL_MINUTES} minutes."
        )
    if not 1 <= max_repeats <= MAX_REPEATS:
        raise RingError(f"Repeats must be 1 to {MAX_REPEATS}.")
    return message, interval_minutes, max_repeats


class RingRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def start(
        self,
        *,
        owner_id: UUID,
        recipient_id: UUID,
        message: str,
        interval_minutes: int,
        max_repeats: int,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        message, interval_minutes, max_repeats = validate(
            message=message,
            interval_minutes=interval_minutes,
            max_repeats=max_repeats,
        )
        now = _aware(now or datetime.now(timezone.utc))

        recipient = (
            await self.session.execute(
                text(
                    """
                    SELECT *
                    FROM public.kemet_trusted_recipients
                    WHERE id = :id
                      AND owner_id = :owner_id
                      AND revoked_at IS NULL
                    """
                ),
                {"id": recipient_id, "owner_id": owner_id},
            )
        ).mappings().first()

        if recipient is None:
            raise RingError("Conversation was not found.")
        if recipient["verified_at"] is None:
            raise RingError(
                "This address is not verified yet, so nothing can be sent."
            )

        if recipient["provider"] == "whatsapp":
            window = recipient["service_window_expires_at"]
            if window is None or _aware(window) <= now:
                raise RingError(
                    "WhatsApp only allows a free-form voice note within 24 "
                    "hours of his last message. Ask him to send anything "
                    "first, or use Telegram."
                )
            if recipient["whatsapp_opt_in_at"] is None:
                raise RingError("There is no recorded WhatsApp opt-in.")

        existing = (
            await self.session.execute(
                text(
                    "SELECT id FROM public.kemet_rings "
                    "WHERE recipient_id = :id AND status = 'active'"
                ),
                {"id": recipient_id},
            )
        ).first()
        if existing is not None:
            raise RingError("There is already a ring running for this person.")

        row = (
            await self.session.execute(
                text(
                    """
                    INSERT INTO public.kemet_rings
                        (owner_id, recipient_id, connector_account_id,
                         provider, message, interval_minutes, max_repeats,
                         started_at, next_at)
                    VALUES
                        (:owner_id, :recipient_id, :account_id, :provider,
                         :message, :interval, :max_repeats, :now, :now)
                    RETURNING *
                    """
                ),
                {
                    "owner_id": owner_id,
                    "recipient_id": recipient_id,
                    "account_id": recipient["connector_account_id"],
                    "provider": recipient["provider"],
                    "message": message,
                    "interval": interval_minutes,
                    "max_repeats": max_repeats,
                    "now": now,
                },
            )
        ).mappings().one()
        return dict(row)

    async def get(self, *, owner_id: UUID, ring_id: UUID) -> dict[str, Any] | None:
        row = (
            await self.session.execute(
                text(
                    "SELECT * FROM public.kemet_rings "
                    "WHERE id = :id AND owner_id = :owner_id"
                ),
                {"id": ring_id, "owner_id": owner_id},
            )
        ).mappings().first()
        return dict(row) if row else None

    async def active(self, *, owner_id: UUID) -> list[dict[str, Any]]:
        rows = (
            await self.session.execute(
                text(
                    "SELECT * FROM public.kemet_rings "
                    "WHERE owner_id = :owner_id AND status = 'active' "
                    "ORDER BY created_at DESC"
                ),
                {"owner_id": owner_id},
            )
        ).mappings().all()
        return [dict(row) for row in rows]

    async def cancel(self, *, owner_id: UUID, ring_id: UUID) -> dict[str, Any] | None:
        row = (
            await self.session.execute(
                text(
                    """
                    UPDATE public.kemet_rings
                    SET status = 'cancelled', ended_at = now()
                    WHERE id = :id AND owner_id = :owner_id
                      AND status = 'active'
                    RETURNING *
                    """
                ),
                {"id": ring_id, "owner_id": owner_id},
            )
        ).mappings().first()
        return dict(row) if row else None


async def answered_since(
    session: AsyncSession,
    *,
    ring: dict[str, Any],
    now: datetime | None = None,
) -> bool:
    """Did the person send anything after the ring started?"""
    since = _aware(ring["started_at"])

    if ring["provider"] == "whatsapp":
        found = (
            await session.execute(
                text(
                    """
                    SELECT 1
                    FROM public.kemet_inbound_messages
                    WHERE owner_id = :owner_id
                      AND recipient_id = :recipient_id
                      AND provider = 'whatsapp'
                      AND created_at > :since
                    LIMIT 1
                    """
                ),
                {
                    "owner_id": ring["owner_id"],
                    "recipient_id": ring["recipient_id"],
                    "since": since,
                },
            )
        ).first()
        return found is not None

    # Telegram inbound lives in the delivery event ledger, keyed by chat id.
    found = (
        await session.execute(
            text(
                """
                SELECT 1
                FROM public.kemet_delivery_events e
                JOIN public.kemet_trusted_recipients r
                  ON r.connector_account_id = e.connector_account_id
                 AND r.owner_id = e.owner_id
                WHERE e.owner_id = :owner_id
                  AND e.provider = 'telegram'
                  AND e.event_type = 'inbound_message'
                  AND e.occurred_at > :since
                  AND r.id = :recipient_id
                  AND e.payload -> 'message' ->> 'chat_id'
                      = r.provider_recipient_id
                LIMIT 1
                """
            ),
            {
                "owner_id": ring["owner_id"],
                "recipient_id": ring["recipient_id"],
                "since": since,
            },
        )
    ).first()
    return found is not None


async def _voice_media(
    session: AsyncSession,
    *,
    ring: dict[str, Any],
    data_dir: str,
    voice: str,
    language: str,
) -> dict[str, Any] | None:
    """Spoken audio for the ring text, saved once and reused."""
    if ring["media_id"]:
        record = await MediaStore(session, data_dir=data_dir).get(
            owner_id=ring["owner_id"], media_id=ring["media_id"]
        )
        if record is not None:
            return record

    try:
        audio, mime_type = await tts.synthesize(
            ring["message"], voice=voice, language=language
        )
    except tts.TTSUnavailable as exc:
        logger.info("ring %s falls back to text: %s", ring["id"], exc)
        return None

    kind = "voice" if mime_type == "audio/ogg" else "audio"
    extension = ".ogg" if kind == "voice" else ".mp3"
    try:
        record = await MediaStore(session, data_dir=data_dir).save(
            owner_id=ring["owner_id"],
            kind=kind,
            filename=f"ring{extension}",
            mime_type=mime_type,
            data=audio,
            source="tts",
        )
    except MediaError as exc:
        logger.info("ring %s speech not usable: %s", ring["id"], exc)
        return None

    await session.execute(
        text("UPDATE public.kemet_rings SET media_id = :m WHERE id = :id"),
        {"m": record["id"], "id": ring["id"]},
    )
    return record


async def fire_due_rings(
    session_factory: async_sessionmaker,
    *,
    now: datetime | None = None,
    data_dir: str = "./data",
    voice: str = tts.DEFAULT_VOICE,
    language: str = tts.DEFAULT_LANGUAGE,
    batch_size: int = 10,
) -> dict[str, int]:
    """
    One repeat for every ring that is due. Called from the worker loop.

    Each repeat creates and approves its own draft. Idempotency keys are
    derived from the ring and the repeat number, so two workers or a
    restart cannot double-send a repeat.
    """
    now = _aware(now or datetime.now(timezone.utc))
    counts = {
        "repeated": 0,
        "answered": 0,
        "exhausted": 0,
        "failed": 0,
        "skipped": 0,
    }

    async with session_factory() as session:
        rows = (
            await session.execute(
                text(
                    """
                    SELECT *
                    FROM public.kemet_rings
                    WHERE status = 'active'
                      AND next_at <= :now
                    ORDER BY next_at
                    LIMIT :limit
                    FOR UPDATE SKIP LOCKED
                    """
                ),
                {"now": now, "limit": batch_size},
            )
        ).mappings().all()
        due = [dict(row) for row in rows]

        for ring in due:
            if await answered_since(session, ring=ring, now=now):
                await _end(session, ring, STATUS_ANSWERED, now)
                counts["answered"] += 1
                continue

            if ring["sent_count"] >= ring["max_repeats"]:
                await _end(session, ring, STATUS_EXHAUSTED, now)
                counts["exhausted"] += 1
                continue

            error: str | None = None
            record = None
            try:
                async with session.begin_nested():
                    record = await _voice_media(
                        session,
                        ring=ring,
                        data_dir=data_dir,
                        voice=voice,
                        language=language,
                    )
                    if record is None:
                        message_kind = "text"
                        payload = {"text": ring["message"]}
                    else:
                        message_kind = record["kind"]
                        payload = media_payload(record, None)

                    repository = OutboxRepository(session)
                    draft = await repository.create_draft(
                        owner_id=ring["owner_id"],
                        connector_account_id=ring["connector_account_id"],
                        recipient_id=ring["recipient_id"],
                        provider=ring["provider"],
                        message_kind=message_kind,
                        payload=payload,
                        idempotency_key=(
                            f"ring:{ring['id']}:{ring['sent_count']}"
                        ),
                    )
                    # The single ring approval covers this repeat.
                    await repository.approve(
                        owner_id=ring["owner_id"],
                        outbox_id=draft["id"],
                        expected_payload_digest=draft["payload_digest"],
                    )
            except Exception as exc:  # recorded, never raised into the loop
                error = f"{type(exc).__name__}: {exc}"[:500]
                logger.warning("ring %s repeat failed: %s", ring["id"], error)

            if error:
                # A refusal that will not improve on its own ends the ring:
                # retrying every interval would just fail again.
                await _end(session, ring, STATUS_FAILED, now, error=error)
                counts["failed"] += 1
                continue

            sent = ring["sent_count"] + 1
            finished = sent >= ring["max_repeats"]
            await session.execute(
                text(
                    """
                    UPDATE public.kemet_rings
                    SET sent_count = :sent,
                        next_at = :next_at,
                        status = :status,
                        ended_at = CASE WHEN :finished THEN :now ELSE ended_at END,
                        last_error = NULL
                    WHERE id = :id
                    """
                ),
                {
                    "id": ring["id"],
                    "sent": sent,
                    "next_at": now + timedelta(minutes=ring["interval_minutes"]),
                    "status": STATUS_EXHAUSTED if finished else STATUS_ACTIVE,
                    "finished": finished,
                    "now": now,
                },
            )
            counts["repeated"] += 1
            if finished:
                counts["exhausted"] += 1

        await session.commit()

    return counts


async def _end(
    session: AsyncSession,
    ring: dict[str, Any],
    status: str,
    now: datetime,
    *,
    error: str | None = None,
) -> None:
    await session.execute(
        text(
            """
            UPDATE public.kemet_rings
            SET status = :status, ended_at = :now, last_error = :error
            WHERE id = :id AND status = 'active'
            """
        ),
        {"id": ring["id"], "status": status, "now": now, "error": error},
    )

"""Reminders: schedule math, storage and the loop that fires them.

A due reminder becomes a normal outbox draft. It waits for the owner's
approval like every other draft and never sends on its own. This module
does not touch the outbox, approval or delivery code, it only calls
OutboxRepository.create_draft.

Time zones. The default is Africa/Cairo. Egypt reinstated daylight saving
time in 2023 (UTC+3 from late April to late October, UTC+2 otherwise), so
the offset is not fixed. Everything here goes through zoneinfo, which knows
the rules, and wall-clock times ("every day at 9:00") stay at 9:00 Cairo
time across the change.
"""

from __future__ import annotations

import logging
from datetime import datetime, time, timedelta, timezone
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.outbox_repository import OutboxError, OutboxRepository

logger = logging.getLogger(__name__)

DEFAULT_TIMEZONE = "Africa/Cairo"
KINDS = ("once", "daily", "weekly", "interval")
MIN_INTERVAL_MINUTES = 5
MAX_INTERVAL_MINUTES = 525600
REMINDER_PREFIX = "⏰ "


class ReminderError(ValueError):
    """The reminder as given cannot be scheduled."""


def get_zone(name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(name or DEFAULT_TIMEZONE)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ReminderError(f"Unknown timezone: {name}") from exc


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def local_to_utc(anchor_local: datetime, zone: ZoneInfo) -> datetime:
    """Wall-clock time in `zone` to UTC. A skipped hour moves forward."""
    naive = anchor_local.replace(tzinfo=None)
    moment = naive.replace(tzinfo=zone)
    utc = moment.astimezone(timezone.utc)
    # A wall-clock time that does not exist (spring forward) round-trips to
    # a different local time. Use the instant it really maps to.
    return utc


def next_occurrence(
    *,
    kind: str,
    anchor_local: datetime,
    timezone_name: str | None,
    interval_minutes: int | None,
    after: datetime,
) -> datetime | None:
    """
    The first fire time strictly after `after`, in UTC, or None when a
    one-time reminder has no later fire.

    This is also how missed fires are skipped: asking for the first time
    after *now* jumps over every occurrence the worker slept through.
    """
    if kind not in KINDS:
        raise ReminderError(f"Unknown recurrence: {kind}")

    zone = get_zone(timezone_name)
    after_utc = _aware(after).astimezone(timezone.utc)
    anchor_naive = anchor_local.replace(tzinfo=None)
    anchor_utc = local_to_utc(anchor_naive, zone)

    if kind == "once":
        return anchor_utc if anchor_utc > after_utc else None

    if kind == "interval":
        if not interval_minutes or interval_minutes < MIN_INTERVAL_MINUTES:
            raise ReminderError("Interval is too short.")
        step = timedelta(minutes=interval_minutes)
        if anchor_utc > after_utc:
            return anchor_utc
        elapsed = after_utc - anchor_utc
        steps = elapsed // step + 1
        return anchor_utc + steps * step

    step_days = 1 if kind == "daily" else 7
    local_after = after_utc.astimezone(zone).replace(tzinfo=None)
    day = anchor_naive.date()

    if local_after.date() > day:
        gap = (local_after.date() - day).days
        day = day + timedelta(days=(gap // step_days) * step_days)

    for _ in range(0, 800):
        candidate_local = datetime.combine(day, anchor_naive.time())
        candidate = local_to_utc(candidate_local, zone)
        if candidate > after_utc:
            return candidate
        day = day + timedelta(days=step_days)

    raise ReminderError("Could not find the next fire time.")


def validate_spec(
    *,
    kind: str,
    interval_minutes: int | None,
    message: str,
) -> None:
    if kind not in KINDS:
        raise ReminderError("Recurrence must be once, daily, weekly or interval.")
    if not (message or "").strip():
        raise ReminderError("The message is empty.")
    if kind == "interval":
        if interval_minutes is None:
            raise ReminderError("An interval reminder needs interval_minutes.")
        if not MIN_INTERVAL_MINUTES <= interval_minutes <= MAX_INTERVAL_MINUTES:
            raise ReminderError("Interval must be 5 minutes to 365 days.")
    elif interval_minutes is not None:
        raise ReminderError("interval_minutes is only for interval reminders.")


class ReminderRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        *,
        owner_id: UUID,
        recipient: dict[str, Any],
        message: str,
        anchor_local: datetime,
        kind: str,
        interval_minutes: int | None = None,
        timezone_name: str | None = None,
        now: datetime | None = None,
        source_message_id: str | None = None,
        app_conversation_id: UUID | None = None,
    ) -> dict[str, Any]:
        timezone_name = timezone_name or DEFAULT_TIMEZONE
        validate_spec(
            kind=kind,
            interval_minutes=interval_minutes,
            message=message,
        )
        now = _aware(now or datetime.now(timezone.utc))

        first = next_occurrence(
            kind=kind,
            anchor_local=anchor_local,
            timezone_name=timezone_name,
            interval_minutes=interval_minutes,
            after=now - timedelta(seconds=1) if kind != "once" else now,
        )
        if first is None:
            raise ReminderError("That time is already in the past.")

        result = await self.session.execute(
            text(
                """
                INSERT INTO public.kemet_reminders (
                    owner_id, recipient_id, connector_account_id, provider,
                    message, timezone, anchor_local, recurrence_kind,
                    interval_minutes, next_fire_at, source_message_id,
                    app_conversation_id
                )
                VALUES (
                    :owner_id, :recipient_id, :account_id, :provider,
                    :message, :timezone, :anchor_local, :kind,
                    :interval_minutes, :next_fire_at, :source_message_id,
                    :app_conversation_id
                )
                ON CONFLICT DO NOTHING
                RETURNING *
                """
            ),
            {
                "owner_id": owner_id,
                "recipient_id": recipient["id"],
                "account_id": recipient["connector_account_id"],
                "provider": recipient["provider"],
                "message": message.strip(),
                "timezone": timezone_name,
                "anchor_local": anchor_local.replace(tzinfo=None),
                "kind": kind,
                "interval_minutes": interval_minutes,
                "next_fire_at": first,
                "source_message_id": source_message_id,
                "app_conversation_id": app_conversation_id,
            },
        )
        rows = result.mappings().all()
        if rows:
            return dict(rows[0])
        # The same message already asked for this reminder. Hand back the row
        # it created instead of a second one, so a retry reminds him once.
        if source_message_id:
            existing = await self.session.execute(
                text(
                    "SELECT * FROM public.kemet_reminders "
                    "WHERE owner_id = :owner_id AND source_message_id = :m "
                    "AND deleted_at IS NULL ORDER BY created_at LIMIT 1"
                ),
                {"owner_id": owner_id, "m": source_message_id},
            )
            row = existing.mappings().first()
            if row is not None:
                return dict(row)
        raise ReminderError("That reminder already exists.")

    async def list(self, *, owner_id: UUID) -> list[dict[str, Any]]:
        result = await self.session.execute(
            text(
                """
                SELECT * FROM public.kemet_reminders
                WHERE owner_id = :owner_id AND deleted_at IS NULL
                ORDER BY (next_fire_at IS NULL), next_fire_at, created_at
                """
            ),
            {"owner_id": owner_id},
        )
        return [dict(row) for row in result.mappings().all()]

    async def get(
        self, *, owner_id: UUID, reminder_id: UUID
    ) -> dict[str, Any] | None:
        result = await self.session.execute(
            text(
                """
                SELECT * FROM public.kemet_reminders
                WHERE id = :id AND owner_id = :owner_id AND deleted_at IS NULL
                """
            ),
            {"id": reminder_id, "owner_id": owner_id},
        )
        row = result.mappings().first()
        return dict(row) if row else None

    async def update(
        self,
        *,
        owner_id: UUID,
        reminder_id: UUID,
        changes: dict[str, Any],
        now: datetime | None = None,
    ) -> dict[str, Any] | None:
        """
        Change message, time, recurrence, timezone or pause state. Whenever
        the schedule or the enabled flag changes, next_fire_at is worked out
        again from now, so a resumed reminder never fires for the time it
        was paused through.
        """
        current = await self.get(owner_id=owner_id, reminder_id=reminder_id)
        if current is None:
            return None

        now = _aware(now or datetime.now(timezone.utc))
        merged = {**current, **{k: v for k, v in changes.items()}}

        kind = merged["recurrence_kind"]
        interval = merged["interval_minutes"]
        if kind != "interval":
            interval = None
        validate_spec(
            kind=kind, interval_minutes=interval, message=merged["message"]
        )

        schedule_changed = any(
            key in changes
            for key in (
                "anchor_local",
                "recurrence_kind",
                "interval_minutes",
                "timezone",
                "enabled",
            )
        )

        next_fire = current["next_fire_at"]
        enabled = bool(merged["enabled"])

        if schedule_changed or next_fire is None:
            if enabled:
                next_fire = next_occurrence(
                    kind=kind,
                    anchor_local=merged["anchor_local"],
                    timezone_name=merged["timezone"],
                    interval_minutes=interval,
                    after=now,
                )
                if next_fire is None:
                    raise ReminderError("That time is already in the past.")
            else:
                next_fire = current["next_fire_at"]

        result = await self.session.execute(
            text(
                """
                UPDATE public.kemet_reminders
                SET message = :message,
                    timezone = :timezone,
                    anchor_local = :anchor_local,
                    recurrence_kind = :kind,
                    interval_minutes = :interval,
                    enabled = :enabled,
                    next_fire_at = :next_fire,
                    last_error = NULL,
                    updated_at = now()
                WHERE id = :id AND owner_id = :owner_id AND deleted_at IS NULL
                RETURNING *
                """
            ),
            {
                "id": reminder_id,
                "owner_id": owner_id,
                "message": merged["message"].strip(),
                "timezone": merged["timezone"],
                "anchor_local": merged["anchor_local"].replace(tzinfo=None),
                "kind": kind,
                "interval": interval,
                "enabled": enabled,
                "next_fire": next_fire,
            },
        )
        row = result.mappings().first()
        return dict(row) if row else None

    async def delete(self, *, owner_id: UUID, reminder_id: UUID) -> bool:
        result = await self.session.execute(
            text(
                """
                UPDATE public.kemet_reminders
                SET deleted_at = now(), enabled = FALSE, updated_at = now()
                WHERE id = :id AND owner_id = :owner_id AND deleted_at IS NULL
                """
            ),
            {"id": reminder_id, "owner_id": owner_id},
        )
        return result.rowcount > 0


async def _is_own_chat(session: AsyncSession, recipient_id: Any,
                       own_chat: str | None, own_whatsapp: str | None) -> bool:
    """Only configured self destinations can skip approval."""
    from app.unified import digits
    row = (
        await session.execute(
            text(
                "SELECT provider, provider_recipient_id "
                "FROM public.kemet_trusted_recipients "
                "WHERE id = :r AND revoked_at IS NULL AND verified_at IS NOT NULL "
                "AND person_id = owner_id"
            ),
            {"r": recipient_id},
        )
    ).first()
    if row is None:
        return False
    if row[0] == "telegram":
        return bool(own_chat and str(row[1]).strip() == own_chat.strip())
    number = digits(own_whatsapp)
    return bool(row[0] == "whatsapp" and number and digits(row[1]) == number)


async def _deliver_in_app(session: AsyncSession, reminder: dict, key: str) -> None:
    owner_id = reminder["owner_id"]
    conversation_id = reminder["app_conversation_id"]
    if conversation_id is not None:
        conversation_id = (await session.execute(text(
            "SELECT id FROM kemet_app_conversations WHERE id = :c AND owner_id = :o FOR KEY SHARE"
        ), {"c": conversation_id, "o": owner_id})).scalar()
    if conversation_id is None:
        # Legacy /ask and deleted threads still have a durable owner-only inbox.
        conversation_id = uuid5(NAMESPACE_URL, f"kemet:reminder-inbox:{owner_id}")
        await session.execute(text(
            "INSERT INTO kemet_app_conversations (id, owner_id, title) "
            "VALUES (:c, :o, 'التذكيرات') ON CONFLICT (id) DO NOTHING"
        ), {"c": conversation_id, "o": owner_id})
    await session.execute(text(
        "INSERT INTO kemet_app_messages (id, conversation_id, owner_id, direction, body, status, delivery_note) "
        "SELECT :id, id, owner_id, 'outbound', :body, 'approved', '{\"kind\":\"reminder\"}'::jsonb "
        "FROM kemet_app_conversations WHERE id = :c AND owner_id = :o ON CONFLICT (id) DO NOTHING"
    ), {"id": uuid5(NAMESPACE_URL, f"kemet:{key}"), "c": conversation_id,
        "o": owner_id, "body": "تذكير: " + reminder["message"]})
    await session.execute(text(
        "UPDATE kemet_app_conversations SET updated_at = now() WHERE id = :c AND owner_id = :o"
    ), {"c": conversation_id, "o": owner_id})


async def fire_due_reminders(
    session_factory: async_sessionmaker,
    *,
    now: datetime | None = None,
    batch_size: int = 50,
    own_chat: str | None = None,
    own_whatsapp: str | None = None,
    app_only: bool = False,
) -> dict[str, int]:
    """
    Deliver app reminders, queue connector reminders, and advance their schedule.

    - One draft per reminder per pass, however many fires were missed. The
      next time is computed from now, so a worker that was down fires once
      and skips the backlog.
    - Rows are locked with FOR UPDATE SKIP LOCKED and the draft carries an
      idempotency key built from the reminder and the scheduled time, so two
      workers, or a retry after a crash, cannot double fire.
    - A draft that cannot be created (for example the recipient was revoked)
      is recorded in last_error and the reminder still moves on, so it does
      not retry every pass forever.
    - A reminder that goes back to a configured self channel is approved
      as it is created, because he is the only person who could approve it
      and a reminder he set himself is one he already agreed to receive.
      Every other recipient still waits for a human approval.
    """
    now = _aware(now or datetime.now(timezone.utc))
    counts = {"fired": 0, "failed": 0, "completed": 0}

    async with session_factory() as session:
        result = await session.execute(
            text(
                """
                SELECT *
                FROM public.kemet_reminders
                WHERE enabled
                  AND deleted_at IS NULL
                  AND next_fire_at IS NOT NULL
                  AND next_fire_at <= :now
                  AND (NOT :app_only OR provider = 'app')
                ORDER BY next_fire_at
                LIMIT :limit
                FOR UPDATE SKIP LOCKED
                """
            ),
            {"now": now, "limit": batch_size, "app_only": app_only},
        )
        due = [dict(row) for row in result.mappings().all()]

        for reminder in due:
            scheduled = _aware(reminder["next_fire_at"])
            key = f"reminder:{reminder['id']}:{int(scheduled.timestamp())}"
            error: str | None = None

            try:
                async with session.begin_nested():
                    if reminder["provider"] == "app":
                        await _deliver_in_app(session, reminder, key)
                    else:
                        repository = OutboxRepository(session)
                        draft = await repository.create_draft(
                            owner_id=reminder["owner_id"],
                            connector_account_id=reminder["connector_account_id"],
                            recipient_id=reminder["recipient_id"],
                            provider=reminder["provider"],
                            message_kind="text",
                            payload={"text": REMINDER_PREFIX + reminder["message"]},
                            idempotency_key=key,
                        )
                        if (own_chat or own_whatsapp) and await _is_own_chat(
                            session, reminder["recipient_id"], own_chat, own_whatsapp
                        ):
                            await repository.approve(
                                owner_id=reminder["owner_id"],
                                outbox_id=draft["id"],
                                expected_payload_digest=draft["payload_digest"],
                            )
            except Exception as exc:  # recorded, never raised into the loop
                error = f"{type(exc).__name__}: {exc}"[:500]
                logger.warning("reminder %s draft failed: %s", reminder["id"], error)

            following = next_occurrence(
                kind=reminder["recurrence_kind"],
                anchor_local=reminder["anchor_local"],
                timezone_name=reminder["timezone"],
                interval_minutes=reminder["interval_minutes"],
                after=now,
            )

            await session.execute(
                text(
                    """
                    UPDATE public.kemet_reminders
                    SET next_fire_at = :following,
                        enabled = :still_enabled,
                        last_fired_at = CASE WHEN :failed THEN last_fired_at
                                             ELSE :now END,
                        fire_count = fire_count + CASE WHEN :failed THEN 0
                                                       ELSE 1 END,
                        last_error = :error,
                        updated_at = now()
                    WHERE id = :id
                    """
                ),
                {
                    "id": reminder["id"],
                    "following": following,
                    "still_enabled": following is not None,
                    "failed": error is not None,
                    "now": now,
                    "error": error,
                },
            )

            if error:
                counts["failed"] += 1
            else:
                counts["fired"] += 1
            if following is None:
                counts["completed"] += 1

        await session.commit()

    return counts

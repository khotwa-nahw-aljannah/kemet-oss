"""The daily briefing: what to collect, how to say it, and the push.

Collecting is read-only. The push (fire_due_briefings) is opt-in: nothing is
sent unless the owner turned it on and picked who receives it. It follows the
ring precedent: one draft created and approved under the owner's single
decision to switch the briefing on, through OutboxRepository.create_draft and
.approve. It does not edit outbox, approval or delivery code.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, time, timedelta, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.outbox_repository import OutboxRepository
from app.reminders import DEFAULT_TIMEZONE, ReminderRepository, get_zone

logger = logging.getLogger(__name__)

PREVIEW_CHARS = 120
MAX_ITEMS = 10


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def _local(value: datetime | None, zone_name: str) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(get_zone(zone_name)).strftime("%H:%M")


def build_summary(reminders: int, drafts: int, contacts: int) -> str:
    parts = [
        f"{reminders} تذكير خلال ٢٤ ساعة" if reminders else "مفيش تذكيرات خلال ٢٤ ساعة",
        f"{drafts} رد مستني موافقتك" if drafts else "مفيش ردود مستنية",
    ]
    if contacts:
        parts.append(f"{contacts} جهة اتصال مستنية التأكيد")
    return "، ".join(parts)


async def _drafts(session: AsyncSession, owner_id) -> list[dict[str, Any]]:
    rows = (
        await session.execute(
            text(
                """
                SELECT id, provider, created_at, payload ->> 'text' AS body
                FROM public.kemet_connector_outbox
                WHERE owner_id = :owner_id AND status = 'draft'
                ORDER BY created_at DESC
                LIMIT :limit
                """
            ),
            {"owner_id": owner_id, "limit": MAX_ITEMS},
        )
    ).mappings().all()
    return [
        {
            "id": str(r["id"]),
            "provider": r["provider"],
            "created_at": _iso(r["created_at"]),
            "preview": (r["body"] or "")[:PREVIEW_CHARS],
        }
        for r in rows
    ]


async def _pending_contacts(session: AsyncSession, owner_id) -> int:
    try:
        return int(
            (
                await session.execute(
                    text(
                        "SELECT count(*) FROM public.kemet_pending_contacts "
                        "WHERE owner_id = :owner_id"
                    ),
                    {"owner_id": owner_id},
                )
            ).scalar_one()
        )
    except Exception:
        await session.rollback()
        return 0


async def collect(
    session: AsyncSession, owner_id, *, now: datetime | None = None
) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    horizon = now + timedelta(hours=24)

    rows = await ReminderRepository(session).list(owner_id=owner_id)
    upcoming = []
    for row in rows:
        due = row["next_fire_at"]
        if not row["enabled"] or due is None:
            continue
        if due.tzinfo is None:
            due = due.replace(tzinfo=timezone.utc)
        if now <= due <= horizon:
            upcoming.append(
                {
                    "id": str(row["id"]),
                    "message": row["message"][:PREVIEW_CHARS],
                    "next_fire_at": _iso(row["next_fire_at"]),
                    "next_fire_local": _local(row["next_fire_at"], row["timezone"]),
                }
            )
    upcoming.sort(key=lambda item: item["next_fire_at"])

    drafts = await _drafts(session, owner_id)
    contacts = await _pending_contacts(session, owner_id)
    return {
        "generated_at": _iso(now),
        "summary": build_summary(len(upcoming), len(drafts), contacts),
        "reminders": upcoming[:MAX_ITEMS],
        "drafts_waiting": drafts,
        "pending_contacts": contacts,
    }


def render_text(data: dict[str, Any]) -> str:
    """The push message. Plain Arabic, short, no markup."""
    lines = ["صباح الخير. ملخص اليوم:", data["summary"]]
    if data["reminders"]:
        lines.append("")
        lines.append("التذكيرات:")
        for item in data["reminders"][:5]:
            lines.append(f"- {item['next_fire_local']} {item['message']}")
    if data["drafts_waiting"]:
        lines.append("")
        lines.append(f"ردود مستنية موافقتك: {len(data['drafts_waiting'])}")
    return "\n".join(lines)


class BriefingRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, owner_id) -> dict[str, Any]:
        row = (
            await self.session.execute(
                text(
                    "SELECT enabled, recipient_id, at_local, timezone, "
                    "last_sent_on, last_error "
                    "FROM public.kemet_briefing_settings WHERE owner_id = :o"
                ),
                {"o": owner_id},
            )
        ).mappings().first()
        if row is None:
            return {
                "enabled": False, "recipient_id": None, "at": "07:30",
                "timezone": DEFAULT_TIMEZONE, "last_sent_on": None,
                "last_error": None,
            }
        return {
            "enabled": bool(row["enabled"]),
            "recipient_id": str(row["recipient_id"]) if row["recipient_id"] else None,
            "at": row["at_local"].strftime("%H:%M"),
            "timezone": row["timezone"],
            "last_sent_on": row["last_sent_on"].isoformat() if row["last_sent_on"] else None,
            "last_error": row["last_error"],
        }

    async def save(
        self, owner_id, *, enabled: bool, recipient_id, at: time, timezone_name: str
    ) -> None:
        get_zone(timezone_name)  # raises on an unknown zone
        await self.session.execute(
            text(
                """
                INSERT INTO public.kemet_briefing_settings
                    (owner_id, enabled, recipient_id, at_local, timezone)
                VALUES (:o, :enabled, :recipient, :at, :tz)
                ON CONFLICT (owner_id) DO UPDATE SET
                    enabled = :enabled, recipient_id = :recipient,
                    at_local = :at, timezone = :tz, updated_at = now()
                """
            ),
            {"o": owner_id, "enabled": enabled, "recipient": recipient_id,
             "at": at, "tz": timezone_name},
        )


async def fire_due_briefings(
    session_factory: async_sessionmaker,
    *,
    now: datetime | None = None,
) -> dict[str, int]:
    """Send today's briefing once per owner, after their chosen local time.

    One per local day (idempotency key owner+date), so a restart or a second
    pass cannot send it twice. A worker that was down sends late the same
    day and skips a missed day. A failure is recorded in last_error and the
    day is still marked done, so it does not retry every pass.
    """
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    counts = {"sent": 0, "failed": 0}

    async with session_factory() as session:
        owners = (
            await session.execute(
                text(
                    "SELECT owner_id, recipient_id, at_local, timezone, last_sent_on "
                    "FROM public.kemet_briefing_settings "
                    "WHERE enabled AND recipient_id IS NOT NULL "
                    "FOR UPDATE SKIP LOCKED"
                )
            )
        ).mappings().all()

        for row in owners:
            local_now = now.astimezone(get_zone(row["timezone"]))
            today: date = local_now.date()
            if row["last_sent_on"] == today or local_now.time() < row["at_local"]:
                continue

            error = None
            try:
                async with session.begin_nested():
                    recipient = (
                        await session.execute(
                            text(
                                "SELECT connector_account_id, provider "
                                "FROM public.kemet_trusted_recipients "
                                "WHERE id = :r AND owner_id = :o AND revoked_at IS NULL"
                            ),
                            {"r": row["recipient_id"], "o": row["owner_id"]},
                        )
                    ).mappings().first()
                    if recipient is None:
                        raise ValueError("recipient is gone or revoked")
                    data = await collect(session, row["owner_id"], now=now)
                    repository = OutboxRepository(session)
                    draft = await repository.create_draft(
                        owner_id=row["owner_id"],
                        connector_account_id=recipient["connector_account_id"],
                        recipient_id=row["recipient_id"],
                        provider=recipient["provider"],
                        message_kind="text",
                        payload={"text": render_text(data)},
                        idempotency_key=f"briefing:{row['owner_id']}:{today.isoformat()}",
                    )
                    # The owner's switch-on decision covers this one send.
                    await repository.approve(
                        owner_id=row["owner_id"],
                        outbox_id=draft["id"],
                        expected_payload_digest=draft["payload_digest"],
                    )
            except Exception as exc:  # recorded, never raised into the loop
                error = f"{type(exc).__name__}: {exc}"[:500]
                logger.warning("briefing for %s failed: %s", row["owner_id"], error)

            await session.execute(
                text(
                    "UPDATE public.kemet_briefing_settings "
                    "SET last_sent_on = :today, last_error = :error "
                    "WHERE owner_id = :o"
                ),
                {"today": today, "error": error, "o": row["owner_id"]},
            )
            counts["failed" if error else "sent"] += 1

        await session.commit()
    return counts

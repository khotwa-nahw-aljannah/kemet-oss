from __future__ import annotations

import hashlib
import json
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class OutboxError(Exception):
    pass


class OutboxNotFound(OutboxError):
    pass


class OutboxConflict(OutboxError):
    pass


def canonical_json(value: Any) -> str:
    # Evidence copied out of a database row carries datetimes and UUIDs.
    # Without a fallback the whole write fails on the one path that most
    # needs to record what it saw, so anything unknown becomes its text form.
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )


def sha256_json(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


class OutboxRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_safety_lock(self) -> dict[str, Any]:
        result = await self.session.execute(
            text("""
                SELECT id, locked, reason, locked_at
                FROM kemet_delivery_kill_switch
                WHERE id = 1
                FOR UPDATE
            """)
        )
        row = result.mappings().first()
        if row is None:
            raise OutboxError("Delivery safety row is missing; fail closed.")
        return dict(row)

    async def assert_delivery_unlocked(self) -> None:
        lock = await self.get_safety_lock()
        if lock["locked"]:
            raise OutboxConflict(
                f"Delivery safety lock is active: {lock.get('reason') or 'unspecified'}"
            )

    async def get_outbox(self, outbox_id: UUID) -> dict[str, Any]:
        result = await self.session.execute(
            text("""
                SELECT *
                FROM kemet_connector_outbox
                WHERE id = :outbox_id
            """),
            {"outbox_id": outbox_id},
        )
        row = result.mappings().first()
        if row is None:
            raise OutboxNotFound(str(outbox_id))
        return dict(row)

    async def list_delivery_events(
        self,
        outbox_id: UUID,
    ) -> list[dict[str, Any]]:
        result = await self.session.execute(
            text("""
                SELECT id, outbox_id, provider, event_type,
                       provider_message_id, event_payload,
                       created_at
                FROM kemet_delivery_events
                WHERE outbox_id = :outbox_id
                ORDER BY created_at, id
            """),
            {"outbox_id": outbox_id},
        )
        return [dict(row) for row in result.mappings().all()]

    async def has_terminal_or_uncertain_evidence(
        self,
        outbox_id: UUID,
    ) -> bool:
        result = await self.session.execute(
            text("""
                SELECT EXISTS (
                    SELECT 1
                    FROM kemet_delivery_events
                    WHERE outbox_id = :outbox_id
                      AND event_type IN (
                          'sent',
                          'delivered',
                          'read',
                          'failed',
                          'uncertain',
                          'manual_review'
                      )
                )
            """),
            {"outbox_id": outbox_id},
        )
        return bool(result.scalar())

    async def create_draft(
        self,
        *,
        owner_id: UUID,
        connector_account_id: UUID,
        recipient_id: UUID,
        provider: str,
        message_kind: str,
        payload: dict[str, Any],
        idempotency_key: str,
        turn_id: UUID | None = None,
    ) -> dict[str, Any]:
        if provider not in {"telegram", "whatsapp"}:
            raise OutboxError("Unsupported provider.")

        payload_digest = sha256_json(payload)

        recipient = await self.session.execute(
            text("""
                SELECT id
                FROM kemet_trusted_recipients
                WHERE id = :recipient_id
                  AND owner_id = :owner_id
                  AND connector_account_id = :connector_account_id
                  AND provider = :provider
                  AND revoked_at IS NULL
                FOR SHARE
            """),
            {
                "recipient_id": recipient_id,
                "owner_id": owner_id,
                "connector_account_id": connector_account_id,
                "provider": provider,
            },
        )
        if recipient.first() is None:
            raise OutboxConflict("Recipient is not trusted for this account.")

        result = await self.session.execute(
            text("""
                INSERT INTO kemet_connector_outbox (
                    owner_id,
                    connector_account_id,
                    recipient_id,
                    provider,
                    message_kind,
                    payload,
                    payload_digest,
                    idempotency_key,
                    turn_id,
                    status,
                    delivery_outcome,
                    attempt_count,
                    created_at,
                    updated_at
                )
                VALUES (
                    :owner_id,
                    :connector_account_id,
                    :recipient_id,
                    :provider,
                    :message_kind,
                    CAST(:payload AS jsonb),
                    :payload_digest,
                    :idempotency_key,
                    :turn_id,
                    'draft',
                    'pending',
                    0,
                    now(),
                    now()
                )
                ON CONFLICT (owner_id, idempotency_key)
                DO NOTHING
                RETURNING *
            """),
            {
                "owner_id": owner_id,
                "connector_account_id": connector_account_id,
                "recipient_id": recipient_id,
                "provider": provider,
                "message_kind": message_kind,
                "payload": canonical_json(payload),
                "payload_digest": payload_digest,
                "idempotency_key": idempotency_key,
                "turn_id": turn_id,
            },
        )
        row = result.mappings().first()

        if row is None:
            existing = await self.session.execute(
                text("""
                    SELECT *
                    FROM kemet_connector_outbox
                    WHERE owner_id = :owner_id
                      AND idempotency_key = :idempotency_key
                    FOR UPDATE
                """),
                {
                    "owner_id": owner_id,
                    "idempotency_key": idempotency_key,
                },
            )
            old = existing.mappings().first()
            if old is None:
                raise OutboxConflict("Idempotency conflict could not be resolved.")
            if old["payload_digest"] != payload_digest:
                raise OutboxConflict(
                    "Idempotency key was already used with a different payload."
                )
            return dict(old)

        return dict(row)

    async def cancel_pending_for_recipient(
        self,
        *,
        owner_id: UUID,
        recipient_id: UUID,
        reason: str = "superseded",
    ) -> int:
        """Cancel drafts that have not gone out yet, and say how many.

        A regenerated preview replaces the old one without deleting it: the
        row keeps its payload and is marked cancelled, so the history still
        shows what was written and why it was never sent. Rows that are
        already sending, sent or uncertain are left alone.
        """
        result = await self.session.execute(
            text(
                """
                UPDATE kemet_connector_outbox
                SET status = 'cancelled'
                WHERE owner_id = :owner_id
                  AND recipient_id = :recipient_id
                  AND status IN ('draft', 'approved', 'queued')
                RETURNING id
                """
            ),
            {"owner_id": owner_id, "recipient_id": recipient_id},
        )
        rows = result.all()
        if rows:
            self.session.info.setdefault("cancelled_reason", reason)
        return len(rows)

    async def approve(
        self,
        *,
        owner_id: UUID,
        outbox_id: UUID,
        expected_payload_digest: str,
    ) -> dict[str, Any]:
        result = await self.session.execute(
            text("""
                SELECT *
                FROM kemet_connector_outbox
                WHERE id = :outbox_id
                  AND owner_id = :owner_id
                FOR UPDATE
            """),
            {"outbox_id": outbox_id, "owner_id": owner_id},
        )
        row = result.mappings().first()
        if row is None:
            raise OutboxNotFound(str(outbox_id))

        if row["payload_digest"] != expected_payload_digest:
            raise OutboxConflict("Payload changed after the approval preview.")

        if row["delivery_outcome"] != "pending":
            raise OutboxConflict("Only pending messages can be approved.")

        if row["status"] not in {"draft", "approved"}:
            raise OutboxConflict("Message is not in an approvable state.")

        await self.assert_delivery_unlocked()

        updated = await self.session.execute(
            text("""
                UPDATE kemet_connector_outbox
                SET status = 'approved',
                    approval_hash = payload_digest,
                    approved_at = now(),
                    updated_at = now()
                WHERE id = :outbox_id
                  AND owner_id = :owner_id
                RETURNING *
            """),
            {"outbox_id": outbox_id, "owner_id": owner_id},
        )
        return dict(updated.mappings().one())

    async def record_event(
        self,
        *,
        outbox_id: UUID,
        provider: str,
        event_type: str,
        provider_message_id: str | None = None,
        event_payload: dict[str, Any] | None = None,
        event_key: str | None = None,
    ) -> dict[str, Any]:
        """Write one delivery event for this row.

        ``event_key`` disambiguates events that repeat for the same row and
        carry no provider message id, such as the second time a row is
        parked: the source event id is unique per account, so without it the
        second parking would collide with the first and be dropped.
        """
        result = await self.session.execute(
            text("""
                INSERT INTO kemet_delivery_events (
                    outbox_id,
                    connector_account_id,
                    owner_id,
                    provider,
                    source_event_id,
                    event_digest,
                    event_type,
                    provider_message_id,
                    event_payload,
                    occurred_at,
                    created_at
                )
                SELECT
                    o.id,
                    o.connector_account_id,
                    o.owner_id,
                    :provider,
                    :source_event_id,
                    :event_digest,
                    :event_type,
                    :provider_message_id,
                    CAST(:event_payload AS jsonb),
                    now(),
                    now()
                FROM kemet_connector_outbox o
                WHERE o.id = :outbox_id
                RETURNING *
            """),
            {
                "outbox_id": outbox_id,
                "provider": provider,
                "event_type": event_type,
                "provider_message_id": provider_message_id,
                "event_payload": canonical_json(event_payload or {}),
                "source_event_id": (
                    f"outbox:{outbox_id}:{event_type}:"
                    f"{event_key if event_key is not None else (provider_message_id or '')}"
                ),
                "event_digest": sha256_json(
                    {
                        "outbox_id": str(outbox_id),
                        "provider": provider,
                        "event_type": event_type,
                        "provider_message_id": provider_message_id,
                        "event_payload": event_payload or {},
                    }
                ),
            },
        )
        return dict(result.mappings().one())

    async def mark_uncertain(
        self,
        *,
        outbox_id: UUID,
        provider: str,
        reason: str,
    ) -> None:
        await self.session.execute(
            text("""
                UPDATE kemet_connector_outbox
                SET status = 'uncertain',
                    delivery_outcome = 'uncertain',
                    last_delivery_error_code = :reason,
                    outcome_recorded_at = now(),
                    claim_token = NULL,
                    claimed_at = NULL,
                    updated_at = now()
                WHERE id = :outbox_id
                  AND delivery_outcome IN ('pending', 'uncertain')
            """),
            {"outbox_id": outbox_id, "reason": reason},
        )
        await self.record_event(
            outbox_id=outbox_id,
            provider=provider,
            event_type="uncertain",
            event_payload={"reason": reason},
        )

    async def mark_manual_review(
        self,
        *,
        outbox_id: UUID,
        provider: str,
        reason: str,
        evidence: dict[str, Any],
    ) -> None:
        await self.session.execute(
            text("""
                UPDATE kemet_connector_outbox
                SET status = 'manual_review',
                    delivery_outcome = 'manual_review',
                    last_delivery_error_code = :reason,
                    outcome_recorded_at = now(),
                    claim_token = NULL,
                    claimed_at = NULL,
                    updated_at = now()
                WHERE id = :outbox_id
            """),
            {"outbox_id": outbox_id, "reason": reason},
        )
        await self.record_event(
            outbox_id=outbox_id,
            provider=provider,
            event_type="manual_review",
            event_payload={"reason": reason, "evidence": evidence},
        )
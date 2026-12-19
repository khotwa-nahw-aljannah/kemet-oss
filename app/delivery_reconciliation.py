from __future__ import annotations

import hashlib
import json
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.outbox_repository import (
    OutboxConflict,
    OutboxNotFound,
    OutboxRepository,
)


class ReconciliationError(Exception):
    pass


def stable_hash(value: Any) -> str:
    # Evidence copied out of a database row carries datetimes and UUIDs.
    raw = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class DeliveryReconciliation:
    def __init__(
        self,
        session: AsyncSession,
        *,
        telegram_status_client: Any,
        whatsapp_status_client: Any,
    ):
        self.session = session
        self.repo = OutboxRepository(session)
        self.telegram_status_client = telegram_status_client
        self.whatsapp_status_client = whatsapp_status_client

    async def _record_reconciliation(
        self,
        *,
        outbox_id: UUID,
        provider: str,
        result: str,
        evidence: dict[str, Any],
        reason: str | None = None,
    ) -> None:
        await self.session.execute(
            text("""
                INSERT INTO kemet_delivery_reconciliations (
                    outbox_id,
                    owner_id,
                    provider,
                    result,
                    reconciliation_result,
                    evidence,
                    evidence_digest,
                    reason,
                    created_at
                )
                SELECT
                    o.id,
                    o.owner_id,
                    :provider,
                    CASE :result
                        WHEN 'delivered' THEN 'confirmed_sent'
                        WHEN 'sent' THEN 'confirmed_sent'
                        WHEN 'read' THEN 'confirmed_sent'
                        WHEN 'failed' THEN 'confirmed_failed'
                        ELSE :result
                    END,
                    :result,
                    CAST(:evidence AS jsonb),
                    :evidence_digest,
                    :reason,
                    now()
                FROM kemet_connector_outbox o
                WHERE o.id = :outbox_id
            """),
            {
                "outbox_id": outbox_id,
                "provider": provider,
                "result": result,
                "evidence": json.dumps(
                    evidence,
                    ensure_ascii=False,
                    sort_keys=True,
                    default=str,
                ),
                "evidence_digest": stable_hash(evidence),
                "reason": reason,
            },
        )

    async def _get_message(self, outbox_id: UUID) -> dict[str, Any]:
        result = await self.session.execute(
            text("""
                SELECT *
                FROM kemet_connector_outbox
                WHERE id = :outbox_id
                FOR UPDATE
            """),
            {"outbox_id": outbox_id},
        )
        row = result.mappings().first()
        if row is None:
            raise OutboxNotFound(str(outbox_id))
        return dict(row)

    async def _get_prior_evidence(
        self,
        outbox_id: UUID,
    ) -> list[dict[str, Any]]:
        return await self.repo.list_delivery_events(outbox_id)

    async def _apply_confirmed(
        self,
        *,
        message: dict[str, Any],
        provider: str,
        provider_message_id: str | None,
        provider_status: str,
        evidence: dict[str, Any],
    ) -> str:
        if provider_status == "delivered":
            outcome = "delivered"
        elif provider_status == "sent":
            outcome = "sent"
        elif provider_status == "read":
            outcome = "read"
        elif provider_status == "failed":
            outcome = "failed"
        else:
            raise ReconciliationError("Unsupported terminal provider status.")

        await self.session.execute(
            text("""
                UPDATE kemet_connector_outbox
                SET status = :status,
                    delivery_outcome = :outcome,
                    provider_message_id = COALESCE(
                        provider_message_id,
                        :provider_message_id
                    ),
                    last_delivery_error_code = CASE
                        WHEN :outcome = 'failed'
                        THEN :failure_reason
                        ELSE NULL
                    END,
                    outcome_recorded_at = now(),
                    claim_token = NULL,
                    claimed_at = NULL,
                    updated_at = now()
                WHERE id = :outbox_id
            """),
            {
                "status": outcome,
                "outcome": outcome,
                "provider_message_id": provider_message_id,
                "failure_reason": evidence.get("error_code"),
                "outbox_id": message["id"],
            },
        )

        await self.repo.record_event(
            outbox_id=message["id"],
            provider=provider,
            event_type=outcome,
            provider_message_id=provider_message_id,
            event_payload=evidence,
        )
        return outcome

    async def reconcile(self, outbox_id: UUID) -> dict[str, Any]:
        lock = await self.repo.get_safety_lock()
        if lock["locked"]:
            raise OutboxConflict(
                "Final delivery safety lock blocks all reconciliation."
            )

        message = await self._get_message(outbox_id)
        provider = message["provider"]

        if provider not in {"telegram", "whatsapp"}:
            raise ReconciliationError("Unsupported provider.")

        if message["delivery_outcome"] not in {
            "uncertain",
            "manual_review",
        } and message["status"] not in {"uncertain", "manual_review"}:
            raise OutboxConflict(
                "Only uncertain or manually held messages can be reconciled."
            )

        prior = await self._get_prior_evidence(outbox_id)
        terminal_types = {"failed", "delivered", "read"}
        prior_terminal = [
            item for item in prior
            if item["event_type"] in {"sent", *terminal_types}
        ]

        event_types = [item["event_type"] for item in prior_terminal]
        regressed = any(
            (b == "failed" and a in {"sent", "delivered", "read"})
            or (a == "failed" and b in {"delivered", "read"})
            for a, b in zip(event_types, event_types[1:])
        )

        if regressed:
            evidence = {"prior_events": prior_terminal}
            await self.repo.mark_manual_review(
                outbox_id=outbox_id,
                provider=provider,
                reason="Conflicting persisted delivery events.",
                evidence=evidence,
            )
            await self._record_reconciliation(
                outbox_id=outbox_id,
                provider=provider,
                result="manual_review",
                evidence=evidence,
                reason="Conflicting persisted delivery events.",
            )
            return {"result": "manual_review", "resend": False}

        if prior_terminal and prior_terminal[-1]["event_type"] in terminal_types:
            existing = prior_terminal[-1]
            # The provider already told us how this ended, but the outbox row
            # may still be sitting in uncertain because the event was recorded
            # before the row was settled. Settle it from that evidence instead
            # of leaving the message uncertain forever.
            await self.session.execute(
                text("""
                    UPDATE kemet_connector_outbox
                    SET status = :outcome,
                        delivery_outcome = :outcome,
                        provider_message_id = COALESCE(
                            provider_message_id,
                            :provider_message_id
                        ),
                        outcome_recorded_at = now(),
                        claim_token = NULL,
                        claimed_at = NULL,
                        updated_at = now()
                    WHERE id = :outbox_id
                """),
                {
                    "outcome": existing["event_type"],
                    "provider_message_id": existing.get(
                        "provider_message_id"
                    ),
                    "outbox_id": outbox_id,
                },
            )
            await self._record_reconciliation(
                outbox_id=outbox_id,
                provider=provider,
                result="already_recorded",
                evidence=existing,
            )
            return {
                "result": "already_recorded",
                "event_type": existing["event_type"],
            }

        provider_message_id = message.get("provider_message_id")

        if provider == "telegram":
            evidence = {
                "provider": "telegram",
                "provider_message_id": provider_message_id,
                "status": "unknown",
                "reason": (
                    "Telegram Bot API does not provide a general "
                    "historical message-delivery status lookup."
                ),
            }
            await self._record_reconciliation(
                outbox_id=outbox_id,
                provider=provider,
                result="unknown",
                evidence=evidence,
                reason="No authoritative Telegram delivery evidence.",
            )
            return {"result": "unknown", "resend": False}

        if not provider_message_id:
            evidence = {
                "provider": "whatsapp",
                "status": "unknown",
                "reason": "No provider_message_id is stored.",
            }
            await self._record_reconciliation(
                outbox_id=outbox_id,
                provider=provider,
                result="unknown",
                evidence=evidence,
                reason="Cannot query status without provider message ID.",
            )
            return {"result": "unknown", "resend": False}

        status_result = await self.whatsapp_status_client.get_message_status(
            provider_message_id=provider_message_id
        )

        if not isinstance(status_result, dict):
            raise ReconciliationError("WhatsApp status client returned invalid data.")

        status = str(status_result.get("status", "")).lower()
        returned_id = status_result.get("provider_message_id")

        # A reply we cannot tie to our own message proves nothing about it.
        # That covers both a different ID and no ID at all: a provider that
        # answers without saying which message it is about has not confirmed
        # anything, so the row goes to manual review instead of being settled.
        # Deliberate default, chosen for the safe direction; reversing it means
        # accepting an unattributable answer as if it matched.
        if returned_id != provider_message_id:
            evidence = {
                "requested_message_id": provider_message_id,
                "returned_message_id": returned_id,
                "provider_response": status_result,
            }
            await self.repo.mark_manual_review(
                outbox_id=outbox_id,
                provider=provider,
                reason=(
                    "Provider returned a different message ID."
                    if returned_id
                    else "Provider returned no message ID."
                ),
                evidence=evidence,
            )
            await self._record_reconciliation(
                outbox_id=outbox_id,
                provider=provider,
                result="manual_review",
                evidence=evidence,
                reason="Unconfirmed provider message identity.",
            )
            return {"result": "manual_review", "resend": False}

        if status in {"delivered", "read", "sent", "failed"}:
            result = await self._apply_confirmed(
                message=message,
                provider=provider,
                provider_message_id=provider_message_id,
                provider_status=status,
                evidence=status_result,
            )
            await self._record_reconciliation(
                outbox_id=outbox_id,
                provider=provider,
                result=result,
                evidence=status_result,
            )
            return {"result": result, "resend": False}

        if status in {"accepted", "queued", "processing"}:
            evidence = {
                "provider_message_id": provider_message_id,
                "provider_status": status,
                "provider_response": status_result,
            }
            await self._record_reconciliation(
                outbox_id=outbox_id,
                provider=provider,
                result="unknown",
                evidence=evidence,
                reason="Provider has not supplied a terminal delivery status.",
            )
            return {"result": "unknown", "resend": False}

        evidence = {
            "provider_message_id": provider_message_id,
            "provider_status": status or "missing",
            "provider_response": status_result,
        }
        await self.repo.mark_manual_review(
            outbox_id=outbox_id,
            provider=provider,
            reason="Unrecognized or conflicting provider status.",
            evidence=evidence,
        )
        await self._record_reconciliation(
            outbox_id=outbox_id,
            provider=provider,
            result="manual_review",
            evidence=evidence,
            reason="Unrecognized or conflicting provider status.",
        )
        return {"result": "manual_review", "resend": False}
from __future__ import annotations

from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


class WhatsAppStatusLookupError(Exception):
    pass


class WhatsAppStatusLookup:
    """
    Reads WhatsApp delivery status already persisted by the signed
    WhatsApp webhook processor.

    It uses kemet_delivery_events as the status source and checks
    kemet_connector_webhook_events for the corresponding persisted
    webhook record. It does not call Meta's API.
    """

    STATUS_PRIORITY = {
        "failed": 5,
        "read": 4,
        "delivered": 3,
        "sent": 2,
    }

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
    ):
        self.session_factory = session_factory

    async def get_message_status(
        self,
        *,
        provider_message_id: str,
    ) -> dict[str, Any]:
        if not provider_message_id or not provider_message_id.strip():
            raise ValueError("provider_message_id is required.")

        async with self.session_factory() as session:
            result = await session.execute(
                text("""
                    SELECT
                        event.provider_message_id,
                        event.event_type,
                        CASE
                            WHEN event.event_payload <> '{}'::jsonb
                            THEN event.event_payload
                            ELSE event.payload
                        END AS payload
                    FROM public.kemet_delivery_events AS event
                    JOIN public.kemet_connector_webhook_events AS webhook
                      ON webhook.connector_account_id =
                            event.connector_account_id
                     AND webhook.owner_id = event.owner_id
                     AND webhook.provider = event.provider
                     AND webhook.source_event_id = event.source_event_id
                    WHERE event.provider = 'whatsapp'
                      AND event.provider_message_id = :message_id
                      AND webhook.processing_status = 'processed'
                    ORDER BY event.created_at DESC, event.id DESC
                """),
                {"message_id": provider_message_id},
            )
            rows = result.mappings().all()

        if not rows:
            raise WhatsAppStatusLookupError(
                "No persisted WhatsApp webhook status was found."
            )

        latest = rows[0]
        event_type = str(latest["event_type"]).lower()
        status_value = event_type.rsplit(".", 1)[-1]

        if status_value not in self.STATUS_PRIORITY:
            payload = latest["payload"] or {}
            if isinstance(payload, dict):
                status_value = str(payload.get("status", "")).lower()

        if status_value not in self.STATUS_PRIORITY:
            raise WhatsAppStatusLookupError(
                f"Unsupported persisted WhatsApp status: {event_type}"
            )

        return {
            "status": status_value,
            "provider_message_id": latest["provider_message_id"],
        }


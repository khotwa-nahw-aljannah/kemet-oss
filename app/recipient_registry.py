from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class RecipientRegistryError(Exception):
    pass


class RecipientNotFound(RecipientRegistryError):
    pass


class RecipientNotVerified(RecipientRegistryError):
    pass


class RecipientOptedOut(RecipientRegistryError):
    pass


class RecipientRegistry:
    SUPPORTED_PROVIDERS = frozenset({"telegram", "whatsapp"})

    def __init__(self, session: AsyncSession):
        self.session = session

    @classmethod
    def _provider(cls, provider: str) -> str:
        value = provider.strip().lower()
        if value not in cls.SUPPORTED_PROVIDERS:
            raise ValueError("Unsupported recipient provider.")
        return value

    @staticmethod
    def _mapping(row: Any) -> dict[str, Any]:
        return dict(row)

    async def register(
        self,
        *,
        owner_id: UUID,
        connector_account_id: UUID,
        provider: str,
        provider_recipient_id: str,
        display_name: str | None = None,
    ) -> dict[str, Any]:
        normalized_provider = self._provider(provider)
        recipient_id = provider_recipient_id.strip()

        if not recipient_id:
            raise ValueError("provider_recipient_id is required.")

        account_result = await self.session.execute(
            text(
                """
                SELECT id
                FROM public.kemet_connector_accounts
                WHERE id = :account_id
                  AND owner_id = :owner_id
                  AND provider = :provider
                  AND status = 'active'
                LIMIT 1
                """
            ),
            {
                "account_id": connector_account_id,
                "owner_id": owner_id,
                "provider": normalized_provider,
            },
        )

        if account_result.scalar_one_or_none() is None:
            raise RecipientRegistryError(
                "An active owned connector account is required."
            )

        result = await self.session.execute(
            text(
                """
                INSERT INTO public.kemet_trusted_recipients (
                    id,
                    owner_id,
                    connector_account_id,
                    provider,
                    provider_recipient_id,
                    display_name,
                    verified_at,
                    revoked_at,
                    whatsapp_opt_in_at,
                    whatsapp_opt_out_at,
                    service_window_expires_at,
                    source_event_id,
                    created_at,
                    updated_at
                )
                VALUES (
                    :id,
                    :owner_id,
                    :connector_account_id,
                    :provider,
                    :provider_recipient_id,
                    :display_name,
                    NULL,
                    NULL,
                    NULL,
                    NULL,
                    NULL,
                    NULL,
                    NOW(),
                    NOW()
                )
                ON CONFLICT (
                    connector_account_id,
                    provider_recipient_id
                )
                DO UPDATE SET
                    display_name = EXCLUDED.display_name,
                    updated_at = NOW()
                RETURNING
                    id,
                    owner_id,
                    connector_account_id,
                    provider,
                    provider_recipient_id,
                    display_name,
                    verified_at,
                    revoked_at,
                    whatsapp_opt_in_at,
                    whatsapp_opt_out_at,
                    service_window_expires_at,
                    source_event_id,
                    created_at,
                    updated_at
                """
            ),
            {
                "id": uuid4(),
                "owner_id": owner_id,
                "connector_account_id": connector_account_id,
                "provider": normalized_provider,
                "provider_recipient_id": recipient_id,
                "display_name": display_name.strip() if display_name else None,
            },
        )

        row = result.mappings().one()
        await self.session.commit()
        return self._mapping(row)

    async def verify(
        self,
        *,
        owner_id: UUID,
        recipient_id: UUID,
        source_event_id: str | None = None,
    ) -> dict[str, Any]:
        result = await self.session.execute(
            text(
                """
                UPDATE public.kemet_trusted_recipients
                SET
                    verified_at = COALESCE(verified_at, NOW()),
                    revoked_at = NULL,
                    source_event_id = COALESCE(
                        :source_event_id,
                        source_event_id
                    ),
                    updated_at = NOW()
                WHERE id = :recipient_id
                  AND owner_id = :owner_id
                RETURNING
                    id,
                    owner_id,
                    connector_account_id,
                    provider,
                    provider_recipient_id,
                    display_name,
                    verified_at,
                    revoked_at,
                    whatsapp_opt_in_at,
                    whatsapp_opt_out_at,
                    service_window_expires_at,
                    source_event_id,
                    created_at,
                    updated_at
                """
            ),
            {
                "owner_id": owner_id,
                "recipient_id": recipient_id,
                "source_event_id": source_event_id,
            },
        )

        row = result.mappings().first()
        if row is None:
            raise RecipientNotFound("Recipient not found.")

        await self.session.commit()
        return self._mapping(row)

    async def revoke(
        self,
        *,
        owner_id: UUID,
        recipient_id: UUID,
    ) -> bool:
        result = await self.session.execute(
            text(
                """
                UPDATE public.kemet_trusted_recipients
                SET
                    revoked_at = COALESCE(revoked_at, NOW()),
                    updated_at = NOW()
                WHERE id = :recipient_id
                  AND owner_id = :owner_id
                """
            ),
            {
                "owner_id": owner_id,
                "recipient_id": recipient_id,
            },
        )

        await self.session.commit()
        return bool(result.rowcount)

    async def record_whatsapp_opt_in(
        self,
        *,
        owner_id: UUID,
        recipient_id: UUID,
        source_event_id: str | None = None,
    ) -> dict[str, Any]:
        result = await self.session.execute(
            text(
                """
                UPDATE public.kemet_trusted_recipients
                SET
                    whatsapp_opt_in_at = NOW(),
                    whatsapp_opt_out_at = NULL,
                    source_event_id = COALESCE(
                        :source_event_id,
                        source_event_id
                    ),
                    updated_at = NOW()
                WHERE id = :recipient_id
                  AND owner_id = :owner_id
                  AND provider = 'whatsapp'
                  AND verified_at IS NOT NULL
                  AND revoked_at IS NULL
                RETURNING
                    id,
                    owner_id,
                    connector_account_id,
                    provider,
                    provider_recipient_id,
                    display_name,
                    verified_at,
                    revoked_at,
                    whatsapp_opt_in_at,
                    whatsapp_opt_out_at,
                    service_window_expires_at,
                    source_event_id,
                    created_at,
                    updated_at
                """
            ),
            {
                "owner_id": owner_id,
                "recipient_id": recipient_id,
                "source_event_id": source_event_id,
            },
        )

        row = result.mappings().first()
        if row is None:
            raise RecipientNotVerified(
                "A verified, active WhatsApp recipient is required."
            )

        await self.session.commit()
        return self._mapping(row)

    async def record_whatsapp_opt_out(
        self,
        *,
        owner_id: UUID,
        recipient_id: UUID,
        source_event_id: str | None = None,
    ) -> dict[str, Any]:
        result = await self.session.execute(
            text(
                """
                UPDATE public.kemet_trusted_recipients
                SET
                    whatsapp_opt_out_at = NOW(),
                    service_window_expires_at = NULL,
                    source_event_id = COALESCE(
                        :source_event_id,
                        source_event_id
                    ),
                    updated_at = NOW()
                WHERE id = :recipient_id
                  AND owner_id = :owner_id
                  AND provider = 'whatsapp'
                RETURNING
                    id,
                    owner_id,
                    connector_account_id,
                    provider,
                    provider_recipient_id,
                    display_name,
                    verified_at,
                    revoked_at,
                    whatsapp_opt_in_at,
                    whatsapp_opt_out_at,
                    service_window_expires_at,
                    source_event_id,
                    created_at,
                    updated_at
                """
            ),
            {
                "owner_id": owner_id,
                "recipient_id": recipient_id,
                "source_event_id": source_event_id,
            },
        )

        row = result.mappings().first()
        if row is None:
            raise RecipientNotFound("WhatsApp recipient not found.")

        await self.session.commit()
        return self._mapping(row)

    async def update_service_window(
        self,
        *,
        owner_id: UUID,
        recipient_id: UUID,
        expires_at: datetime,
        source_event_id: str | None = None,
    ) -> dict[str, Any]:
        if expires_at.tzinfo is None:
            raise ValueError("expires_at must be timezone-aware.")

        result = await self.session.execute(
            text(
                """
                UPDATE public.kemet_trusted_recipients
                SET
                    service_window_expires_at = :expires_at,
                    source_event_id = COALESCE(
                        :source_event_id,
                        source_event_id
                    ),
                    updated_at = NOW()
                WHERE id = :recipient_id
                  AND owner_id = :owner_id
                  AND provider = 'whatsapp'
                  AND verified_at IS NOT NULL
                  AND revoked_at IS NULL
                  AND whatsapp_opt_out_at IS NULL
                  AND whatsapp_opt_in_at IS NOT NULL
                RETURNING
                    id,
                    owner_id,
                    connector_account_id,
                    provider,
                    provider_recipient_id,
                    display_name,
                    verified_at,
                    revoked_at,
                    whatsapp_opt_in_at,
                    whatsapp_opt_out_at,
                    service_window_expires_at,
                    source_event_id,
                    created_at,
                    updated_at
                """
            ),
            {
                "owner_id": owner_id,
                "recipient_id": recipient_id,
                "expires_at": expires_at,
                "source_event_id": source_event_id,
            },
        )

        row = result.mappings().first()
        if row is None:
            raise RecipientNotVerified(
                "Recipient is not eligible for a service window."
            )

        await self.session.commit()
        return self._mapping(row)

    async def assert_send_allowed(
        self,
        *,
        owner_id: UUID,
        recipient_id: UUID,
        message_kind: str,
    ) -> dict[str, Any]:
        result = await self.session.execute(
            text(
                """
                SELECT
                    id,
                    owner_id,
                    connector_account_id,
                    provider,
                    provider_recipient_id,
                    display_name,
                    verified_at,
                    revoked_at,
                    whatsapp_opt_in_at,
                    whatsapp_opt_out_at,
                    service_window_expires_at,
                    source_event_id,
                    created_at,
                    updated_at
                FROM public.kemet_trusted_recipients
                WHERE id = :recipient_id
                  AND owner_id = :owner_id
                LIMIT 1
                """
            ),
            {
                "owner_id": owner_id,
                "recipient_id": recipient_id,
            },
        )

        row = result.mappings().first()
        if row is None:
            raise RecipientNotFound("Recipient not found.")

        recipient = self._mapping(row)

        if recipient["verified_at"] is None:
            raise RecipientNotVerified("Recipient is not verified.")

        if recipient["revoked_at"] is not None:
            raise RecipientNotVerified("Recipient verification was revoked.")

        if recipient["provider"] == "whatsapp":
            if recipient["whatsapp_opt_out_at"] is not None:
                raise RecipientOptedOut("Recipient opted out.")

            if recipient["whatsapp_opt_in_at"] is None:
                raise RecipientOptedOut(
                    "Explicit WhatsApp opt-in is required."
                )

            if message_kind == "text":
                expires_at = recipient["service_window_expires_at"]

                if expires_at is None:
                    raise RecipientRegistryError(
                        "WhatsApp service window is not established."
                    )

                if expires_at.tzinfo is None:
                    expires_at = expires_at.replace(
                        tzinfo=timezone.utc
                    )

                if expires_at <= datetime.now(timezone.utc):
                    raise RecipientRegistryError(
                        "WhatsApp service window has expired; "
                        "use an approved template."
                    )

            elif message_kind != "template":
                raise RecipientRegistryError(
                    "Unsupported WhatsApp message kind."
                )

        return recipient
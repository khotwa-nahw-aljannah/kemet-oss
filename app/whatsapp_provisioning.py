"""Provision the WhatsApp connector account from environment credentials.

The settings screen is the usual way a connector account is created: the
saved access token and phone number id are checked, then
``ProviderCredentials.ensure_account`` writes the account that inbound
webhooks look up and that the outbox uses to send. When the same two values
arrive as environment variables instead, this does the identical work at
startup, so the rest of the WhatsApp path needs no special case.

Nothing here logs or returns the token.
"""

from __future__ import annotations

import logging

from sqlalchemy import text

from app.db import SessionFactory
from app.provider_credentials import ProviderCredentials

logger = logging.getLogger(__name__)


async def provision_from_environment(app_settings) -> str | None:
    """Create the WhatsApp connector account when the environment has the
    token and the phone number id. Returns the account id, or None."""
    token = str(getattr(app_settings, "whatsapp_token", "") or "").strip()
    phone = str(
        getattr(app_settings, "whatsapp_phone_number_id", "") or ""
    ).strip()
    if not token or not phone:
        return None

    async with SessionFactory() as session:
        owner = (
            await session.execute(
                text(
                    "SELECT owner_id FROM public.kemet_connector_accounts "
                    "ORDER BY created_at LIMIT 1"
                )
            )
        ).scalar()
        if owner is None:
            logger.info("whatsapp not provisioned: no owner account yet")
            return None

        credentials = ProviderCredentials(session, app_settings=app_settings)
        saved = await credentials.get_all(owner, "whatsapp")
        if not saved.get("access_token") or not saved.get("phone_number_id"):
            await credentials.save(
                owner,
                "whatsapp",
                {"access_token": token, "phone_number_id": phone},
            )

        account_id = await credentials.ensure_account(
            owner,
            "whatsapp",
            external_account_id=phone,
            display_name=f"WhatsApp {phone}",
        )
        await session.commit()

    logger.info("whatsapp connector account provisioned from environment")
    return str(account_id)

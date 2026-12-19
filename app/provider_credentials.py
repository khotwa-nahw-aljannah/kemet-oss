"""Telegram and WhatsApp credentials saved from the settings screen.

Stored encrypted with the same secret box as the brain key, one row per
field. Nothing here returns a saved secret to the screen: the public view
only says which fields are set (and shows the WhatsApp phone number id,
which is an identifier, not a secret).

Environment values keep working as a fallback, so an existing .env setup
does not break. A value saved in the app wins.
"""

from __future__ import annotations

import json
import secrets
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app import secret_box

FIELDS = {
    "telegram": ("bot_token", "webhook_secret"),
    "whatsapp": ("access_token", "phone_number_id", "app_secret", "verify_token"),
}
PLAIN_FIELDS = {"phone_number_id"}  # identifiers, safe to show back
ENV_FALLBACK = {
    ("telegram", "webhook_secret"): "telegram_webhook_secret",
    ("whatsapp", "app_secret"): "meta_app_secret",
    ("whatsapp", "verify_token"): "meta_verify_token",
}
DEFAULT_GRAPH_VERSION = "v24.0"


class CredentialsError(ValueError):
    pass


def _box(app_settings: Any) -> dict[str, str]:
    return {
        "data_dir": str(getattr(app_settings, "data_dir", "./data")),
        "secret": str(getattr(app_settings, "settings_secret", "")),
    }


class ProviderCredentials:
    def __init__(self, session: AsyncSession, *, app_settings: Any):
        self.session = session
        self.app_settings = app_settings

    async def get_all(self, owner_id: UUID, provider: str) -> dict[str, str]:
        rows = (
            await self.session.execute(
                text(
                    "SELECT field, value_enc FROM public.kemet_provider_credentials "
                    "WHERE owner_id = :o AND provider = :p"
                ),
                {"o": owner_id, "p": provider},
            )
        ).mappings().all()
        out: dict[str, str] = {}
        for row in rows:
            try:
                out[row["field"]] = secret_box.decrypt(
                    row["value_enc"], **_box(self.app_settings)
                )
            except secret_box.SecretBoxError:
                continue
        return out

    async def effective(self, owner_id: UUID, provider: str) -> dict[str, str]:
        """Saved values, with the environment filling the gaps."""
        values = await self.get_all(owner_id, provider)
        for (prov, field), attr in ENV_FALLBACK.items():
            if prov == provider and not values.get(field):
                env = getattr(self.app_settings, attr, None)
                if env:
                    values[field] = str(env)
        return values

    async def save(
        self, owner_id: UUID, provider: str, values: dict[str, str | None]
    ) -> list[str]:
        """Save the non-empty values. Empty or missing fields keep what is saved."""
        if provider not in FIELDS:
            raise CredentialsError("Unknown provider.")
        changed: list[str] = []
        for field, value in values.items():
            if field not in FIELDS[provider]:
                raise CredentialsError(f"Unknown field: {field}")
            value = (value or "").strip()
            if not value:
                continue
            if len(value) > 2000 or any(c in value for c in "\r\n"):
                raise CredentialsError("A value is too long or has a line break.")
            if field == "phone_number_id" and not value.isdigit():
                raise CredentialsError("phone_number_id must be digits only.")
            await self.session.execute(
                text(
                    """
                    INSERT INTO public.kemet_provider_credentials
                        (owner_id, provider, field, value_enc)
                    VALUES (:o, :p, :f, :v)
                    ON CONFLICT (owner_id, provider, field) DO UPDATE
                    SET value_enc = EXCLUDED.value_enc, updated_at = now()
                    """
                ),
                {
                    "o": owner_id,
                    "p": provider,
                    "f": field,
                    "v": secret_box.encrypt(value, **_box(self.app_settings)),
                },
            )
            changed.append(field)
        if provider == "telegram" and "bot_token" in changed:
            current = await self.get_all(owner_id, "telegram")
            if not current.get("webhook_secret"):
                await self.save(
                    owner_id, "telegram", {"webhook_secret": secrets.token_urlsafe(24)}
                )
        return changed

    async def clear(self, owner_id: UUID, provider: str) -> None:
        for table in ("kemet_provider_credentials", "kemet_provider_status"):
            await self.session.execute(
                text(
                    f"DELETE FROM public.{table} WHERE owner_id = :o AND provider = :p"
                ),
                {"o": owner_id, "p": provider},
            )
        await self.session.execute(
            text(
                "UPDATE public.kemet_connector_accounts SET status = 'disabled', "
                "updated_at = NOW() WHERE owner_id = :o AND provider = :p "
                "AND credential_ref LIKE 'db://%'"
            ),
            {"o": owner_id, "p": provider},
        )

    async def public_view(self, owner_id: UUID) -> dict[str, Any]:
        tg = await self.effective(owner_id, "telegram")
        wa = await self.effective(owner_id, "whatsapp")
        return {
            "telegram": {
                "has_bot_token": bool(tg.get("bot_token")),
                "has_webhook_secret": bool(tg.get("webhook_secret")),
            },
            "whatsapp": {
                "has_access_token": bool(wa.get("access_token")),
                "phone_number_id": wa.get("phone_number_id") or "",
                "has_app_secret": bool(wa.get("app_secret")),
                "has_verify_token": bool(wa.get("verify_token")),
            },
        }

    async def record_check(
        self, owner_id: UUID, provider: str, ok: bool, detail: str
    ) -> None:
        await self.session.execute(
            text(
                """
                INSERT INTO public.kemet_provider_status
                    (owner_id, provider, ok, detail, checked_at)
                VALUES (:o, :p, :ok, :d, now())
                ON CONFLICT (owner_id, provider) DO UPDATE
                SET ok = EXCLUDED.ok, detail = EXCLUDED.detail, checked_at = now()
                """
            ),
            {"o": owner_id, "p": provider, "ok": ok, "d": detail[:300]},
        )

    async def ensure_account(
        self,
        owner_id: UUID,
        provider: str,
        *,
        external_account_id: str,
        display_name: str,
    ) -> UUID:
        """Create (or re-point) the connector account that uses saved credentials."""
        ref = f"db://{provider}/{owner_id}"
        row = (
            await self.session.execute(
                text(
                    "SELECT id FROM public.kemet_connector_accounts "
                    "WHERE owner_id = :o AND provider = :p AND credential_ref = :r "
                    "LIMIT 1"
                ),
                {"o": owner_id, "p": provider, "r": ref},
            )
        ).mappings().first()
        if row:
            await self.session.execute(
                text(
                    "UPDATE public.kemet_connector_accounts SET status = 'active', "
                    "external_account_id = :e, display_name = :n, updated_at = NOW() "
                    "WHERE id = :i"
                ),
                {"e": external_account_id, "n": display_name, "i": row["id"]},
            )
            return row["id"]
        account_id = uuid4()
        await self.session.execute(
            text(
                """
                INSERT INTO public.kemet_connector_accounts
                    (id, owner_id, provider, external_account_id, display_name,
                     credential_ref, status, created_at, updated_at)
                VALUES (:i, :o, :p, :e, :n, :r, 'active', NOW(), NOW())
                """
            ),
            {
                "i": account_id,
                "o": owner_id,
                "p": provider,
                "e": external_account_id,
                "n": display_name,
                "r": ref,
            },
        )
        return account_id

    async def candidates(self, provider: str, field: str) -> list[str]:
        """Every saved value of one field, across owners (for webhooks that
        arrive before anyone is identified), plus the environment value."""
        rows = (
            await self.session.execute(
                text(
                    "SELECT value_enc FROM public.kemet_provider_credentials "
                    "WHERE provider = :p AND field = :f"
                ),
                {"p": provider, "f": field},
            )
        ).mappings().all()
        values: list[str] = []
        for row in rows:
            try:
                values.append(
                    secret_box.decrypt(row["value_enc"], **_box(self.app_settings))
                )
            except secret_box.SecretBoxError:
                pass
        attr = ENV_FALLBACK.get((provider, field))
        env = getattr(self.app_settings, attr, None) if attr else None
        if env and env not in values:
            values.append(str(env))
        return values


class ComposedSecretResolver:
    """Resolves db://provider/owner references, else the environment."""

    def __init__(self, session_factory: Any, app_settings: Any):
        from app.adapters.vault import EnvironmentSecretResolver

        self._factory = session_factory
        self._settings = app_settings
        self._env = EnvironmentSecretResolver()

    async def resolve(self, credential_ref: str) -> str:
        from app.adapters.vault import SecretResolutionError

        ref = (credential_ref or "").strip()
        if not ref.startswith("db://"):
            return await self._env.resolve(ref)
        try:
            _, rest = ref.split("db://", 1)
            provider, owner = rest.split("/", 1)
            owner_id = UUID(owner)
        except ValueError as exc:
            raise SecretResolutionError("Invalid credential reference.") from exc
        async with self._factory() as session:
            values = await ProviderCredentials(
                session, app_settings=self._settings
            ).get_all(owner_id, provider)
        if provider == "telegram":
            if not values.get("bot_token"):
                raise SecretResolutionError("Telegram bot token is not saved.")
            return values["bot_token"]
        if provider == "whatsapp":
            if not values.get("access_token") or not values.get("phone_number_id"):
                raise SecretResolutionError("WhatsApp credentials are not saved.")
            return json.dumps(
                {
                    "access_token": values["access_token"],
                    "phone_number_id": values["phone_number_id"],
                    "api_version": DEFAULT_GRAPH_VERSION,
                }
            )
        raise SecretResolutionError("Unknown provider.")

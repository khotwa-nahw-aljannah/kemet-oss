"""Owner settings edited from the app. The API key never leaves here in
clear text except to the brain's own HTTP client."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app import secret_box

# المزوّدون المجانيون المدعومون. الروابط والموديلات متأكدين منها من صفحات
# المزوّدين نفسها (١٤ ديسمبر ٢٠٢٦): جوجل بتقول إن gemini-4-hydrogen على
# الطبقة المجانية، وgemini-4-carbon وgemini-4-neon **مش** على المجانية.
PROVIDERS: dict[str, dict[str, str]] = {
    "gemini": {
        "label": "Gemini (Google AI Studio)",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "model": "gemini-4-hydrogen",
    },
    "groq": {
        "label": "Groq",
        "base_url": "https://api.groq.com/openai/v1",
        "model": "llama-3.3-70b-versatile",
    },
}

DEFAULT_BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_MODEL = "llama-3.3-70b-versatile"


class SettingsError(ValueError):
    pass


def validate_base_url(value: str) -> str:
    value = (value or "").strip().rstrip("/")
    parts = urlsplit(value)
    local = parts.hostname in {"localhost", "127.0.0.1", "::1"}
    if parts.scheme not in {"https", "http"} or not parts.netloc:
        raise SettingsError("Base URL must start with https://")
    if parts.scheme == "http" and not local:
        raise SettingsError("Base URL must use https (http only for localhost).")
    if parts.username or parts.password or parts.query or parts.fragment:
        raise SettingsError("Base URL must not contain credentials or a query.")
    return value


def scrub(message: str, key: str | None) -> str:
    """Remove the key from any text that might be shown or logged."""
    if key and key in message:
        message = message.replace(key, "[key]")
    return message


class SettingsRepository:
    def __init__(self, session: AsyncSession, *, app_settings: Any):
        self.session = session
        self.app_settings = app_settings

    @property
    def _box(self) -> dict[str, str]:
        return {
            "data_dir": str(getattr(self.app_settings, "data_dir", "./data")),
            "secret": str(getattr(self.app_settings, "settings_secret", "")),
        }

    async def _row(self, owner_id: UUID) -> dict[str, Any] | None:
        result = await self.session.execute(
            text(
                "SELECT * FROM public.kemet_user_settings "
                "WHERE owner_id = :owner_id"
            ),
            {"owner_id": owner_id},
        )
        row = result.mappings().first()
        return dict(row) if row else None

    def _decrypt_key(self, row: dict[str, Any] | None) -> str:
        if not row or not row.get("llm_api_key_enc"):
            return ""
        try:
            return secret_box.decrypt(row["llm_api_key_enc"], **self._box)
        except secret_box.SecretBoxError:
            return ""

    async def public_view(self, owner_id: UUID) -> dict[str, Any]:
        """What the screen may see. Never the key."""
        row = await self._row(owner_id)
        stored_key = self._decrypt_key(row)
        env_key = str(getattr(self.app_settings, "llm_api_key", "") or "")
        unreadable = bool(
            row and row.get("llm_api_key_enc") and not stored_key
        )
        return {
            "base_url": (row or {}).get("llm_base_url")
            or str(getattr(self.app_settings, "llm_base_url", "") or "")
            or DEFAULT_BASE_URL,
            "model": (row or {}).get("llm_model")
            or str(getattr(self.app_settings, "llm_model", "") or "")
            or DEFAULT_MODEL,
            "has_key": bool(stored_key or env_key),
            "key_source": "app" if stored_key else ("env" if env_key else None),
            "key_unreadable": unreadable,
        }

    async def save(
        self,
        *,
        owner_id: UUID,
        base_url: str | None = None,
        model: str | None = None,
        api_key: str | None = None,
        clear_key: bool = False,
    ) -> None:
        current = await self._row(owner_id) or {}
        new_url = (
            validate_base_url(base_url)
            if base_url is not None and base_url.strip()
            else current.get("llm_base_url")
        )
        new_model = (
            model.strip()
            if model is not None and model.strip()
            else current.get("llm_model")
        )
        enc = current.get("llm_api_key_enc")
        if clear_key:
            enc = None
        elif api_key is not None and api_key.strip():
            enc = secret_box.encrypt(api_key.strip(), **self._box)

        await self.session.execute(
            text(
                """
                INSERT INTO public.kemet_user_settings
                    (owner_id, llm_base_url, llm_model, llm_api_key_enc)
                VALUES (:owner_id, :url, :model, :enc)
                ON CONFLICT (owner_id) DO UPDATE
                SET llm_base_url = EXCLUDED.llm_base_url,
                    llm_model = EXCLUDED.llm_model,
                    llm_api_key_enc = EXCLUDED.llm_api_key_enc,
                    updated_at = now()
                """
            ),
            {
                "owner_id": owner_id,
                "url": new_url,
                "model": new_model,
                "enc": enc,
            },
        )

    async def effective_llm(self, owner_id: UUID) -> dict[str, str]:
        """Values the brain should use: the app's saved ones, else the env."""
        row = await self._row(owner_id)
        key = self._decrypt_key(row)
        env = self.app_settings
        return {
            "llm_base_url": (row or {}).get("llm_base_url")
            or str(getattr(env, "llm_base_url", "") or ""),
            "llm_model": (row or {}).get("llm_model")
            or str(getattr(env, "llm_model", "") or ""),
            "llm_api_key": key or str(getattr(env, "llm_api_key", "") or ""),
        }

    async def merged_settings(self, owner_id: UUID) -> "_Overlay":
        return _Overlay(self.app_settings, await self.effective_llm(owner_id))


class _Overlay:
    """The app settings with the three LLM fields replaced."""

    def __init__(self, base: Any, overrides: dict[str, str]):
        object.__setattr__(self, "_base", base)
        object.__setattr__(self, "_overrides", overrides)

    def __getattr__(self, name: str) -> Any:
        overrides = object.__getattribute__(self, "_overrides")
        if name in overrides:
            return overrides[name]
        return getattr(object.__getattribute__(self, "_base"), name)

    @property
    def brain_enabled(self) -> bool:
        o = object.__getattribute__(self, "_overrides")
        return bool(
            o["llm_base_url"].strip()
            and o["llm_model"].strip()
            and o["llm_api_key"].strip()
        )

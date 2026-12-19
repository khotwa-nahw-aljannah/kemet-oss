from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from typing import Protocol
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class SecretResolutionError(Exception):
    pass


class VaultError(Exception):
    pass


class VaultItemNotFound(VaultError):
    pass


class SecretProvider(Protocol):
    async def resolve(self, credential_ref: str) -> str:
        ...


class EnvironmentSecretResolver:
    """
    Resolves provider credentials from explicitly named environment variables.

    Accepted reference:
        env://KEMET_SECRET_TELEGRAM_PRIMARY

    Only KEMET_SECRET_* names are accepted. Arbitrary environment variable
    access is rejected.

    This resolver does not decrypt user Vault records. Provider credentials
    must be provisioned by the deployment operator as environment secrets.
    """

    _REFERENCE_PATTERN = re.compile(
        r"^env://(KEMET_SECRET_[A-Z0-9_]{1,100})$"
    )

    async def resolve(self, credential_ref: str) -> str:
        if not isinstance(credential_ref, str):
            raise SecretResolutionError("Invalid credential reference.")

        match = self._REFERENCE_PATTERN.fullmatch(credential_ref.strip())
        if match is None:
            raise SecretResolutionError(
                "Credential reference must use env://KEMET_SECRET_*."
            )

        variable_name = match.group(1)
        value = os.environ.get(variable_name)

        if not value:
            raise SecretResolutionError(
                f"Required provider secret is not configured: {variable_name}"
            )

        return value


# Import this object in the worker composition root:
#
# from app.adapters.vault import secret_resolver
# worker = OutboxWorker(..., secret_resolver=secret_resolver, ...)
secret_resolver = EnvironmentSecretResolver()


class VaultAdapter:
    """
    Owner-scoped persistence for client-encrypted Vault envelopes.

    The server stores ciphertext and cryptographic metadata only.
    It never receives the Vault master password, unwraps the DEK, decrypts
    user values, or returns plaintext secrets.

    Expected table: kemet_vault_items

    Expected columns:
      id UUID PRIMARY KEY
      owner_id UUID NOT NULL
      item_id UUID NOT NULL
      encrypted_envelope JSONB NOT NULL
      revision INTEGER NOT NULL
      created_at TIMESTAMPTZ NOT NULL
      updated_at TIMESTAMPTZ NOT NULL

    The encrypted_envelope is the complete client-generated v2 envelope.
    Its internal cryptographic format is validated by the client and must
    remain compatible with the BUILD264 wrapped-DEK/AAD contract.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def put_envelope(
        self,
        *,
        owner_id: UUID,
        item_id: UUID,
        encrypted_envelope: dict,
        expected_revision: int | None = None,
    ) -> dict:
        self._validate_envelope(encrypted_envelope)

        now = datetime.now(timezone.utc)

        result = await self.session.execute(
            text(
                """
                -- The row id is left to the table default. Using the
                -- client's item id as the primary key would make two owners
                -- that pick the same item id collide on it, so one of them
                -- could never save.
                INSERT INTO kemet_vault_items (
                    owner_id,
                    item_id,
                    encrypted_envelope,
                    revision,
                    created_at,
                    updated_at
                )
                VALUES (
                    :owner_id,
                    :item_id,
                    CAST(:envelope AS jsonb),
                    1,
                    :now,
                    :now
                )
                ON CONFLICT (owner_id, item_id)
                DO UPDATE SET
                    encrypted_envelope = EXCLUDED.encrypted_envelope,
                    revision = kemet_vault_items.revision + 1,
                    updated_at = EXCLUDED.updated_at
                WHERE (
                    CAST(:expected_revision AS bigint) IS NULL
                    OR kemet_vault_items.revision
                        = CAST(:expected_revision AS bigint)
                )
                RETURNING
                    item_id, encrypted_envelope, revision,
                    created_at, updated_at
                """
            ),
            {
                "owner_id": owner_id,
                "item_id": str(item_id),  # kemet_vault_items.item_id is TEXT
                "envelope": _json(encrypted_envelope),
                "now": now,
                "expected_revision": expected_revision,
            },
        )

        row = result.mappings().first()
        if row is None:
            raise VaultError(
                "Vault revision conflict. Reload the encrypted item and retry."
            )

        await self.session.flush()
        return self._serialize(row)

    async def get_envelope(
        self,
        *,
        owner_id: UUID,
        item_id: UUID,
    ) -> dict:
        result = await self.session.execute(
            text(
                """
                SELECT
                    item_id, encrypted_envelope, revision,
                    created_at, updated_at
                FROM kemet_vault_items
                WHERE owner_id = :owner_id
                  AND item_id = :item_id
                """
            ),
            {
                "owner_id": owner_id,
                "item_id": str(item_id),  # kemet_vault_items.item_id is TEXT
            },
        )

        row = result.mappings().first()
        if row is None:
            raise VaultItemNotFound("Vault item was not found.")

        return self._serialize(row)

    async def list_envelopes(
        self,
        *,
        owner_id: UUID,
        limit: int = 100,
    ) -> list[dict]:
        if not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500.")

        result = await self.session.execute(
            text(
                """
                SELECT
                    item_id, encrypted_envelope, revision,
                    created_at, updated_at
                FROM kemet_vault_items
                WHERE owner_id = :owner_id
                ORDER BY updated_at DESC, item_id
                LIMIT :limit
                """
            ),
            {
                "owner_id": owner_id,
                "limit": limit,
            },
        )

        return [
            self._serialize(row)
            for row in result.mappings().all()
        ]

    async def delete_envelope(
        self,
        *,
        owner_id: UUID,
        item_id: UUID,
    ) -> bool:
        result = await self.session.execute(
            text(
                """
                DELETE FROM kemet_vault_items
                WHERE owner_id = :owner_id
                  AND item_id = :item_id
                RETURNING item_id
                """
            ),
            {
                "owner_id": owner_id,
                "item_id": str(item_id),  # kemet_vault_items.item_id is TEXT
            },
        )

        deleted = result.first() is not None
        await self.session.flush()
        return deleted

    @staticmethod
    def _validate_envelope(envelope: dict) -> None:
        if not isinstance(envelope, dict):
            raise ValueError("Encrypted envelope must be a JSON object.")

        # Validate only the outer envelope contract here. Cryptographic
        # verification and decryption remain client-side.
        required = {
            "version",
            "wrapped_dek",
            "wrap_nonce",
            "ciphertext",
            "nonce",
            "kdf",
        }
        missing = required.difference(envelope.keys())
        if missing:
            raise ValueError(
                "Encrypted envelope is missing required fields: "
                + ", ".join(sorted(missing))
            )

        if envelope.get("version") != 2:
            raise ValueError("Unsupported Vault envelope version.")

        for name in (
            "wrapped_dek",
            "wrap_nonce",
            "ciphertext",
            "nonce",
        ):
            value = envelope.get(name)
            if not isinstance(value, str) or not value:
                raise ValueError(f"Invalid encrypted envelope field: {name}")

        if not isinstance(envelope.get("kdf"), dict):
            raise ValueError("Invalid Vault KDF metadata.")

    @staticmethod
    def _serialize(row) -> dict:
        return {
            "item_id": str(row["item_id"]),
            "encrypted_envelope": row["encrypted_envelope"],
            "revision": row["revision"],
            "created_at": row["created_at"].isoformat()
            if row["created_at"] else None,
            "updated_at": row["updated_at"].isoformat()
            if row["updated_at"] else None,
        }


def _json(value: dict) -> str:
    import json
    return json.dumps(
        value,
        ensure_ascii=False,
        separators=(",", ":"),
    )
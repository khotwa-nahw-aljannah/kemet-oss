from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class VaultRepositoryError(Exception):
    pass


class VaultItemNotFound(VaultRepositoryError):
    pass


class VaultRepository:
    """
    Stores encrypted client-side envelopes only.

    This repository never derives keys, decrypts data, or returns
    plaintext secrets.
    """

    REQUIRED_ENVELOPE_FIELDS = {
        "version",
        "wrapped_dek",
        "wrap_nonce",
        "ciphertext",
        "nonce",
        "kdf",
    }

    def __init__(self, session: AsyncSession):
        self.session = session

    @classmethod
    def validate_envelope(cls, envelope: dict[str, Any]) -> None:
        if not isinstance(envelope, dict):
            raise ValueError("Encrypted envelope must be an object.")

        missing = cls.REQUIRED_ENVELOPE_FIELDS - envelope.keys()

        if missing:
            raise ValueError(
                "Encrypted envelope is missing required fields: "
                + ", ".join(sorted(missing))
            )

        if envelope["version"] != 2:
            raise ValueError("Unsupported vault envelope version.")

        for field in (
            "wrapped_dek",
            "wrap_nonce",
            "ciphertext",
            "nonce",
        ):
            value = envelope[field]

            if not isinstance(value, str) or not value:
                raise ValueError(f"{field} must be a non-empty string.")

        kdf = envelope["kdf"]

        if not isinstance(kdf, dict):
            raise ValueError("kdf must be an object.")

        if not isinstance(kdf.get("name"), str):
            raise ValueError("kdf.name is required.")

    @staticmethod
    def _item(row: Any) -> dict[str, Any]:
        return {
            "id": row["id"],
            "owner_id": row["owner_id"],
            "item_id": row["item_id"],
            "encrypted_envelope": row["encrypted_envelope"],
            "revision": row["revision"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    async def create_or_replace(
        self,
        *,
        owner_id: UUID,
        item_id: str,
        encrypted_envelope: dict[str, Any],
        expected_revision: int | None = None,
    ) -> dict[str, Any]:
        normalized_id = item_id.strip()

        if not normalized_id:
            raise ValueError("item_id is required.")

        self.validate_envelope(encrypted_envelope)

        import json

        if expected_revision is None:
            result = await self.session.execute(
                text(
                    """
                    INSERT INTO public.kemet_vault_items (
                        id,
                        owner_id,
                        item_id,
                        encrypted_envelope,
                        revision,
                        created_at,
                        updated_at
                    )
                    VALUES (
                        :id,
                        :owner_id,
                        :item_id,
                        CAST(:envelope AS jsonb),
                        1,
                        NOW(),
                        NOW()
                    )
                    ON CONFLICT (owner_id, item_id)
                    DO NOTHING
                    RETURNING *
                    """
                ),
                {
                    "id": uuid4(),
                    "owner_id": owner_id,
                    "item_id": normalized_id,
                    "envelope": json.dumps(encrypted_envelope),
                },
            )
        else:
            result = await self.session.execute(
                text(
                    """
                    UPDATE public.kemet_vault_items
                    SET
                        encrypted_envelope = CAST(:envelope AS jsonb),
                        revision = revision + 1,
                        updated_at = NOW()
                    WHERE owner_id = :owner_id
                      AND item_id = :item_id
                      AND revision = :expected_revision
                    RETURNING *
                    """
                ),
                {
                    "owner_id": owner_id,
                    "item_id": normalized_id,
                    "expected_revision": expected_revision,
                    "envelope": json.dumps(encrypted_envelope),
                },
            )

        row = result.mappings().first()

        if row is None:
            await self.session.rollback()
            raise VaultRepositoryError(
                "Vault item already exists or revision conflict occurred."
            )

        await self.session.commit()
        return self._item(row)

    async def get(
        self,
        *,
        owner_id: UUID,
        item_id: str,
    ) -> dict[str, Any] | None:
        result = await self.session.execute(
            text(
                """
                SELECT *
                FROM public.kemet_vault_items
                WHERE owner_id = :owner_id
                  AND item_id = :item_id
                LIMIT 1
                """
            ),
            {"owner_id": owner_id, "item_id": item_id},
        )

        row = result.mappings().first()
        return self._item(row) if row else None

    async def list(
        self,
        *,
        owner_id: UUID,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        result = await self.session.execute(
            text(
                """
                SELECT *
                FROM public.kemet_vault_items
                WHERE owner_id = :owner_id
                ORDER BY updated_at DESC, id DESC
                LIMIT :limit OFFSET :offset
                """
            ),
            {
                "owner_id": owner_id,
                "limit": max(1, min(limit, 200)),
                "offset": max(0, offset),
            },
        )

        return [self._item(row) for row in result.mappings().all()]

    async def delete(
        self,
        *,
        owner_id: UUID,
        item_id: str,
        expected_revision: int | None = None,
    ) -> bool:
        if expected_revision is None:
            result = await self.session.execute(
                text(
                    """
                    DELETE FROM public.kemet_vault_items
                    WHERE owner_id = :owner_id
                      AND item_id = :item_id
                    """
                ),
                {"owner_id": owner_id, "item_id": item_id},
            )
        else:
            result = await self.session.execute(
                text(
                    """
                    DELETE FROM public.kemet_vault_items
                    WHERE owner_id = :owner_id
                      AND item_id = :item_id
                      AND revision = :expected_revision
                    """
                ),
                {
                    "owner_id": owner_id,
                    "item_id": item_id,
                    "expected_revision": expected_revision,
                },
            )

        await self.session.commit()
        return bool(result.rowcount)
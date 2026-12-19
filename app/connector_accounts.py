from __future__ import annotations

import re
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class ConnectorAccountError(Exception):
    pass


class ConnectorAccountNotFound(ConnectorAccountError):
    pass


class InvalidConnectorAccount(ConnectorAccountError):
    pass


class ConnectorAccountsRepository:
    """
    Owner-scoped repository for kemet_connector_accounts.

    credential_ref is an opaque deployment-secret reference.
    This repository never reads or decrypts credentials.
    """

    SUPPORTED_PROVIDERS = frozenset({"telegram", "whatsapp"})
    # Must match the CHECK constraint on kemet_connector_accounts.status.
    # A status the table rejects is not a validation error, it is a database
    # failure on insert, so the two lists cannot be allowed to drift.
    SUPPORTED_STATUSES = frozenset({"active", "disabled", "revoked"})

    SECRET_REF_PATTERN = re.compile(
        r"^env://KEMET_SECRET_[A-Z0-9_]{1,100}$"
    )

    def __init__(self, session: AsyncSession):
        self.session = session

    @classmethod
    def _validate_provider(cls, provider: str) -> str:
        value = provider.strip().lower()

        if value not in cls.SUPPORTED_PROVIDERS:
            raise InvalidConnectorAccount(
                "Provider must be telegram or whatsapp."
            )

        return value

    @classmethod
    def _validate_status(cls, status_value: str) -> str:
        value = status_value.strip().lower()

        if value not in cls.SUPPORTED_STATUSES:
            raise InvalidConnectorAccount(
                "Unsupported connector account status."
            )

        return value

    @classmethod
    def _validate_credential_ref(cls, credential_ref: str) -> str:
        value = credential_ref.strip()

        if not cls.SECRET_REF_PATTERN.fullmatch(value):
            raise InvalidConnectorAccount(
                "credential_ref must use an env://KEMET_SECRET_ reference."
            )

        return value

    @staticmethod
    def _row_to_dict(row: Any) -> dict[str, Any]:
        return {
            "id": row["id"],
            "owner_id": row["owner_id"],
            "provider": row["provider"],
            "external_account_id": row["external_account_id"],
            "display_name": row["display_name"],
            "credential_ref": row["credential_ref"],
            "status": row["status"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    async def create(
        self,
        *,
        owner_id: UUID,
        provider: str,
        external_account_id: str,
        display_name: str,
        credential_ref: str,
        status: str = "active",
    ) -> dict[str, Any]:
        normalized_provider = self._validate_provider(provider)
        normalized_status = self._validate_status(status)
        normalized_credential_ref = self._validate_credential_ref(
            credential_ref
        )

        external_id = external_account_id.strip()
        name = display_name.strip()

        if not external_id:
            raise InvalidConnectorAccount(
                "external_account_id is required."
            )

        if not name:
            raise InvalidConnectorAccount("display_name is required.")

        account_id = uuid4()

        result = await self.session.execute(
            text(
                """
                INSERT INTO public.kemet_connector_accounts (
                    id,
                    owner_id,
                    provider,
                    external_account_id,
                    display_name,
                    credential_ref,
                    status,
                    created_at,
                    updated_at
                )
                VALUES (
                    :id,
                    :owner_id,
                    :provider,
                    :external_account_id,
                    :display_name,
                    :credential_ref,
                    :status,
                    NOW(),
                    NOW()
                )
                RETURNING
                    id,
                    owner_id,
                    provider,
                    external_account_id,
                    display_name,
                    credential_ref,
                    status,
                    created_at,
                    updated_at
                """
            ),
            {
                "id": account_id,
                "owner_id": owner_id,
                "provider": normalized_provider,
                "external_account_id": external_id,
                "display_name": name,
                "credential_ref": normalized_credential_ref,
                "status": normalized_status,
            },
        )

        row = result.mappings().one()
        await self.session.commit()

        return self._row_to_dict(row)

    async def get_owned(
        self,
        *,
        owner_id: UUID,
        account_id: UUID,
    ) -> dict[str, Any] | None:
        result = await self.session.execute(
            text(
                """
                SELECT
                    id,
                    owner_id,
                    provider,
                    external_account_id,
                    display_name,
                    credential_ref,
                    status,
                    created_at,
                    updated_at
                FROM public.kemet_connector_accounts
                WHERE id = :account_id
                  AND owner_id = :owner_id
                LIMIT 1
                """
            ),
            {
                "account_id": account_id,
                "owner_id": owner_id,
            },
        )

        row = result.mappings().first()

        return self._row_to_dict(row) if row else None

    async def list_owned(
        self,
        *,
        owner_id: UUID,
        provider: str | None = None,
        status: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 200))
        safe_offset = max(0, int(offset))

        clauses = ["owner_id = :owner_id"]
        parameters: dict[str, Any] = {
            "owner_id": owner_id,
            "limit": safe_limit,
            "offset": safe_offset,
        }

        if provider is not None:
            clauses.append("provider = :provider")
            parameters["provider"] = self._validate_provider(provider)

        if status is not None:
            clauses.append("status = :status")
            parameters["status"] = self._validate_status(status)

        where_clause = " AND ".join(clauses)

        result = await self.session.execute(
            text(
                f"""
                SELECT
                    id,
                    owner_id,
                    provider,
                    external_account_id,
                    display_name,
                    credential_ref,
                    status,
                    created_at,
                    updated_at
                FROM public.kemet_connector_accounts
                WHERE {where_clause}
                ORDER BY created_at DESC, id DESC
                LIMIT :limit
                OFFSET :offset
                """
            ),
            parameters,
        )

        return [
            self._row_to_dict(row)
            for row in result.mappings().all()
        ]

    async def update_status(
        self,
        *,
        owner_id: UUID,
        account_id: UUID,
        status: str,
    ) -> dict[str, Any] | None:
        normalized_status = self._validate_status(status)

        result = await self.session.execute(
            text(
                """
                UPDATE public.kemet_connector_accounts
                SET
                    status = :status,
                    updated_at = NOW()
                WHERE id = :account_id
                  AND owner_id = :owner_id
                RETURNING
                    id,
                    owner_id,
                    provider,
                    external_account_id,
                    display_name,
                    credential_ref,
                    status,
                    created_at,
                    updated_at
                """
            ),
            {
                "owner_id": owner_id,
                "account_id": account_id,
                "status": normalized_status,
            },
        )

        row = result.mappings().first()
        await self.session.commit()

        return self._row_to_dict(row) if row else None

    async def delete_owned(
        self,
        *,
        owner_id: UUID,
        account_id: UUID,
    ) -> bool:
        """
        Delete only an account owned by the caller.

        Foreign-key behavior in 0298 determines whether dependent records
        prevent deletion or are cascaded. No dependent data is manually
        deleted here.
        """
        result = await self.session.execute(
            text(
                """
                DELETE FROM public.kemet_connector_accounts
                WHERE id = :account_id
                  AND owner_id = :owner_id
                """
            ),
            {
                "account_id": account_id,
                "owner_id": owner_id,
            },
        )

        await self.session.commit()
        return bool(result.rowcount)
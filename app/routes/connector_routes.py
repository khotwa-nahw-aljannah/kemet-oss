from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.connector_accounts import (
    ConnectorAccountError,
    ConnectorAccountsRepository,
)
from app.db import get_session
from app.security import get_current_user


router = APIRouter(prefix="/connectors", tags=["connectors"])


class ConnectorCreateRequest(BaseModel):
    provider: str = Field(pattern="^(telegram|whatsapp)$")
    external_account_id: str = Field(min_length=1, max_length=255)
    display_name: str = Field(min_length=1, max_length=120)
    credential_ref: str = Field(
        pattern=r"^env://KEMET_SECRET_[A-Z0-9_]{1,100}$"
    )


class ConnectorStatusRequest(BaseModel):
    status: str = Field(pattern="^(active|disabled|revoked)$")


class RecipientCreateRequest(BaseModel):
    connector_account_id: UUID
    provider_recipient_id: str = Field(min_length=1, max_length=255)
    display_name: str = Field(min_length=1, max_length=120)


class RecipientConsentRequest(BaseModel):
    opted_in: bool


def _connector_public(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(row["id"]),
        "provider": row["provider"],
        "external_account_id": row["external_account_id"],
        "display_name": row["display_name"],
        "status": row["status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_connector(
    body: ConnectorCreateRequest,
    user: Any = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    repository = ConnectorAccountsRepository(session)

    try:
        account = await repository.create(
            owner_id=user.id,
            provider=body.provider,
            external_account_id=body.external_account_id,
            display_name=body.display_name,
            credential_ref=body.credential_ref,
            status="active",
        )
    except ConnectorAccountError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    return {"connector": _connector_public(account)}


@router.get("")
async def list_connectors(
    provider: str | None = Query(default=None),
    account_status: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: Any = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    repository = ConnectorAccountsRepository(session)

    try:
        accounts = await repository.list_owned(
            owner_id=user.id,
            provider=provider,
            status=account_status,
            limit=limit,
            offset=offset,
        )
    except ConnectorAccountError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    return {
        "connectors": [
            _connector_public(account)
            for account in accounts
        ]
    }


@router.get("/{account_id}")
async def get_connector(
    account_id: UUID,
    user: Any = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    account = await ConnectorAccountsRepository(session).get_owned(
        owner_id=user.id,
        account_id=account_id,
    )

    if account is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connector account not found.",
        )

    return {"connector": _connector_public(account)}


@router.patch("/{account_id}/status")
async def update_connector_status(
    account_id: UUID,
    body: ConnectorStatusRequest,
    user: Any = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    repository = ConnectorAccountsRepository(session)

    try:
        account = await repository.update_status(
            owner_id=user.id,
            account_id=account_id,
            status=body.status,
        )
    except ConnectorAccountError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    if account is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connector account not found.",
        )

    return {"connector": _connector_public(account)}


@router.delete("/{account_id}")
async def delete_connector(
    account_id: UUID,
    user: Any = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, bool]:
    deleted = await ConnectorAccountsRepository(session).delete_owned(
        owner_id=user.id,
        account_id=account_id,
    )

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connector account not found.",
        )

    return {"deleted": True}


@router.post(
    "/recipients",
    status_code=status.HTTP_201_CREATED,
)
async def add_recipient(
    body: RecipientCreateRequest,
    user: Any = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    account_result = await session.execute(
        text(
            """
            SELECT id, provider, status
            FROM public.kemet_connector_accounts
            WHERE id = :account_id
              AND owner_id = :owner_id
            LIMIT 1
            """
        ),
        {
            "account_id": body.connector_account_id,
            "owner_id": user.id,
        },
    )

    account = account_result.mappings().first()

    if account is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connector account not found.",
        )

    if account["status"] != "active":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Connector account must be active.",
        )

    result = await session.execute(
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
                gen_random_uuid(),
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
            RETURNING
                id,
                provider,
                provider_recipient_id,
                display_name,
                verified_at,
                revoked_at,
                whatsapp_opt_in_at,
                whatsapp_opt_out_at
            """
        ),
        {
            "owner_id": user.id,
            "connector_account_id": body.connector_account_id,
            "provider": account["provider"],
            "provider_recipient_id": body.provider_recipient_id.strip(),
            "display_name": body.display_name.strip(),
        },
    )

    row = result.mappings().first()
    await session.commit()

    return {
        "recipient": {
            "id": str(row["id"]),
            "provider": row["provider"],
            "provider_recipient_id": row["provider_recipient_id"],
            "display_name": row["display_name"],
            "verified": row["verified_at"] is not None,
            "revoked": row["revoked_at"] is not None,
            "whatsapp_opted_in": (
                row["whatsapp_opt_in_at"] is not None
                and row["whatsapp_opt_out_at"] is None
            ),
        }
    }


@router.post("/recipients/{recipient_id}/verify")
async def verify_recipient(
    recipient_id: UUID,
    user: Any = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """
    Explicitly records that the owner has completed recipient verification.

    This endpoint does not send a verification message and must only be
    exposed to an authenticated account owner.
    """
    result = await session.execute(
        text(
            """
            UPDATE public.kemet_trusted_recipients
            SET verified_at = NOW(),
                revoked_at = NULL,
                updated_at = NOW()
            WHERE id = :recipient_id
              AND owner_id = :owner_id
              AND revoked_at IS NULL
            RETURNING id, provider, provider_recipient_id, verified_at
            """
        ),
        {
            "recipient_id": recipient_id,
            "owner_id": user.id,
        },
    )

    row = result.mappings().first()
    await session.commit()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recipient not found or revoked.",
        )

    return {
        "recipient_id": str(row["id"]),
        "verified": True,
        "verified_at": row["verified_at"],
    }


@router.post("/recipients/{recipient_id}/consent")
async def set_recipient_consent(
    recipient_id: UUID,
    body: RecipientConsentRequest,
    user: Any = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """
    Record an owner's consent state.

    For WhatsApp, this is not proof that the recipient personally opted in.
    The application must retain and verify evidence of the recipient's
    actual consent before sending business-initiated messages.
    """
    result = await session.execute(
        text(
            """
            UPDATE public.kemet_trusted_recipients
            SET
                whatsapp_opt_in_at = CASE
                    WHEN :opted_in THEN NOW()
                    ELSE whatsapp_opt_in_at
                END,
                whatsapp_opt_out_at = CASE
                    WHEN :opted_in THEN NULL
                    ELSE NOW()
                END,
                updated_at = NOW()
            WHERE id = :recipient_id
              AND owner_id = :owner_id
              AND provider = 'whatsapp'
              AND verified_at IS NOT NULL
              AND revoked_at IS NULL
            RETURNING
                id,
                whatsapp_opt_in_at,
                whatsapp_opt_out_at
            """
        ),
        {
            "recipient_id": recipient_id,
            "owner_id": user.id,
            "opted_in": body.opted_in,
        },
    )

    row = result.mappings().first()
    await session.commit()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Verified WhatsApp recipient not found.",
        )

    return {
        "recipient_id": str(row["id"]),
        "whatsapp_opt_in_at": row["whatsapp_opt_in_at"],
        "whatsapp_opt_out_at": row["whatsapp_opt_out_at"],
        "whatsapp_opted_in": (
            row["whatsapp_opt_in_at"] is not None
            and row["whatsapp_opt_out_at"] is None
        ),
    }


@router.post("/recipients/{recipient_id}/revoke")
async def revoke_recipient(
    recipient_id: UUID,
    user: Any = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, bool]:
    result = await session.execute(
        text(
            """
            UPDATE public.kemet_trusted_recipients
            SET
                revoked_at = NOW(),
                whatsapp_opt_out_at = CASE
                    WHEN provider = 'whatsapp' THEN NOW()
                    ELSE whatsapp_opt_out_at
                END,
                updated_at = NOW()
            WHERE id = :recipient_id
              AND owner_id = :owner_id
              AND revoked_at IS NULL
            """
        ),
        {
            "recipient_id": recipient_id,
            "owner_id": user.id,
        },
    )

    await session.commit()

    if not result.rowcount:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recipient not found.",
        )

    return {"revoked": True}
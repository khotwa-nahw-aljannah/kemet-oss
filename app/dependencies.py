from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.security import get_current_user
from app.connector_accounts import ConnectorAccountsRepository


async def get_authenticated_user(
    user: Any = Depends(get_current_user),
) -> Any:
    return user


async def get_owned_connector_account(
    connector_account_id: UUID,
    user: Any = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    repository = ConnectorAccountsRepository(session)

    account = await repository.get_owned(
        owner_id=user.id,
        account_id=connector_account_id,
    )

    if account is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connector account not found.",
        )

    return account


async def get_active_connector_account(
    account: dict[str, Any] = Depends(get_owned_connector_account),
) -> dict[str, Any]:
    if account["status"] != "active":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Connector account is not active.",
        )

    return account
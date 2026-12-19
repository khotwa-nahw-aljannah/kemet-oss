from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.security import get_current_user


router = APIRouter(prefix="/account", tags=["account"])


class AccountProfileUpdate(BaseModel):
    display_name: str = Field(min_length=1, max_length=100)


@router.get("")
async def get_account(
    user: Any = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    result = await session.execute(
        text(
            """
            SELECT id, email, display_name, created_at, updated_at
            FROM public.kemet_users
            WHERE id = :owner_id
            LIMIT 1
            """
        ),
        {"owner_id": user.id},
    )

    row = result.mappings().first()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account not found.",
        )

    return {
        "id": str(row["id"]),
        "email": row["email"],
        "display_name": row["display_name"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


@router.patch("")
async def update_account(
    body: AccountProfileUpdate,
    user: Any = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    display_name = body.display_name.strip()

    if not display_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Display name cannot be empty.",
        )

    result = await session.execute(
        text(
            """
            UPDATE public.kemet_users
            SET display_name = :display_name,
                updated_at = NOW()
            WHERE id = :owner_id
            RETURNING id, email, display_name, created_at, updated_at
            """
        ),
        {
            "owner_id": user.id,
            "display_name": display_name,
        },
    )

    row = result.mappings().first()
    await session.commit()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account not found.",
        )

    return {
        "id": str(row["id"]),
        "email": row["email"],
        "display_name": row["display_name"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }
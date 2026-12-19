"""مسارات صندوق الخزنة: الجهاز بيبعت صندوقه المقفول، وجهاز تاني بياخده.

مفيش مسار هنا بيرجّع نص مقروء: اللي داخل هو اللي خارج، مقفول. الفتح بيحصل
على الجهاز بعبارة الاسترداد (`kemet_ext.localstore`).
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app import vault_sync
from app.db import get_session
from app.security import get_current_user

router = APIRouter(prefix="/api/vault", tags=["vault"])


class BoxPut(BaseModel):
    blob: str = Field(min_length=1)
    generation: int | None = None


def _owner(user: Any) -> Any:
    value = getattr(user, "id", None)
    if value is None:
        raise HTTPException(status_code=401, detail="unauthenticated")
    return value


@router.post("/box")
async def put_box(
    body: BoxPut,
    user: Any = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    try:
        stored = await vault_sync.put_box(
            session, _owner(user), body.blob, generation=body.generation
        )
    except vault_sync.BoxError as exc:
        raise HTTPException(
            status_code=400,
            detail={"error": {"code": "box_rejected", "message": str(exc)}},
        ) from exc
    return {"status": "stored", **stored}


@router.get("/box")
async def get_box(
    user: Any = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    box = await vault_sync.get_box(session, _owner(user))
    if box is None:
        raise HTTPException(
            status_code=404,
            detail={"error": {"code": "no_box", "message": "مفيش صندوق محفوظ"}},
        )
    return box

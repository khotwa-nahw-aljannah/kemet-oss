"""HTTP endpoint for the study table image.

The PNG is saved like any other uploaded image, so the existing
media-draft endpoint can carry it to a conversation and the existing
approval and worker path sends it. Nothing new sends messages.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import _error, _owner_id
from app.config import settings
from app.db import get_session
from app.media import MediaError, MediaStore
from app.security import get_current_user
from app.study_table import StudyTableError, plan_from_payload, render

router = APIRouter(prefix="/api/study-table", tags=["KEMET Study table"])


@router.get("/capabilities")
async def capabilities(user=Depends(get_current_user)):
    try:
        import PIL  # noqa: F401
        from PIL import features

        return {
            "available": True,
            "engine": "Pillow",
            "raqm": bool(features.check("raqm")),
        }
    except Exception:
        return {"available": False, "engine": None, "raqm": False}


@router.post("", status_code=201)
async def create_study_table(
    body: dict[str, Any] = Body(...),
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """Draw the table and keep it as an image ready to be drafted."""
    owner_id = _owner_id(user)

    try:
        plan = plan_from_payload(body)
        png = render(plan)
    except StudyTableError as exc:
        raise _error("invalid_study_table", str(exc), 422)
    except Exception as exc:  # Pillow missing, font missing
        raise _error(
            "study_table_unavailable",
            f"The table could not be drawn ({type(exc).__name__}).",
            503,
        )

    try:
        record = await MediaStore(session, data_dir=settings.data_dir).save(
            owner_id=owner_id,
            kind="image",
            filename=f"study-{plan.day.isoformat()}.png",
            mime_type="image/png",
            data=png,
            source="study_table",
        )
    except MediaError as exc:
        raise _error("invalid_media", str(exc), 422)

    await session.commit()

    return {
        "media_id": str(record["id"]),
        "filename": record["filename"],
        "byte_size": record["byte_size"],
        "kind": "image",
        "day": plan.day.isoformat(),
    }

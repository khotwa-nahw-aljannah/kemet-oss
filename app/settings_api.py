"""Settings screen endpoints: the brain's model endpoint and key.

The key is write-only. GET says whether one is saved, never what it is.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import _error, _owner_id
from app.brain.client import BrainError, ChatMessage, OpenAIChatClient
from app.config import settings
from app.db import get_session
from app.security import get_current_user
from app.settings_repository import (
    DEFAULT_BASE_URL,
    PROVIDERS,
    DEFAULT_MODEL,
    SettingsError,
    SettingsRepository,
    scrub,
    validate_base_url,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/settings", tags=["KEMET Settings"])


class BrainSettingsUpdate(BaseModel):
    provider: str | None = Field(default=None, max_length=20)
    # المزوّد اللي المستخدم عايزه أساسي (من شاشة المزوّدين)
    preferred_provider: str | None = Field(default=None, max_length=40)
    base_url: str | None = Field(default=None, max_length=300)
    model: str | None = Field(default=None, max_length=200)
    # Omitted or empty keeps the saved key.
    api_key: str | None = Field(default=None, max_length=500, repr=False)
    clear_key: bool = False


class BrainTestRequest(BaseModel):
    # Optional: test values before saving them. Empty uses what is saved.
    base_url: str | None = Field(default=None, max_length=300)
    model: str | None = Field(default=None, max_length=200)
    api_key: str | None = Field(default=None, max_length=500, repr=False)


def _provider_for(base_url: str) -> str:
    """اسم المزوّد من رابطه — مفيش عمود زيادة في قاعدة البيانات."""
    wanted = (base_url or "").strip().rstrip("/")
    for key, item in PROVIDERS.items():
        if item["base_url"].strip().rstrip("/") == wanted:
            return key
    return ""


def _view(raw: dict[str, Any]) -> dict[str, Any]:
    from app import model_registry

    return {
        "base_url": raw["base_url"],
        "model": raw["model"],
        "has_key": raw["has_key"],
        "key_source": raw["key_source"],
        "key_unreadable": raw["key_unreadable"],
        "enabled": bool(raw["has_key"] and raw["base_url"] and raw["model"]),
        "defaults": {"base_url": DEFAULT_BASE_URL, "model": DEFAULT_MODEL},
        "provider": _provider_for(raw.get("base_url") or ""),
        # السجل الحقيقي بعشرة مزوّدين — الشاشة بتقرا منه، مش من قايمة مكررة.
        "registry": model_registry.table(),
        "preferred_provider": model_registry.preferred(),
        # الواجهة بتبني منها قايمة الاختيار؛ المفتاح نفسه مش بيتبعت أبدًا.
        "providers": [
            {"key": key, "label": item["label"],
             "base_url": item["base_url"], "model": item["model"]}
            for key, item in PROVIDERS.items()
        ],
    }


@router.get("/brain")
async def read_brain_settings(
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    repo = SettingsRepository(session, app_settings=settings)
    return _view(await repo.public_view(_owner_id(user)))


@router.put("/brain")
async def save_brain_settings(
    body: BrainSettingsUpdate,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)
    if body.preferred_provider is not None:
        from app import model_registry

        if not model_registry.set_preferred(body.preferred_provider):
            raise _error("unknown_provider", "المزوّد ده مش في السجل.", 422)
    repo = SettingsRepository(session, app_settings=settings)
    # اختار مزوّد بس؟ بناخد رابطه وموديله المجاني بدل ما نخترع قيم.
    if body.provider and body.provider in PROVIDERS and not body.base_url:
        body.base_url = PROVIDERS[body.provider]["base_url"]
        if not body.model:
            body.model = PROVIDERS[body.provider]["model"]
    try:
        await repo.save(
            owner_id=owner_id,
            base_url=body.base_url,
            model=body.model,
            api_key=body.api_key,
            clear_key=body.clear_key,
        )
    except SettingsError as exc:
        await session.rollback()
        raise _error("invalid_settings", str(exc), 422)

    await session.commit()
    return _view(await repo.public_view(owner_id))


def _hint(status_code: int | None, message: str) -> str:
    lowered = message.lower()
    if status_code in (401, 403) or "api key" in lowered or "api_key" in lowered:
        return "المفتاح مش مقبول: غلط، منتهي، أو مش مفعّل."
    if status_code == 404 or "model" in lowered:
        return "غالبًا اسم الموديل غلط أو مش متاح على الحساب ده."
    if status_code == 429:
        return "المزوّد قال كتير: الحد المجاني خلص، جرّب بعد شوية."
    if status_code and status_code >= 500:
        return "المشكلة من عند المزوّد، جرّب تاني بعد شوية."
    return "الطلب فشل. راجع رسالة المزوّد."


@router.post("/brain/test")
async def test_brain_settings(
    body: BrainTestRequest | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """One tiny call to the provider. Reports success or its own error."""
    owner_id = _owner_id(user)
    repo = SettingsRepository(session, app_settings=settings)
    effective = await repo.effective_llm(owner_id)

    base_url = (body.base_url if body and body.base_url else "") or effective[
        "llm_base_url"
    ]
    model = (body.model if body and body.model else "") or effective["llm_model"]
    key = (body.api_key if body and body.api_key else "") or effective[
        "llm_api_key"
    ]

    if not key:
        raise _error("no_key", "مفيش مفتاح محفوظ. اكتب المفتاح الأول.", 400)
    if not base_url or not model:
        raise _error("incomplete", "الرابط والموديل مطلوبين.", 400)
    try:
        base_url = validate_base_url(base_url)
    except SettingsError as exc:
        raise _error("invalid_settings", str(exc), 422)

    client = OpenAIChatClient(
        base_url=base_url,
        api_key=key,
        model=model,
        timeout_seconds=15.0,
        max_tokens=5,
        temperature=0.0,
    )

    started = time.monotonic()
    try:
        await client.complete([ChatMessage("user", "ping")])
    except BrainError as exc:
        message = scrub(str(exc), key)
        logger.info("brain key test failed (status %s)", exc.status_code)
        return {
            "ok": False,
            "status_code": exc.status_code,
            "provider_message": message,
            "hint": _hint(exc.status_code, message),
        }

    return {
        "ok": True,
        "latency_ms": int((time.monotonic() - started) * 1000),
        "message": "المفتاح والموديل شغالين.",
    }

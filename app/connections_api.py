"""Settings screen: Telegram and WhatsApp credentials, checks, status.

Saved secrets are write-only (the same pattern as the brain key): GET says
which fields are set, never their values. Each provider has its own check
("جرّب"): getMe for Telegram, a cheap Graph read for WhatsApp.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app import pending_contacts
from app.api import _error, _owner_id
from app.config import settings
from app.db import get_session
from app.provider_credentials import (
    DEFAULT_GRAPH_VERSION,
    CredentialsError,
    ProviderCredentials,
)
from app.security import get_current_user
from app.settings_repository import SettingsRepository, scrub

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["KEMET Connections"])

CHECK_TIMEOUT = 10.0
WORKER_FRESH_SECONDS = 60


def _http() -> httpx.AsyncClient:
    """One place to swap the HTTP client in tests."""
    return httpx.AsyncClient(timeout=CHECK_TIMEOUT, follow_redirects=False)


class TelegramUpdate(BaseModel):
    bot_token: str | None = Field(default=None, max_length=300, repr=False)


class WhatsAppUpdate(BaseModel):
    access_token: str | None = Field(default=None, max_length=1000, repr=False)
    phone_number_id: str | None = Field(default=None, max_length=40)
    app_secret: str | None = Field(default=None, max_length=300, repr=False)
    verify_token: str | None = Field(default=None, max_length=300, repr=False)


class WebhookRequest(BaseModel):
    public_url: str = Field(min_length=8, max_length=300)


# ---------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------


async def check_telegram(token: str) -> dict[str, Any]:
    if not token or ":" not in token:
        return {"ok": False, "hint": "التوكن شكله غلط. لازم يبقى زي 123456:ABC... من BotFather."}
    try:
        async with _http() as client:
            response = await client.get(f"https://api.telegram.org/bot{token}/getMe")
        body = response.json()
    except Exception as exc:
        return {"ok": False, "hint": "مقدرتش أوصل لتليجرام. راجع النت وجرّب تاني.",
                "provider_message": scrub(type(exc).__name__, token)}
    if response.status_code == 401 or not (isinstance(body, dict) and body.get("ok")):
        return {"ok": False, "hint": "تليجرام رفض التوكن: غلط أو اتلغى. اعمله /token جديد من BotFather.",
                "provider_message": scrub(str(body.get("description", ""))[:200], token)
                if isinstance(body, dict) else ""}
    result = body.get("result") or {}
    return {
        "ok": True,
        "bot_id": str(result.get("id", "")),
        "username": result.get("username") or "",
        "message": f"البوت شغال: @{result.get('username', '')}",
    }


async def check_whatsapp(access_token: str, phone_number_id: str) -> dict[str, Any]:
    if not access_token or not phone_number_id:
        return {"ok": False, "hint": "محتاج Access token ورقم Phone number ID."}
    if not phone_number_id.isdigit():
        return {"ok": False, "hint": "Phone number ID لازم أرقام بس."}
    url = (
        f"https://graph.facebook.com/{DEFAULT_GRAPH_VERSION}/{phone_number_id}"
        "?fields=display_phone_number,verified_name"
    )
    try:
        async with _http() as client:
            response = await client.get(
                url, headers={"Authorization": f"Bearer {access_token}"}
            )
        body = response.json()
    except Exception as exc:
        return {"ok": False, "hint": "مقدرتش أوصل لميتا. راجع النت وجرّب تاني.",
                "provider_message": scrub(type(exc).__name__, access_token)}
    if response.status_code >= 400 or not isinstance(body, dict) or "error" in body:
        error = body.get("error", {}) if isinstance(body, dict) else {}
        message = scrub(str(error.get("message", ""))[:200], access_token)
        if response.status_code in (400, 401, 403) or error.get("code") in (190, 10, 200):
            hint = "ميتا رفضت: التوكن منتهي أو غلط، أو الرقم مش تبع الحساب ده."
        else:
            hint = "الطلب فشل. راجع رسالة ميتا."
        return {"ok": False, "hint": hint, "provider_message": message}
    return {
        "ok": True,
        "phone": body.get("display_phone_number") or "",
        "message": "واتساب شغال: " + str(body.get("display_phone_number") or phone_number_id),
    }


async def _run_check(
    creds: ProviderCredentials, owner_id: UUID, provider: str, values: dict[str, str],
    *, record: bool,
) -> dict[str, Any]:
    if provider == "telegram":
        result = await check_telegram(values.get("bot_token", ""))
        if record and result["ok"]:
            await creds.ensure_account(
                owner_id, "telegram",
                external_account_id=result["bot_id"],
                display_name="@" + (result["username"] or "bot"),
            )
    else:
        result = await check_whatsapp(
            values.get("access_token", ""), values.get("phone_number_id", "")
        )
        if record and result["ok"]:
            await creds.ensure_account(
                owner_id, "whatsapp",
                external_account_id=values["phone_number_id"],
                display_name=result.get("phone") or "WhatsApp",
            )
    if record:
        await creds.record_check(
            owner_id, provider, bool(result["ok"]),
            result.get("message") or result.get("hint") or "",
        )
    return result


async def set_telegram_webhook(token: str, secret: str, base: str) -> dict[str, Any]:
    """setWebhook with our secret. Never raises; never echoes the token."""
    try:
        async with _http() as client:
            response = await client.post(
                f"https://api.telegram.org/bot{token}/setWebhook",
                json={
                    "url": base + "/webhooks/telegram",
                    "secret_token": secret,
                    "allowed_updates": ["message", "edited_message"],
                },
            )
        data = response.json()
    except Exception as exc:
        return {"ok": False, "hint": "مقدرتش أوصل لتليجرام.",
                "provider_message": scrub(type(exc).__name__, token)}
    if not (isinstance(data, dict) and data.get("ok")):
        return {"ok": False, "hint": "تليجرام رفض العنوان.",
                "provider_message": scrub(str(data.get("description", ""))[:200], token)
                if isinstance(data, dict) else ""}
    return {"ok": True, "message": "اتربط. ابعت للبوت رسالة وهتظهر في الإعدادات."}


def _public(view: dict[str, Any]) -> dict[str, Any]:
    return {
        **view,
        "suggested_public_url": getattr(settings, "suggested_public_url", "") or "",
        "paths": {"telegram": "/webhooks/telegram", "whatsapp": "/webhooks/whatsapp"},
    }


# ---------------------------------------------------------------------
# Credentials
# ---------------------------------------------------------------------


@router.get("/settings/connections")
async def read_connections(
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)
    creds = ProviderCredentials(session, app_settings=settings)
    return _public(await creds.public_view(owner_id))


@router.put("/settings/telegram")
async def save_telegram(
    body: TelegramUpdate,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)
    creds = ProviderCredentials(session, app_settings=settings)
    try:
        changed = await creds.save(owner_id, "telegram", {"bot_token": body.bot_token})
    except CredentialsError as exc:
        await session.rollback()
        raise _error("invalid_settings", str(exc), 422)
    check = None
    if changed:
        values = await creds.get_all(owner_id, "telegram")
        check = await _run_check(creds, owner_id, "telegram", values, record=True)
        base = getattr(settings, "suggested_public_url", "") or ""
        if check and check.get("ok") and base and values.get("webhook_secret"):
            # The host told us its public address: connect Telegram now,
            # so the owner has one fewer step.
            check["webhook"] = await set_telegram_webhook(
                values["bot_token"], values["webhook_secret"], base
            )
            if check["webhook"]["ok"]:
                check["message"] += " وتليجرام اتربط بالسيرفر."
    await session.commit()
    return {"saved": changed, "check": check, **_public(await creds.public_view(owner_id))}


@router.put("/settings/whatsapp")
async def save_whatsapp(
    body: WhatsAppUpdate,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)
    creds = ProviderCredentials(session, app_settings=settings)
    try:
        changed = await creds.save(owner_id, "whatsapp", body.model_dump())
    except CredentialsError as exc:
        await session.rollback()
        raise _error("invalid_settings", str(exc), 422)
    check = None
    values = await creds.get_all(owner_id, "whatsapp")
    if changed and values.get("access_token") and values.get("phone_number_id"):
        check = await _run_check(creds, owner_id, "whatsapp", values, record=True)
    await session.commit()
    return {"saved": changed, "check": check, **_public(await creds.public_view(owner_id))}


@router.delete("/settings/{provider}")
async def remove_provider(
    provider: str,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    if provider not in ("telegram", "whatsapp"):
        raise _error("not_found", "Unknown provider.", 404)
    owner_id = _owner_id(user)
    creds = ProviderCredentials(session, app_settings=settings)
    await creds.clear(owner_id, provider)
    await session.commit()
    return _public(await creds.public_view(owner_id))


@router.post("/settings/telegram/test")
async def test_telegram(
    body: TelegramUpdate | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)
    creds = ProviderCredentials(session, app_settings=settings)
    typed = (body.bot_token or "").strip() if body else ""
    values = {"bot_token": typed} if typed else await creds.get_all(owner_id, "telegram")
    if not values.get("bot_token"):
        raise _error("no_key", "مفيش توكن محفوظ. اكتب التوكن الأول.", 400)
    result = await _run_check(creds, owner_id, "telegram", values, record=not typed)
    await session.commit()
    return result


@router.post("/settings/whatsapp/test")
async def test_whatsapp(
    body: WhatsAppUpdate | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)
    creds = ProviderCredentials(session, app_settings=settings)
    saved = await creds.get_all(owner_id, "whatsapp")
    typed_token = (body.access_token or "").strip() if body else ""
    typed_id = (body.phone_number_id or "").strip() if body else ""
    values = {
        "access_token": typed_token or saved.get("access_token", ""),
        "phone_number_id": typed_id or saved.get("phone_number_id", ""),
    }
    if not values["access_token"]:
        raise _error("no_key", "مفيش Access token محفوظ. اكتبه الأول.", 400)
    result = await _run_check(
        creds, owner_id, "whatsapp", values, record=not (typed_token or typed_id)
    )
    saved_eff = await creds.effective(owner_id, "whatsapp")
    result["webhook_ready"] = bool(
        saved_eff.get("app_secret") and saved_eff.get("verify_token")
    )
    if not result["webhook_ready"]:
        result["note"] = "ناقص App secret أو Verify token: الرسائل الجاية مش هتتقبل لحد ما تكتبهم."
    await session.commit()
    return result


@router.post("/settings/telegram/webhook")
async def connect_telegram_webhook(
    body: WebhookRequest,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """Tell Telegram where to deliver messages (setWebhook). Needs a public
    https address for this server."""
    owner_id = _owner_id(user)
    creds = ProviderCredentials(session, app_settings=settings)
    values = await creds.get_all(owner_id, "telegram")
    token = values.get("bot_token")
    secret = values.get("webhook_secret")
    if not token or not secret:
        raise _error("no_key", "اكتب توكن البوت الأول.", 400)
    base = body.public_url.strip().rstrip("/")
    if not base.startswith("https://") or " " in base or "?" in base or "#" in base:
        raise _error("invalid_url", "العنوان لازم يبدأ بـ https:// ومن غير علامات زيادة.", 422)
    return await set_telegram_webhook(token, secret, base)


# ---------------------------------------------------------------------
# Status panel
# ---------------------------------------------------------------------


@router.get("/status")
async def read_status(
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)
    creds = ProviderCredentials(session, app_settings=settings)
    view = await creds.public_view(owner_id)

    beat = (
        await session.execute(
            text("SELECT beat_at FROM public.kemet_worker_heartbeat WHERE id = 1")
        )
    ).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    worker_ok = bool(beat and now - beat < timedelta(seconds=WORKER_FRESH_SECONDS))

    llm = await SettingsRepository(session, app_settings=settings).effective_llm(owner_id)
    brain_ok = bool(llm["llm_api_key"] and llm["llm_base_url"] and llm["llm_model"])

    checks = {
        r["provider"]: r
        for r in (
            await session.execute(
                text(
                    "SELECT provider, ok, detail, checked_at "
                    "FROM public.kemet_provider_status WHERE owner_id = :o"
                ),
                {"o": owner_id},
            )
        ).mappings().all()
    }
    tg_has = view["telegram"]["has_bot_token"]
    wa_has = view["whatsapp"]["has_access_token"] and bool(view["whatsapp"]["phone_number_id"])
    tg_ok = bool(tg_has and checks.get("telegram", {}).get("ok"))
    wa_ok = bool(wa_has and checks.get("whatsapp", {}).get("ok"))

    last_inbound = (
        await session.execute(
            text(
                "SELECT max(created_at) FROM public.kemet_inbound_messages "
                "WHERE owner_id = :o"
            ),
            {"o": owner_id},
        )
    ).scalar_one_or_none()
    pending = len(await pending_contacts.list_pending(session, owner_id))

    missing: list[str] = []
    if not worker_ok:
        missing.append("الـ worker واقف: شغّل scripts/run_worker.py (التذكيرات والإرسال بيشتغلوا بيه بس).")
    if not brain_ok:
        missing.append("الذكاء الاصطناعي مقفول: اكتب مفتاح Groq.")
    if not tg_ok and not wa_ok:
        missing.append("مفيش قناة متصلة: اربط تليجرام أو واتساب.")
    if wa_has and not (view["whatsapp"]["has_app_secret"] and view["whatsapp"]["has_verify_token"]):
        missing.append("واتساب: ناقص App secret أو Verify token.")
    if pending:
        missing.append(f"فيه {pending} جهة منتظرة تأكيدك (تحت في الإعدادات).")

    return {
        "worker": {"running": worker_ok,
                   "last_beat": beat.isoformat() if beat else None},
        "brain": {"on": brain_ok},
        "telegram": {"connected": tg_ok, "configured": tg_has,
                     "detail": (checks.get("telegram") or {}).get("detail")},
        "whatsapp": {"connected": wa_ok, "configured": wa_has,
                     "detail": (checks.get("whatsapp") or {}).get("detail")},
        "last_inbound_at": last_inbound.isoformat() if last_inbound else None,
        "pending_contacts": pending,
        "missing": missing,
    }


# ---------------------------------------------------------------------
# Pending contacts
# ---------------------------------------------------------------------


@router.get("/contacts/pending")
async def list_pending_contacts(
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    return {"items": await pending_contacts.list_pending(session, _owner_id(user))}


@router.post("/contacts/pending/{pending_id}/confirm")
async def confirm_pending_contact(
    pending_id: UUID,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    result = await pending_contacts.confirm_pending(session, _owner_id(user), pending_id)
    if result is None:
        raise _error("not_found", "الطلب ده مش موجود.", 404)
    await session.commit()
    return {"ok": True, **result}


@router.delete("/contacts/pending/{pending_id}")
async def dismiss_pending_contact(
    pending_id: UUID,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    if not await pending_contacts.dismiss_pending(session, _owner_id(user), pending_id):
        raise _error("not_found", "الطلب ده مش موجود.", 404)
    await session.commit()
    return {"ok": True}

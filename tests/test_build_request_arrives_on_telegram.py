"""طلب بناء وصل كتحديث تيليجرام حقيقي على الـwebhook: الباني بيتنادى، والملف بيتحوّل مسودة مستند.

١٩ ديسمبر ٢٠٢٦ — طلب الوالد: بدل ما ندور على حساب اختبار تيليجرام، ابعت تحديث
صناعي على الـwebhook نفسه وشوف هل الباني اتنادى وهل sendDocument اتحاول.
"""

from __future__ import annotations

import asyncio
import os
import time
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import app.telegram_webhook as telegram_webhook
from app.adapters.telegram import TelegramAdapter
from app.brain import drafting
from app.config import settings as app_settings
from app.db import get_session
from app.telegram_webhook import router as telegram_router
from tests.test_integration_outbox_flow import identities, seed_connector  # noqa: F401

SECRET = "build-path-secret"
CHAT = 1553990478

GOOD = (
    "<!DOCTYPE html><html><head><meta charset=\"utf-8\"></head><body>"
    "<button onclick=\"go()\">احسب</button>"
    "<script>function go(){document.title='ok'}</script></body></html>"
)


async def _seed(db_session_factory, identities):
    async with db_session_factory() as session:
        await seed_connector(
            session,
            identities,
            provider="telegram",
            provider_recipient_id=str(CHAT),
        )


def _update(update_id: int) -> dict:
    return {
        "update_id": update_id,
        "message": {
            "message_id": update_id,
            "date": int(time.time()),
            "chat": {"id": CHAT, "type": "private"},
            "from": {"id": CHAT, "is_bot": False, "first_name": "Ahmed",
                     "language_code": "ar"},
            "text": "اعملي تطبيق آلة حاسبة",
        },
    }


def _client(db_session_factory) -> TestClient:
    app = FastAPI()

    async def _test_session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _test_session
    app.state.session_factory = db_session_factory
    # الإعدادات الحقيقية مش SimpleNamespace: المعالج بيقرا منها data_dir
    # وghيرها، والنسخة الناقصة بتوقع بـAttributeError يخفي السبب.
    app.state.settings = app_settings
    app.include_router(telegram_router)
    return TestClient(app, raise_server_exceptions=False)


async def _rows(db_session_factory, sql, params=None):
    async with db_session_factory() as session:
        result = await session.execute(text(sql), params or {})
        return [dict(r) for r in result.mappings().all()]


def test_a_build_request_in_a_telegram_update_builds_and_queues_a_document(identities, monkeypatch):
    dsn = os.environ["KEMET_TEST_DATABASE_URL"]
    if dsn.startswith("postgresql://"):
        dsn = dsn.replace("postgresql://", "postgresql+asyncpg://", 1)
    engine = create_async_engine(dsn, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    asyncio.run(_seed(factory, identities))

    monkeypatch.setattr(
        telegram_webhook.settings, "telegram_webhook_secret", SECRET, raising=False
    )
    monkeypatch.setattr(
        app_settings, "data_dir", "/tmp/kemet_test_media", raising=False
    )

    asked = []

    async def fake_complete(self, messages, *, question=None, max_tokens=None,
                            budget_seconds=None):
        asked.append(question)
        return GOOD

    monkeypatch.setattr(drafting.BrainService, "_complete", fake_complete)
    # من غير مفاتيح مزوّدين في بيئة الاختبار الخدمة بتبان مقفولة، والرد
    # بيرجع 503 من غير ما يوصل للباني خالص.
    monkeypatch.setattr(
        drafting.BrainService, "enabled", property(lambda self: True)
    )

    response = _post_build(_client(factory), 910001)
    assert response.status_code == 200, response.text
    # الباني اتنادى فعلًا: السؤال اللي وصل للموديل هو طلب البناء.
    assert any("تطبيق" in str(q or "") for q in asked), asked

    media = asyncio.run(_rows(
        factory,
        "SELECT id, filename, mime_type FROM public.kemet_media_files "
        "WHERE owner_id = :o ORDER BY created_at DESC LIMIT 1",
        {"o": identities["owner_id"]},
    ))
    assert media and media[0]["mime_type"] == "text/html", media

    outbox = asyncio.run(_rows(
        factory,
        "SELECT id, provider, message_kind, status, payload FROM public.kemet_connector_outbox "
        "WHERE provider = 'telegram' ORDER BY created_at DESC LIMIT 5",
    ))
    assert outbox, "no telegram draft was queued for the built file"
    documents = [row for row in outbox if row["message_kind"] == "document"]
    assert documents, [row["message_kind"] for row in outbox]
    payload = documents[0]["payload"]
    payload = payload if isinstance(payload, dict) else __import__("json").loads(payload)
    assert str(payload.get("media_id")) == str(media[0]["id"]), payload

    asyncio.run(engine.dispose())


def _post_build(client, update_id):
    return client.post(
        "/webhooks/telegram",
        json=_update(update_id),
        headers={"X-Telegram-Bot-Api-Secret-Token": SECRET},
    )


class _Response:
    status_code = 200
    content = b"{}"

    def json(self):
        return {"ok": True, "result": {"message_id": 1}}


class _Client:
    """عميل وهمي بيسجّل العنوان اللي اتبعت، بدل ما يكلم تيليجرام فعلًا."""

    def __init__(self):
        self.urls = []
        self.kwargs = []

    async def post(self, url, data=None, files=None, json=None):
        self.urls.append(url)
        self.kwargs.append({"data": data, "files": files, "json": json})
        return _Response()


async def test_the_document_draft_is_sent_as_send_document():
    client = _Client()
    adapter = TelegramAdapter(credential="123456:TESTTOKEN", client=client)

    await adapter.send_media(
        recipient_id=str(CHAT),
        kind="document",
        data=GOOD.encode("utf-8"),
        filename="app.html",
        mime_type="text/html",
        caption="ده التطبيق.",
    )

    assert client.urls, "nothing was sent to telegram"
    assert client.urls[0].endswith("/sendDocument"), client.urls[0]
    assert client.kwargs[0]["files"], "sendDocument without the file part"

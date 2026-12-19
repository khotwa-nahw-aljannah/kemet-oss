"""«ارسملي» في شات التطبيق: صورة مرسومة، مش «ملقيتش مصدر واضح».

١٨ ديسمبر ٢٠٢٦ — قياس حي على d54202b: الطلب رجع «دورت وملقيتش مصدر واضح
للسؤال ده» في ٢.٥ ثانية، مع إن مسار الرسم كان شغّال على قنوات تانية.
"""

import uuid
from types import SimpleNamespace

import pytest
from sqlalchemy import text

from app import image_gen
from app.brain.drafting import BrainService


class _Settings:
    data_dir = "/tmp"
    embed_worker = False
    worker_poll_seconds = 1
    image_gen = "on"


@pytest.fixture()
def brain(db_session, tmp_path):
    settings = _Settings()
    settings.data_dir = str(tmp_path)
    return BrainService(db_session, settings=settings)


def _png() -> bytes:
    import io

    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (64, 64), "white").save(buffer, format="PNG")
    return buffer.getvalue()


async def test_a_drawing_request_is_drawn_not_searched(db_session, brain, monkeypatch):
    async def _drawn(text, *, settings=None, client=None):
        spec = SimpleNamespace(caption_ar="مسجد أبيض صغير.", prompt_en="a small white mosque")
        return SimpleNamespace(data=_png(), mime_type="image/png",
                               provider="workers_ai", width=768, height=768), spec

    monkeypatch.setattr(image_gen, "generate_for_text", _drawn)
    owner = uuid.uuid4()
    conversation = uuid.uuid4()
    await db_session.execute(text(
        "INSERT INTO kemet_users (id) VALUES (:id)"), {"id": owner})
    await db_session.execute(text(
        "INSERT INTO kemet_app_conversations (id, owner_id, title) VALUES (:c, :o, 'رسم')"),
        {"c": conversation, "o": owner})
    await db_session.commit()

    result = await brain._image_answer_in_app(
        owner_id=owner, conversation_id=conversation,
        inbound_text="ارسملي صورة مسجد صغير أبيض")

    assert result is not None and result["status"] == "image_answer"
    assert result["media_id"]
    assert "مسجد" in result["reply"]
    row = (await db_session.execute(text(
        "SELECT body, status, delivery_note FROM kemet_app_messages "
        "WHERE conversation_id = :c AND direction = 'outbound'"),
        {"c": conversation})).mappings().first()
    assert row["status"] == "approved"
    assert row["delivery_note"]["kind"] == "image"
    assert row["delivery_note"]["media_id"] == result["media_id"]


async def test_a_plain_question_is_not_drawn(brain, monkeypatch):
    called = []

    async def _drawn(*args, **kwargs):
        called.append(1)
        raise AssertionError("مايصحش نرسم على سؤال عادي")

    monkeypatch.setattr(image_gen, "generate_for_text", _drawn)

    assert await brain._image_answer_in_app(
        owner_id=uuid.uuid4(), conversation_id=uuid.uuid4(),
        inbound_text="اشرحلي قانون أوم") is None
    assert not called


async def test_the_conversation_list_says_it_is_an_image(db_session, brain, monkeypatch):
    """المعاينة في القائمة كانت «لا توجد رسالة نصية» لصورة من غير نص."""
    from fastapi import FastAPI
    from httpx import ASGITransport, AsyncClient

    from app.api import router as api_router
    from app.db import get_session
    from app.security import get_current_user

    async def _drawn(text, *, settings=None, client=None):
        spec = SimpleNamespace(caption_ar="مسجد أبيض.", prompt_en="a mosque")
        return SimpleNamespace(data=_png(), mime_type="image/png",
                               provider="workers_ai", width=768, height=768), spec

    monkeypatch.setattr(image_gen, "generate_for_text", _drawn)
    owner = uuid.uuid4()
    conversation = uuid.uuid4()
    await db_session.execute(text("INSERT INTO kemet_users (id) VALUES (:id)"),
                             {"id": owner})
    await db_session.execute(text(
        "INSERT INTO kemet_app_conversations (id, owner_id, title) VALUES (:c, :o, 'رسم')"),
        {"c": conversation, "o": owner})
    await db_session.commit()
    await brain._image_answer_in_app(owner_id=owner, conversation_id=conversation,
                                     inbound_text="ارسملي صورة مسجد")

    app = FastAPI()
    app.include_router(api_router)

    async def _session():
        yield db_session

    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner))
    app.dependency_overrides[get_session] = _session

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/app-conversations")

    items = response.json()["items"]
    assert response.status_code == 200
    assert items and items[0]["last_message"]["kind"] == "image"
    assert items[0]["last_message"]["text"]

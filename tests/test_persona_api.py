"""أسلوب الرد عبر الـAPI: قراءة، حفظ، ورفض القيمة الغلط.

الإعداد ده اللي بيوصل للبرومبت، فلو الـAPI بيقبل قيمة مش موجودة أو بيحفظ
حاجة غير اللي المستخدم اختارها، الأسلوب في الشات بيبقى كلام في الهوا.
"""

import uuid
from types import SimpleNamespace

import pytest_asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api import router as api_router
from app.db import get_session
from app.security import get_current_user

OWNER = uuid.uuid4()


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session


async def _seed_user(session, owner=OWNER):
    await session.execute(
        text("INSERT INTO kemet_users (id, email) VALUES (:i, :e)"
             " ON CONFLICT (id) DO NOTHING"),
        {"i": owner, "e": "api-%s@example.com" % str(owner)[:8]})
    await session.commit()


def make_client(factory, owner=OWNER):
    app = FastAPI()
    app.include_router(api_router)

    async def _session():
        async with factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner))
    return TestClient(app, raise_server_exceptions=False)


async def test_default_style_is_offered_with_its_options(db_session, db_session_factory):
    await _seed_user(db_session)
    client = make_client(db_session_factory)

    response = client.get("/api/persona")

    assert response.status_code == 200
    body = response.json()
    assert body["style"] == "kemet"
    assert [item["key"] for item in body["styles"]] == ["kemet", "brief", "teacher"]
    assert all(item["label"] for item in body["styles"])


async def test_chosen_style_is_saved_and_read_back(db_session, db_session_factory):
    await _seed_user(db_session)
    client = make_client(db_session_factory)

    saved = client.post("/api/persona", json={"style": "teacher"})

    assert saved.status_code == 200
    assert saved.json()["style"] == "teacher"
    assert client.get("/api/persona").json()["style"] == "teacher"


async def test_unknown_style_is_refused_in_arabic(db_session, db_session_factory):
    await _seed_user(db_session)
    client = make_client(db_session_factory)

    response = client.post("/api/persona", json={"style": "chatty"})

    assert response.status_code == 400
    assert "أسلوب" in response.json()["detail"]
    assert client.get("/api/persona").json()["style"] == "kemet"


async def test_style_survives_a_theme_change(db_session, db_session_factory):
    await _seed_user(db_session)
    client = make_client(db_session_factory)

    client.post("/api/persona", json={"style": "brief"})
    client.post("/api/appearance", json={"palette": "nile", "mode": "light"})

    assert client.get("/api/persona").json()["style"] == "brief"

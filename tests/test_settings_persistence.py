"""إعدادات الشخص في Postgres: الثيم واللغة والأسلوب بيفضلوا بعد أي deploy.

الملف على القرص كان بيتمسح مع كل deploy، فالاختيار كان بيرجع للافتراضي.
القاعدة الجديدة: Postgres هو المصدر، والملف fallback أخير معلَّم في اللوج.
"""

import uuid
from types import SimpleNamespace

import pytest
import pytest_asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

import app.api as api_module
from app import person_settings as people
from app.api import router as api_router
from app.db import get_session
from app.security import get_current_user
from kemet_ext.settings import SettingsError

OWNER = uuid.uuid4()


def _identities(owner):
    return {"owner_id": owner, "account_id": uuid.uuid4(),
            "recipient_id": uuid.uuid4(), "outbox_id": uuid.uuid4()}


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session


async def _seed_user(session, owner=OWNER):
    await session.execute(
        text("INSERT INTO kemet_users (id, email) VALUES (:i, :e)"
             " ON CONFLICT (id) DO NOTHING"),
        {"i": owner, "e": "pg-%s@example.com" % str(owner)[:8]})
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


async def test_the_defaults_come_back_when_there_is_no_row(db_session):
    await _seed_user(db_session, uuid.uuid4())
    other = uuid.uuid4()
    await _seed_user(db_session, other)

    choice = await people.load(db_session, other)

    assert choice.style == "kemet"
    assert choice.palette


async def test_a_style_is_written_to_the_database_and_read_back(db_session):
    await _seed_user(db_session)
    await people.set_style(db_session, OWNER, "teacher")
    await db_session.commit()

    stored = (await db_session.execute(text(
        "SELECT style FROM public.kemet_person_settings WHERE owner_id = :o"),
        {"o": str(OWNER)})).scalar()
    assert stored == "teacher"
    assert (await people.load(db_session, OWNER)).style == "teacher"


async def test_a_theme_change_does_not_erase_the_style(db_session):
    await _seed_user(db_session)
    await people.set_style(db_session, OWNER, "brief")
    await people.set_appearance(db_session, OWNER, palette="nile", mode="light")
    await db_session.commit()

    choice = await people.load(db_session, OWNER)
    assert choice.style == "brief"
    assert choice.palette == "nile"


async def test_an_unknown_style_is_refused(db_session):
    await _seed_user(db_session)
    with pytest.raises(SettingsError):
        await people.set_style(db_session, OWNER, "chatty")


async def test_the_api_writes_to_postgres_not_a_file(db_session, db_session_factory):
    await _seed_user(db_session)
    client = make_client(db_session_factory)

    saved = client.post("/api/persona", json={"style": "teacher"})
    assert saved.status_code == 200
    assert client.get("/api/persona").json()["style"] == "teacher"

    row = (await db_session.execute(text(
        "SELECT style FROM public.kemet_person_settings WHERE owner_id = :o"),
        {"o": str(OWNER)})).scalar()
    assert row == "teacher"


async def test_the_disk_is_only_a_labelled_fallback(db_session, monkeypatch, caplog):
    async def boom(session, owner_id):
        raise RuntimeError("database down")

    monkeypatch.setattr(people, "load", boom)
    disk = SimpleNamespace(get=lambda owner: SimpleNamespace(
        language="ar", palette="nile", mode="dark", pinned=False,
        last_language="", style="teacher"))
    monkeypatch.setattr(people, "_disk_fallback", lambda: disk)

    with caplog.at_level("WARNING"):
        choice = await people.load_with_fallback(db_session, OWNER)

    assert choice.style == "teacher"
    assert any("القرص" in record.getMessage() for record in caplog.records)

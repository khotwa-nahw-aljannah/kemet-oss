"""The brain's HTTP surface: status, memory search, and on-demand drafts.

The status endpoint is how the app shows that drafting is off, so a missing
key is visible instead of looking like a dead inbox.
"""

import uuid
from types import SimpleNamespace

import pytest
import pytest_asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app.api as api_module
from app.api import router as api_router
from app.db import get_session
from app.memory_repository import MemoryRepository
from app.security import get_current_user

from tests.test_integration_outbox_flow import seed_connector



@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session


@pytest.fixture
def identities():
    return {
        "owner_id": uuid.uuid4(),
        "account_id": uuid.uuid4(),
        "recipient_id": uuid.uuid4(),
        "outbox_id": uuid.uuid4(),
    }


@pytest.fixture
def client(db_session_factory, identities):
    app = FastAPI()
    app.include_router(api_router)

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=identities["owner_id"],
        user_id=identities["owner_id"],
    )
    return TestClient(app, raise_server_exceptions=False)


def settings_stub(*, enabled, model="", base_url="", extraction=True):
    return SimpleNamespace(
        brain_enabled=enabled,
        llm_model=model,
        llm_base_url=base_url,
        llm_extract_memory=extraction,
        brain_history_turns=8,
        brain_memory_items=8,
    )


def test_brain_status_says_off_without_a_key(monkeypatch, client):
    monkeypatch.setattr(
        api_module,
        "settings",
        settings_stub(enabled=False),
    )

    response = client.get("/api/brain/status")

    assert response.status_code == 200
    body = response.json()
    assert body["enabled"] is False
    assert body["model"] is None
    assert "مقفولة" in body["note"]


def test_brain_status_shows_host_but_never_the_key(monkeypatch, client):
    monkeypatch.setattr(
        api_module,
        "settings",
        settings_stub(
            enabled=True,
            model="llama-3.3-70b-versatile",
            base_url="https://api.groq.com/openai/v1",
        ),
    )

    response = client.get("/api/brain/status")

    body = response.json()
    assert body["enabled"] is True
    assert body["model"] == "llama-3.3-70b-versatile"
    assert body["base_url"] == "https://api.groq.com"
    assert "api_key" not in response.text


async def test_memory_search_endpoint_is_owner_scoped(
    db_session,
    identities,
    client,
):
    await seed_connector(db_session, identities)
    await db_session.commit()
    await MemoryRepository(db_session).create(
        owner_id=identities["owner_id"],
        memory_type="fact",
        content="أحمد بيحب يذاكر بالليل",
    )

    response = client.get("/api/memory", params={"q": "يذاكر"})

    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 1
    assert "يذاكر" in body["items"][0]["content"]


async def test_draft_endpoint_returns_a_draft(
    db_session,
    identities,
    client,
    monkeypatch,
):
    await seed_connector(db_session, identities)

    class FakeBrain:
        def __init__(self, *args, **kwargs):
            pass

        async def draft_for_conversation(self, **kwargs):
            assert kwargs["provider"] == "whatsapp"
            return {
                "status": "drafted",
                "outbox_id": "outbox-1",
                "reply": "تمام، هبعتلك حالاً.",
                "payload_digest": "d" * 64,
            }

    monkeypatch.setattr(api_module, "BrainService", FakeBrain)

    response = client.post(
        f"/api/conversations/{identities['recipient_id']}/draft",
        json={"instruction": "رد قصير"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "drafted"
    assert body["text"] == "تمام، هبعتلك حالاً."


async def test_draft_endpoint_reports_a_disabled_brain(
    db_session,
    identities,
    client,
    monkeypatch,
):
    await seed_connector(db_session, identities)

    class FakeBrain:
        def __init__(self, *args, **kwargs):
            pass

        async def draft_for_conversation(self, **kwargs):
            return {"status": "disabled"}

    monkeypatch.setattr(api_module, "BrainService", FakeBrain)

    response = client.post(
        f"/api/conversations/{identities['recipient_id']}/draft",
        json={},
    )

    assert response.status_code == 503
    assert response.json()["detail"]["error"]["code"] == "brain_disabled"


async def test_draft_endpoint_404s_for_an_unknown_conversation(client):
    response = client.post(
        f"/api/conversations/{uuid.uuid4()}/draft",
        json={},
    )

    assert response.status_code == 404

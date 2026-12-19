"""Settings screen: encrypted key storage, write-only API, live pickup."""

import uuid
from types import SimpleNamespace

import pytest
import pytest_asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import secret_box
from app import settings_api
from app.brain import drafting as drafting_module
from app.brain.client import BrainError
from app.brain.drafting import BrainService
from app.db import get_session
from app.security import get_current_user
from app.settings_repository import SettingsRepository

from tests.test_integration_outbox_flow import seed_connector

SECRET_KEY = "gsk_SUPER_SECRET_value_12345"


def test_secret_box_round_trip_and_nothing_readable(tmp_path):
    token = secret_box.encrypt(SECRET_KEY, data_dir=str(tmp_path))
    assert SECRET_KEY not in token
    assert token.startswith("v1.")
    assert secret_box.decrypt(token, data_dir=str(tmp_path)) == SECRET_KEY
    # Two encryptions of the same value differ (random nonce).
    assert token != secret_box.encrypt(SECRET_KEY, data_dir=str(tmp_path))
    key_file = tmp_path / "settings.key"
    assert key_file.exists() and (key_file.stat().st_mode & 0o077) == 0


def test_secret_box_rejects_tampering_and_wrong_key(tmp_path):
    token = secret_box.encrypt(SECRET_KEY, data_dir=str(tmp_path))
    flipped = token[:-3] + ("AAA" if token[-3:] != "AAA" else "BBB")
    with pytest.raises(secret_box.SecretBoxError):
        secret_box.decrypt(flipped, data_dir=str(tmp_path))

    other = tmp_path / "other"
    with pytest.raises(secret_box.SecretBoxError) as info:
        secret_box.decrypt(token, data_dir=str(other))
    assert SECRET_KEY not in str(info.value)


def test_configured_secret_overrides_the_key_file(tmp_path):
    token = secret_box.encrypt(SECRET_KEY, data_dir=str(tmp_path), secret="abc")
    assert not (tmp_path / "settings.key").exists()
    assert secret_box.decrypt(token, data_dir="/nonexistent", secret="abc") == SECRET_KEY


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
def env_settings(tmp_path):
    return SimpleNamespace(
        llm_base_url="",
        llm_model="",
        llm_api_key="",
        data_dir=str(tmp_path),
        settings_secret="",
        llm_timeout_seconds=5.0,
        llm_max_tokens=100,
        llm_temperature=0.2,
        llm_extract_memory=False,
        brain_history_turns=8,
        brain_memory_items=8,
    )


@pytest.fixture
def client(db_session_factory, identities, env_settings, monkeypatch):
    monkeypatch.setattr(settings_api, "settings", env_settings)
    app = FastAPI()
    app.include_router(settings_api.router)

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=identities["owner_id"], user_id=identities["owner_id"]
    )
    return TestClient(app, raise_server_exceptions=False)


async def make_owner(session, identities):
    await seed_connector(session, identities)
    await session.commit()


async def test_defaults_then_save_then_key_is_never_returned(
    db_session, identities, client
):
    await make_owner(db_session, identities)

    first = client.get("/api/settings/brain").json()
    assert first["has_key"] is False
    assert first["base_url"].startswith("https://api.groq.com")
    assert first["model"] == "llama-3.3-70b-versatile"

    saved = client.put(
        "/api/settings/brain",
        json={
            "base_url": "https://api.groq.com/openai/v1",
            "model": "llama-3.3-70b-versatile",
            "api_key": SECRET_KEY,
        },
    )
    assert saved.status_code == 200
    assert SECRET_KEY not in saved.text
    assert saved.json()["has_key"] is True
    assert saved.json()["key_source"] == "app"
    assert saved.json()["enabled"] is True

    again = client.get("/api/settings/brain")
    assert SECRET_KEY not in again.text
    assert "api_key" not in again.json()

    row = (
        await db_session.execute(
            text("SELECT llm_api_key_enc FROM kemet_user_settings")
        )
    ).scalar_one()
    assert SECRET_KEY not in row

    # Saving other fields without a key keeps the key.
    client.put("/api/settings/brain", json={"model": "other-model"})
    kept = client.get("/api/settings/brain").json()
    assert kept["has_key"] is True and kept["model"] == "other-model"

    cleared = client.put("/api/settings/brain", json={"clear_key": True}).json()
    assert cleared["has_key"] is False


async def test_bad_urls_are_rejected(db_session, identities, client):
    await make_owner(db_session, identities)
    for url in ("ftp://x.com", "http://evil.example.com/v1", "https://u:p@x.com"):
        response = client.put("/api/settings/brain", json={"base_url": url})
        assert response.status_code == 422, url


async def test_key_test_reports_success_and_provider_errors_without_the_key(
    db_session, identities, client, monkeypatch
):
    await make_owner(db_session, identities)
    client.put(
        "/api/settings/brain",
        json={
            "base_url": "https://api.groq.com/openai/v1",
            "model": "m",
            "api_key": SECRET_KEY,
        },
    )

    outcomes = []

    class FakeClient:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        async def complete(self, messages):
            outcome = outcomes.pop(0)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

    monkeypatch.setattr(settings_api, "OpenAIChatClient", FakeClient)

    outcomes.append("pong")
    ok = client.post("/api/settings/brain/test").json()
    assert ok["ok"] is True

    outcomes.append(
        BrainError(
            f"The model endpoint refused the request: invalid key {SECRET_KEY}",
            status_code=401,
        )
    )
    bad_key = client.post("/api/settings/brain/test")
    assert SECRET_KEY not in bad_key.text
    body = bad_key.json()
    assert body["ok"] is False and body["status_code"] == 401
    assert "المفتاح" in body["hint"]

    outcomes.append(
        BrainError("model `nope` does not exist", status_code=404)
    )
    bad_model = client.post("/api/settings/brain/test").json()
    assert "الموديل" in bad_model["hint"]


async def test_key_test_without_a_key_is_a_clear_400(
    db_session, identities, client
):
    await make_owner(db_session, identities)
    response = client.post("/api/settings/brain/test")
    assert response.status_code == 400


async def test_brain_uses_the_saved_key_without_a_restart(
    db_session, identities, env_settings, monkeypatch
):
    await make_owner(db_session, identities)
    await SettingsRepository(db_session, app_settings=env_settings).save(
        owner_id=identities["owner_id"],
        base_url="https://api.groq.com/openai/v1",
        model="saved-model",
        api_key=SECRET_KEY,
    )
    await db_session.commit()

    seen = {}

    class FakeClient:
        def __init__(self, **kwargs):
            seen.update(kwargs)

        async def complete(self, messages):
            return "تمام"

    monkeypatch.setattr(drafting_module, "OpenAIChatClient", FakeClient)

    service = BrainService(db_session, settings=env_settings)
    result = await service.draft_for_inbound(
        account={
            "id": identities["account_id"],
            "owner_id": identities["owner_id"],
        },
        recipient_id=identities["recipient_id"],
        inbound_text="عايز أعرف ميعاد المذاكرة بكرة",
        provider_message_id="wamid.SETTINGS1",
    )

    assert result["status"] == "drafted"
    assert seen["api_key"] == SECRET_KEY
    assert seen["model"] == "saved-model"


async def test_unreadable_saved_key_counts_as_not_set(
    db_session, identities, env_settings, client
):
    await make_owner(db_session, identities)
    await db_session.execute(
        text(
            "INSERT INTO kemet_user_settings (owner_id, llm_api_key_enc) "
            "VALUES (:o, 'v1.AAAA')"
        ),
        {"o": identities["owner_id"]},
    )
    await db_session.commit()

    view = client.get("/api/settings/brain").json()
    assert view["has_key"] is False
    assert view["key_unreadable"] is True


# ---- اختيار المزوّد (١٤ ديسمبر) -------------------------------------------
async def test_the_screen_offers_the_two_free_providers(db_session, identities, client):
    await make_owner(db_session, identities)
    view = client.get("/api/settings/brain").json()
    keys = [item["key"] for item in view["providers"]]
    assert keys == ["gemini", "groq"]
    gemini = next(item for item in view["providers"] if item["key"] == "gemini")
    assert gemini["base_url"].endswith("/v1beta/openai/")
    assert gemini["model"] == "gemini-4-hydrogen"


async def test_choosing_a_provider_fills_its_url_and_model(db_session, identities, client):
    await make_owner(db_session, identities)
    client.put("/api/settings/brain", json={"provider": "gemini", "api_key": "test-key"})
    view = client.get("/api/settings/brain").json()
    assert view["provider"] == "gemini"
    assert "generativelanguage.googleapis.com" in view["base_url"]
    assert view["model"] == "gemini-4-hydrogen"
    assert view["has_key"] is True
    assert "api_key" not in view          # المفتاح عمره ما بيرجع


async def test_the_key_never_appears_in_the_response_after_saving(db_session, identities, client):
    await make_owner(db_session, identities)
    secret = "sk-should-never-come-back-123"
    client.put("/api/settings/brain", json={"provider": "groq", "api_key": secret})
    body = client.get("/api/settings/brain").text
    assert secret not in body


async def test_settings_view_lists_the_real_registry(db_session, identities, client):
    """الشاشة بتقرا من السجل نفسه: عشرة مزوّدين، وواحد منهم أساسي."""
    await make_owner(db_session, identities)

    from app import model_registry

    data = client.get("/api/settings/brain").json()

    registry = data["registry"]
    # العدد من السجل نفسه مش رقم مكتوب بالإيد: السجل كبر من ١٠ لـ١٤،
    # والاختبار كان لسه بيقول ١٠ فيفشل والشاشة سليمة. (١٩ ديسمبر ٢٠٢٦)
    expected = len(model_registry.ENTRIES)
    assert len(registry) == expected
    assert [row["rank"] for row in registry] == list(range(1, expected + 1))
    assert sum(1 for row in registry if row["primary"]) == 1
    assert all(row["status"] for row in registry)
    # نفس مفاتيح السجل مش قايمة مكررة
    assert {row["key"] for row in registry} == {entry.key for entry in model_registry.ENTRIES}


async def test_choosing_a_primary_provider_is_saved_and_refuses_unknown(
    db_session, identities, client
):
    from app import model_registry

    await make_owner(db_session, identities)
    try:
        saved = client.put("/api/settings/brain",
                           json={"preferred_provider": "gemini"})
        assert saved.status_code == 200
        assert saved.json()["preferred_provider"] == "gemini"

        # بلا مفتاح جيميناي مش متاح، فالأساسي الفعلي بيفضل الشغال
        primary = [row for row in saved.json()["registry"] if row["primary"]]
        assert len(primary) == 1
        assert primary[0]["key"] == model_registry.usable()[0].key

        bad = client.put("/api/settings/brain",
                         json={"preferred_provider": "not-a-provider"})
        assert bad.status_code == 422
    finally:
        model_registry.set_preferred("")

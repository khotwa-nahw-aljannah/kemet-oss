"""إعدادات وقت التشغيل: مفتاح يتثبت على نسخة شغالة، متشفّر، ومن غير ما يظهر في نص."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import runtime_settings
from app.db import get_session
from app.runtime_settings_api import router as settings_router


@pytest.fixture()
def app_client(db_session_factory, monkeypatch, tmp_path):
    from app.config import settings

    monkeypatch.setattr(settings, "data_dir", str(tmp_path), raising=False)
    monkeypatch.setattr(settings, "settings_secret", "admin-secret", raising=False)
    runtime_settings.clear_cache()

    app = FastAPI()
    app.include_router(settings_router)

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    yield TestClient(app, raise_server_exceptions=False)
    runtime_settings.clear_cache()


async def test_the_value_is_stored_encrypted_not_as_plain_text(db_session):
    await runtime_settings.set_value(db_session, "tavily_api_key", "tvly-very-secret")
    await db_session.commit()

    row = (await db_session.execute(
        text("SELECT value_enc FROM public.kemet_runtime_settings WHERE key = :k"),
        {"k": "tavily_api_key"})).first()

    assert row is not None
    assert "tvly-very-secret" not in row[0]      # مش نص صريح
    assert runtime_settings.decrypt_value(row[0]) == "tvly-very-secret"
    assert runtime_settings.cached("tavily_api_key") == "tvly-very-secret"


async def test_an_unknown_key_is_refused(db_session):
    with pytest.raises(ValueError):
        await runtime_settings.set_value(db_session, "random_key", "x")


async def test_the_environment_wins_over_the_stored_value(db_session, monkeypatch):
    await runtime_settings.set_value(db_session, "tavily_api_key", "from-db")
    monkeypatch.setenv("KEMET_TAVILY_API_KEY", "from-env")

    assert await runtime_settings.value("tavily_api_key") == "from-env"


async def test_without_an_env_var_the_stored_value_is_used(db_session, monkeypatch):
    monkeypatch.delenv("KEMET_TAVILY_API_KEY", raising=False)
    await runtime_settings.set_value(db_session, "tavily_api_key", "from-db")

    assert await runtime_settings.value("tavily_api_key") == "from-db"


async def test_refresh_loads_what_is_in_the_table(db_session):
    await runtime_settings.set_value(db_session, "gemini_api_key", "g-key")
    await db_session.commit()
    runtime_settings.clear_cache()

    await runtime_settings.refresh(db_session)

    assert runtime_settings.cached("gemini_api_key") == "g-key"


def test_the_page_needs_the_admin_secret(app_client):
    assert app_client.get("/ops/runtime-settings").status_code == 200


def test_the_route_is_closed_without_the_admin_secret(app_client, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "settings_secret", "", raising=False)

    assert app_client.get("/ops/runtime-settings").status_code == 403
    response = app_client.post("/ops/runtime-settings",
                               data={"key": "tavily_api_key", "value": "x"})
    assert response.status_code == 403


def test_a_wrong_admin_secret_is_refused(app_client):
    response = app_client.post(
        "/ops/runtime-settings",
        data={"key": "tavily_api_key", "value": "tvly-x", "secret": "wrong"})

    assert response.status_code == 403


def test_a_correct_secret_stores_the_key_and_returns_no_value(app_client):
    response = app_client.post(
        "/ops/runtime-settings",
        data={"key": "tavily_api_key", "value": "tvly-live", "secret": "admin-secret"})

    assert response.status_code == 200
    body = response.json()
    assert body["saved"] is True
    assert body["status"]["keys"]["tavily_api_key"]["stored"] is True
    assert "tvly-live" not in response.text      # القيمة عمرها ما ترجع في الرد


def test_the_header_can_carry_the_secret_instead_of_the_form(app_client):
    response = app_client.post(
        "/ops/runtime-settings",
        json={"key": "groq_api_key", "value": "gsk-live"},
        headers={"x-kemet-ops-secret": "admin-secret"})

    assert response.status_code == 200
    assert response.json()["key"] == "groq_api_key"


def test_an_unknown_key_name_is_a_400(app_client):
    response = app_client.post(
        "/ops/runtime-settings",
        data={"key": "not_a_key", "value": "x", "secret": "admin-secret"})

    assert response.status_code == 400


def test_tavily_picks_the_key_up_from_runtime_settings(monkeypatch):
    from app import search_tavily

    monkeypatch.delenv("KEMET_TAVILY_API_KEY", raising=False)
    runtime_settings.clear_cache()
    runtime_settings._cache["tavily_api_key"] = "tvly-runtime"

    assert search_tavily.api_key() == "tvly-runtime"
    assert search_tavily.available() is True
    runtime_settings.clear_cache()


def test_the_page_does_not_list_which_keys_are_configured(app_client, monkeypatch):
    """اللينك المفتوح مايعرضش أسماء المفاتيح المتظبّطة لأي حد يعرفه."""
    from app.config import settings

    monkeypatch.setenv("KEMET_TAVILY_API_KEY", "tvly-live")
    runtime_settings.clear_cache()

    body = app_client.get("/ops/runtime-settings").text

    # فورم الحفظ فيه اسم المفتاح الافتراضي، وده مش تسريب. اللي ممنوع هو
    # قائمة الحالة: متاح/ناقص لكل مفتاح.
    assert 'class="ok"' not in body and 'class="no"' not in body
    assert "متاح" not in body and "ناقص" not in body
    assert 'action="/ops/runtime-settings/status"' in body


def test_the_status_list_needs_the_admin_secret(app_client, monkeypatch):
    monkeypatch.setenv("KEMET_TAVILY_API_KEY", "tvly-live")
    runtime_settings.clear_cache()

    refused = app_client.post("/ops/runtime-settings/status", data={"secret": "wrong"})
    allowed = app_client.post("/ops/runtime-settings/status", data={"secret": "admin-secret"})

    assert refused.status_code == 403
    assert allowed.status_code == 200
    assert "tavily_api_key" in allowed.text


async def test_a_slow_database_does_not_hold_the_page_open(monkeypatch):
    """قاعدة اتحبست؟ القراءة ترجع الكاش بدل ما الصفحة تعلّق."""
    import asyncio

    from app import runtime_settings as module

    class Hanging:
        async def execute(self, *args, **kwargs):
            await asyncio.sleep(30)

    monkeypatch.setattr(module, "REFRESH_TIMEOUT_SECONDS", 0.05)
    monkeypatch.setattr(module, "_TABLE_READY", True, raising=False)
    module.clear_cache()

    result = await asyncio.wait_for(module.refresh(Hanging()), timeout=2)

    assert result == {}

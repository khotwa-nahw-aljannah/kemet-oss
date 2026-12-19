"""The music app's surah route, exercised without a network."""

from __future__ import annotations

import os

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import quran_api

# This module touches no database, so it runs on its own; the suite's conftest
# insists on a disposable PostgreSQL URL for everything else, and skipping
# keeps a machine without one from failing on a route that never opens one.
pytestmark = pytest.mark.skipif(
    not os.environ.get("KEMET_TEST_DATABASE_URL"),
    reason="the suite's conftest needs a test database",
)


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr(quran_api.settings, "app_api_key", "test-key", raising=False)
    monkeypatch.setattr(
        quran_api,
        "_reciters",
        [
            {
                "name": "محمود خليل الحصري",
                "code": "1",
                "keys": {"محمود خليل الحصري", "خليل الحصري", "الحصري"},
                "moshafs": [
                    {
                        "server": "https://cdn.example/husary/",
                        "surahs": {1, 2, 55, 114},
                        "name": "حفص عن عاصم - مرتل",
                    }
                ],
            },
            {
                "name": "عبد الباسط عبد الصمد",
                "code": "2",
                "keys": {"عبد الباسط عبد الصمد", "عبد الصمد", "الباسط"},
                "moshafs": [
                    {
                        "server": "https://cdn.example/basit/",
                        "surahs": {1, 36},
                        "name": "حفص عن عاصم - مرتل",
                    }
                ],
            },
        ],
        raising=False,
    )
    monkeypatch.setattr(quran_api, "_reciters_at", 10**12, raising=False)
    app = FastAPI()
    app.include_router(quran_api.router)
    return TestClient(app)


def test_resolves_surah_and_reciter(client):
    response = client.post(
        "/api/quran/resolve",
        json={"text": "شغّل سورة الرحمن بصوت الحصري"},
        headers={"X-KEMET-App-Key": "test-key"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["action"] == "play"
    assert body["surah"] == 55
    assert body["reciter_code"] == "1"
    assert body["audio_url"] == "https://cdn.example/husary/055.mp3"


def test_surah_without_a_reciter_still_resolves(client):
    body = client.post(
        "/api/quran/resolve",
        json={"text": "سورة الكهف"},
        headers={"X-KEMET-App-Key": "test-key"},
    ).json()
    assert body["action"] == "play"
    assert body["surah"] == 18
    assert body["reciter_code"] is None
    assert body["audio_url"] is None


def test_reciter_without_the_surah_says_so(client):
    body = client.post(
        "/api/quran/resolve",
        json={"text": "شغل سورة الكهف بصوت عبد الباسط"},
        headers={"X-KEMET-App-Key": "test-key"},
    ).json()
    assert body["action"] == "play"
    assert body["surah"] == 18
    assert body["audio_url"] is None
    assert body["reason"] == "reciter_missing_surah"


def test_unknown_text_is_not_guessed(client):
    body = client.post(
        "/api/quran/resolve",
        json={"text": "شغل حاجة عشوائية"},
        headers={"X-KEMET-App-Key": "test-key"},
    ).json()
    assert body["action"] == "unknown"


def test_without_the_key_nothing_is_answered(client):
    response = client.post("/api/quran/resolve", json={"text": "سورة الكهف"})
    assert response.status_code == 401


def test_a_long_text_is_refused(client):
    response = client.post(
        "/api/quran/resolve",
        json={"text": "س" * 500},
        headers={"X-KEMET-App-Key": "test-key"},
    )
    assert response.status_code == 422


async def test_the_reciter_list_follows_the_redirect(monkeypatch):
    """mp3quran answers the bare host with a 301; without following it the
    list came back empty and every answer lost its reciter and mp3 link."""
    calls: dict = {}

    class _Resp:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {
                "reciters": [
                    {
                        "name": "محمود خليل الحصري",
                        "id": 118,
                        "moshaf": [
                            {
                                "server": "https://cdn.example/husary/",
                                "surah_list": "1,55",
                                "name": "حفص عن عاصم - مرتل",
                            }
                        ],
                    }
                ]
            }

    class _Client:
        def __init__(self, **kwargs):
            calls.update(kwargs)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url):
            return _Resp()

    monkeypatch.setattr(quran_api.httpx, "AsyncClient", _Client)
    monkeypatch.setattr(quran_api, "_reciters", [], raising=False)
    monkeypatch.setattr(quran_api, "_reciters_at", 0.0, raising=False)
    loaded = await quran_api._load_reciters()
    assert calls.get("follow_redirects") is True
    assert loaded and loaded[0]["name"] == "محمود خليل الحصري"


def test_the_reciter_url_asks_for_the_host_that_answers():
    assert "//www.mp3quran.net/" in quran_api.RECITERS_URL


async def test_warm_loads_the_catalogue_and_logs_it(monkeypatch, caplog):
    monkeypatch.setattr(quran_api, "_reciters", [], raising=False)
    monkeypatch.setattr(quran_api, "_reciters_at", 0.0, raising=False)

    async def _loaded():
        return [{"name": "محمود خليل الحصري", "code": "118", "keys": {"الحصري"}, "moshafs": []}]

    monkeypatch.setattr(quran_api, "_load_reciters", _loaded)
    with caplog.at_level("INFO"):
        count = await quran_api.warm()
    assert count == 1
    assert "quran reciters loaded: 1" in caplog.text


async def test_a_reciter_is_found_by_the_first_half_of_his_name(monkeypatch):
    """«بصوت عبد الباسط» named «عبد الباسط عبد الصمد» and matched nothing."""
    loaded = [
        {
            "name": "عبد الباسط عبد الصمد",
            "code": "2",
            "keys": {"عبد الباسط عبد الصمد", "عبد الباسط", "عبد الصمد", "الباسط"},
            "moshafs": [{"server": "https://cdn.example/basit/", "surahs": {1, 36}, "name": "حفص"}],
        }
    ]
    monkeypatch.setattr(quran_api, "_reciters", loaded, raising=False)
    text = quran_api._norm("شغل سورة الملك بصوت عبد الباسط")
    found = quran_api._match_reciter(text)
    assert found is not None
    assert found[0]["name"] == "عبد الباسط عبد الصمد"


async def test_a_key_two_reciters_share_is_not_used(monkeypatch):
    """An ambiguous key must not decide which reciter was named."""
    class _Resp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "reciters": [
                    {"name": "أحمد محمد الصديق", "id": 1,
                     "moshaf": [{"server": "https://a/", "surah_list": "1", "name": "x"}]},
                    {"name": "أحمد محمد الشامي", "id": 2,
                     "moshaf": [{"server": "https://b/", "surah_list": "1", "name": "x"}]},
                ]
            }

    class _Client:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url):
            return _Resp()

    monkeypatch.setattr(quran_api.httpx, "AsyncClient", _Client)
    monkeypatch.setattr(quran_api, "_reciters", [], raising=False)
    monkeypatch.setattr(quran_api, "_reciters_at", 0.0, raising=False)
    loaded = await quran_api._load_reciters()
    assert loaded
    for reciter in loaded:
        assert "أحمد محمد" not in reciter["keys"]


async def test_a_joined_catalogue_name_is_found_from_a_spaced_request(monkeypatch):
    """mp3quran writes «عبدالباسط عبدالصمد»; the student writes «عبد الباسط»."""
    class _Resp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "reciters": [
                    {"name": "عبدالباسط عبدالصمد", "id": 2,
                     "moshaf": [{"server": "https://cdn.example/basit/", "surah_list": "1,36,67", "name": "حفص"}]}
                ]
            }

    class _Client:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url):
            return _Resp()

    monkeypatch.setattr(quran_api.httpx, "AsyncClient", _Client)
    monkeypatch.setattr(quran_api, "_reciters", [], raising=False)
    monkeypatch.setattr(quran_api, "_reciters_at", 0.0, raising=False)
    loaded = await quran_api._load_reciters()
    assert loaded
    text = quran_api._norm("شغل سورة الملك بصوت عبد الباسط")
    found = quran_api._match_reciter(text)
    assert found is not None
    assert found[0]["name"] == "عبدالباسط عبدالصمد"

"""فحص المزوّدين من جوّه الخدمة: الأرقام اللي بترد على «هل كيميت بيبحث فعلًا؟»."""

from __future__ import annotations

import pytest

from app import search_probe


class _Client:
    async def aclose(self):
        return None


async def test_every_provider_is_reported_with_its_count(monkeypatch):
    from app import web_search

    async def two(query, *, client):
        return [{"title": "أ", "url": "https://example.com/a"},
                {"title": "ب", "url": "https://example.com/b"}]

    async def none(query, *, client):
        return []

    monkeypatch.setattr(web_search, "_duckduckgo", none)
    monkeypatch.setattr(web_search, "_duckduckgo_lite", none)
    monkeypatch.setattr(web_search, "_mojeek", none)
    monkeypatch.setattr(web_search, "_wikipedia", two)

    async def search(query, *, client=None):
        return await two(query, client=client)

    monkeypatch.setattr(web_search, "search", search)

    from app import tools_extra

    async def page(payload):
        return {"text": "نص الصفحة"}

    monkeypatch.setattr(tools_extra, "read_page_markdown", page)

    result = await search_probe.probe("سؤال", client=_Client())

    assert result["providers"]["wikipedia"]["count"] == 2
    assert result["providers"]["duckduckgo"]["count"] == 0
    assert result["providers"]["wikipedia"]["first"] == "https://example.com/a"
    assert result["answering"] == ["wikipedia"]
    assert result["web_search_total"] == 2
    assert result["page_reader"] == {"ok": True, "chars": 9}


async def test_a_failing_provider_is_recorded_and_does_not_hide_the_others(monkeypatch):
    from app import web_search

    async def broken(query, *, client):
        raise RuntimeError("boom")

    async def one(query, *, client):
        return [{"title": "أ", "url": "https://example.com/a"}]

    monkeypatch.setattr(web_search, "_duckduckgo", broken)
    monkeypatch.setattr(web_search, "_duckduckgo_lite", one)
    monkeypatch.setattr(web_search, "_mojeek", one)
    monkeypatch.setattr(web_search, "_wikipedia", one)

    async def search(query, *, client=None):
        return []

    monkeypatch.setattr(web_search, "search", search)

    from app import tools_extra

    async def page(payload):
        raise RuntimeError("reader down")

    monkeypatch.setattr(tools_extra, "read_page_markdown", page)

    result = await search_probe.probe("سؤال", client=_Client())

    assert result["providers"]["duckduckgo"]["error"] == "RuntimeError"
    assert result["providers"]["mojeek"]["count"] == 1
    assert result["page_reader"]["ok"] is False
    assert result["page_reader"]["error"] == "RuntimeError"


async def test_an_empty_question_falls_back_to_the_default(monkeypatch):
    from app import web_search

    async def none(query, *, client):
        return []

    for name in ("_duckduckgo", "_duckduckgo_lite", "_mojeek", "_wikipedia"):
        monkeypatch.setattr(web_search, name, none)

    async def search(query, *, client=None):
        return []

    monkeypatch.setattr(web_search, "search", search)

    from app import tools_extra

    async def page(payload):
        return {"text": ""}

    monkeypatch.setattr(tools_extra, "read_page_markdown", page)

    result = await search_probe.probe("   ", client=_Client())

    assert result["question"] == search_probe.DEFAULT_QUESTION
    assert result["answering"] == []


def test_the_endpoint_is_registered_and_read_only():
    from fastapi.testclient import TestClient

    from app.main import app

    paths = {route.path for route in app.routes}
    assert "/health/search/probe" in paths

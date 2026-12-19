"""سقف محاولات الأدوات لكل رسالة: ٨ محاولات مهما كان عدد المصادر."""

from types import SimpleNamespace

import pytest

from app import tool_executor


def _source(name, retries, rows=None, explode=False):
    def fetch(query, limit):
        if explode:
            raise RuntimeError("المصدر وقع")
        # المصادر الحقيقية بترجّع (status, rows)
        return 200, (rows or [])

    return SimpleNamespace(name=name, url="", retries=retries, fetch=fetch)


@pytest.mark.asyncio
async def test_the_search_stops_at_eight_attempts(monkeypatch):
    calls = {"n": 0}

    def fetch(query, limit):
        calls["n"] += 1
        raise RuntimeError("رفض")

    sources = [SimpleNamespace(name=f"s{i}", url="", retries=3, fetch=fetch)
               for i in range(10)]

    monkeypatch.setattr(tool_executor, "_SEARCH_CACHE", {})
    from app import search_sources
    monkeypatch.setattr(search_sources, "ordered", lambda: sources)
    monkeypatch.setattr(search_sources, "record", lambda *a, **k: None)

    result = await tool_executor._web_search({"query": "سؤال اختبار المحاولات"})

    assert calls["n"] == tool_executor.MAX_TOOL_ATTEMPTS
    assert result["capped"] is True
    assert result["attempts"] == tool_executor.MAX_TOOL_ATTEMPTS
    assert "وقفت عند" in result["text"]


@pytest.mark.asyncio
async def test_a_source_that_answers_first_is_not_capped(monkeypatch):
    good = [{"title": "نتيجة", "url": "https://example.com/x", "snippet": "كلام"}]
    sources = [_source("first", 3, good)]

    monkeypatch.setattr(tool_executor, "_SEARCH_CACHE", {})
    from app import link_check, search_sources
    monkeypatch.setattr(search_sources, "ordered", lambda: sources)
    monkeypatch.setattr(search_sources, "record", lambda *a, **k: None)

    async def _rows(rows):
        return rows, 0

    monkeypatch.setattr(link_check, "live_rows", _rows)

    result = await tool_executor._web_search({"query": "سؤال تاني للمحاولات"})

    assert result["engine"] == "first"
    assert "وقفت عند" not in result["text"]

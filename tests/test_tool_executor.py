"""محرك الأدوات الحقيقي: قراءة بس، تنفيذ فعلي، وأخطاء عربية بلا تسريب.

قبل إضافة `app/tool_executor.py` مكنش فيه أي تنفيذ حقيقي — `run_tool` كان
بيتحول على محرك mock في `kemet_ext/integrations.py`.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import tool_executor, tool_runner
from kemet_ext import tool_replies


def run(name, payload=None):
    return asyncio.run(tool_runner.run_read_tool(name, payload))


def test_now_returns_the_real_time_without_network():
    result = run("time.now", {"timezone": "Africa/Cairo"})

    assert result["ok"] is True
    assert "Africa/Cairo" in result["message"]
    assert "2026" in result["message"] or "2025" in result["message"]


def test_calc_computes_for_real():
    result = run("math.calc", {"expression": "12*8+3"})

    assert result["ok"] is True
    assert result["data"]["value"] == 99
    assert "99" in result["message"]


def test_a_refused_calculation_says_why_in_arabic():
    result = run("math.calc", {"expression": "7/0"})

    assert result["ok"] is False
    assert tool_replies.has_arabic(result["message"])
    assert "7/0" in result["message"]


def test_an_unknown_tool_is_refused_by_name():
    result = run("files.delete_everything")

    assert result["ok"] is False
    assert "files.delete_everything" in result["message"]


def test_every_registered_tool_is_read_only():
    """مفيش أداة كتابة أو إرسال أو دفع متسجلة من غير أمر صريح."""
    for item in tool_executor.catalogue():
        assert item["read_only"] is True
        assert item["name"] in tool_executor.TOOLS


def test_a_bad_timezone_is_refused_clearly():
    result = run("time.now", {"timezone": "Mars/Base"})

    assert result["ok"] is False
    assert "Mars/Base" in result["message"]


def test_the_technical_text_stays_out_of_the_student_message():
    result = run("math.calc", {"expression": "7/0"})

    assert result["technical"]
    assert result["technical"] not in result["message"]


@pytest.mark.skipif(
    not __import__("os").environ.get("KEMET_NETWORK_TESTS"),
    reason="بيحتاج شبكة: شغّله بـKEMET_NETWORK_TESTS=1",
)
def test_wikipedia_returns_real_results():
    result = run("web.wikipedia", {"query": "كليوباترا", "limit": 2})

    assert result["ok"] is True, result["message"]
    assert result["data"]["results"], "مفيش نتايج حقيقية"
    assert any("كليوباترا" in row["title"] for row in result["data"]["results"])


def test_the_app_exposes_only_read_tools_over_the_api():
    """المسار اللي التطبيق بيستخدمه: كل أداة معروضة، وكلها قراءة."""
    from app import api

    routes = {getattr(r, "path", "") for r in api.router.routes}
    assert "/api/tools" in routes
    assert "/api/tools/{name}" in routes
    for item in tool_executor.catalogue():
        assert item["read_only"] is True


def test_until_counts_days_to_a_date():
    result = run("time.until", {"date": "2030-01-01", "timezone": "Africa/Cairo"})

    assert result["ok"] is True
    assert result["data"]["days"] > 0
    assert "2030-01-01" in result["message"]


def test_until_refuses_a_bad_date():
    result = run("time.until", {"date": "بكرة"})

    assert result["ok"] is False
    assert "بكرة" in result["message"]


def test_wordcount_counts_words_and_letters():
    result = run("text.wordcount", {"text": "ازيك يا أحمد عامل إيه"})

    assert result["ok"] is True
    assert result["data"]["words"] == 5
    assert result["data"]["characters"] == 17


def test_wordcount_refuses_empty_text():
    result = run("text.wordcount", {"text": "   "})

    assert result["ok"] is False
    assert tool_replies.has_arabic(result["message"])


def test_page_text_refuses_a_private_address():
    result = run("web.page_text", {"url": "http://127.0.0.1/secret"})

    assert result["ok"] is False
    assert "مسموح" in result["message"]


def test_news_parses_a_real_feed_shape():
    """تحليل RSS: عنوان ورابط وتاريخ، وكيانات HTML بتتفك."""
    from app import tool_executor

    xml = """<rss><channel>
      <item><title><![CDATA[خبر أول]]></title>
        <link>https://example.com/a?x=1&amp;y=2</link>
        <description>وصف &quot;مهم&quot;</description>
        <pubDate>Mon, 14 Dec 2026 10:00:00 GMT</pubDate></item>
    </channel></rss>"""
    items = tool_executor._rss_items(xml)

    assert len(items) == 1
    assert items[0]["title"] == "خبر أول"
    assert items[0]["link"] == "https://example.com/a?x=1&y=2"
    assert '"مهم"' in items[0]["description"]


def test_news_needs_a_query():
    result = run("web.news", {})

    assert result["ok"] is False
    assert "كلمة بحث" in result["message"]


def test_news_is_registered_as_read_only():
    names = {item["name"] for item in tool_executor.catalogue()}
    assert "web.news" in names
    assert tool_executor.TOOLS["web.news"].read_only is True


# ---- web.search: بارس نتيجة DuckDuckGo lite من غير شبكة -------------------
def _ddg_fixture() -> str:
    import pathlib

    root = pathlib.Path(__file__).resolve().parent
    for name in ("fixtures/ddg_lite.html", "fixtures_ddg_lite.html"):
        path = root / name
        if path.exists():
            return path.read_text(encoding="utf-8", errors="replace")
    return ""


def test_parse_ddg_reads_real_results():
    from app.tool_executor import _parse_ddg

    rows = _parse_ddg(_ddg_fixture())
    assert len(rows) >= 5
    assert all(row["url"].startswith("http") for row in rows)
    assert all("duckduckgo.com" not in row["url"] for row in rows)
    assert any("الذهب" in row["title"] for row in rows)


def test_parse_ddg_ignores_engine_links_and_empty_titles():
    from app.tool_executor import _parse_ddg

    html = (
        '<a href="https://duckduckgo.com/settings">Settings</a>'
        '<a href="https://example.com/a">نتيجة حقيقية</a>'
        '<a href="https://example.com/a">نتيجة حقيقية</a>'
        '<a href="https://example.com/b">  </a>'
    )
    rows = _parse_ddg(html)
    assert rows == [{"title": "نتيجة حقيقية", "url": "https://example.com/a"}]


def _fake_source(search_sources, name, rows, status=200, retries=1, calls=None):
    def fetch(query, limit):
        if calls is not None:
            calls[name] = calls.get(name, 0) + 1
        return status, list(rows)

    return search_sources.Source(name, name, "web", fetch, retries, "https://example.com/")


@pytest.mark.asyncio
async def test_web_search_keeps_going_when_a_source_refuses(monkeypatch):
    """مصدر رفض؟ البحث بينقل للي بعده في نفس الطلب — ومش بيقول «مش متاح»."""
    from app import search_sources as ss
    from app import tool_executor

    calls: dict[str, int] = {}
    blocked = _fake_source(ss, "blocked", [], status=202, retries=2, calls=calls)
    working = _fake_source(ss, "working",
                           [{"title": "نتيجة", "url": "https://example.com/x"}], calls=calls)
    monkeypatch.setattr(ss, "ordered", lambda health=None: [blocked, working])
    monkeypatch.setattr(ss, "record", lambda *a, **k: None)
    # الاختبار ده عن تبديل المصادر مش عن مراقب الروابط: منسيبهوش يفحص شبكة.
    from app import link_check

    async def _keep(rows, **kwargs):
        return rows, 0

    monkeypatch.setattr(link_check, "live_rows", _keep)
    tool_executor._SEARCH_CACHE.clear()

    out = await tool_executor._web_search({"query": "أسعار الذهب النهاردة", "limit": 3})
    assert out["engine"] == "working"
    assert out["results"]
    assert "مش متاح" not in out["text"]
    assert calls["blocked"] == 2          # محاولتين قبل ما ينزل للي بعده
    assert calls["working"] == 1


@pytest.mark.asyncio
async def test_web_search_says_there_are_no_results_when_every_source_is_empty(monkeypatch):
    from app import search_sources as ss
    from app import tool_executor

    empties = [_fake_source(ss, f"src{i}", [], status=202) for i in range(3)]
    monkeypatch.setattr(ss, "ordered", lambda health=None: empties)
    monkeypatch.setattr(ss, "record", lambda *a, **k: None)
    tool_executor._SEARCH_CACHE.clear()

    out = await tool_executor._web_search({"query": "أسعار الذهب", "limit": 3})
    assert out["results"] == []
    assert "مفيش نتايج" in out["text"]
    assert "مش متاح" not in out["text"]


@pytest.mark.asyncio
async def test_web_search_caches_a_good_result(monkeypatch):
    from app import search_sources as ss
    from app import tool_executor

    calls: dict[str, int] = {}
    good = _fake_source(ss, "good",
                        [{"title": "سعر الذهب اليوم", "url": "https://example.com/gold"}],
                        calls=calls)
    monkeypatch.setattr(ss, "ordered", lambda health=None: [good])
    monkeypatch.setattr(ss, "record", lambda *a, **k: None)
    tool_executor._SEARCH_CACHE.clear()

    first = await tool_executor._web_search({"query": "سعر الذهب", "limit": 3})
    second = await tool_executor._web_search({"query": "سعر الذهب", "limit": 3})
    assert first["engine"] == "good"
    assert second["results"] == first["results"]
    assert calls["good"] == 1          # الكاش منع طلب تاني


@pytest.mark.asyncio
async def test_web_search_returns_stale_cache_instead_of_nothing(monkeypatch):
    from app import search_sources as ss
    from app import tool_executor

    good = _fake_source(ss, "good",
                        [{"title": "نتيجة قديمة", "url": "https://example.com/old"}])
    monkeypatch.setattr(ss, "ordered", lambda health=None: [good])
    monkeypatch.setattr(ss, "record", lambda *a, **k: None)
    tool_executor._SEARCH_CACHE.clear()

    first = await tool_executor._web_search({"query": "سعر الذهب", "limit": 3})
    assert first["engine"] == "good"

    empty = _fake_source(ss, "empty", [], status=429)
    monkeypatch.setattr(ss, "ordered", lambda health=None: [empty])
    # نفس مفتاح الكاش اللي الأداة بتستخدمه (بيترتّب وبيتجاهل كلمات الوصل)
    tool_executor._SEARCH_CACHE[tool_executor._cache_key("سعر الذهب")] = (0.0, first)
    out = await tool_executor._web_search({"query": "سعر الذهب", "limit": 3})
    assert out.get("stale") is True
    assert "أقدم نتيجة" in out["text"]


def test_a_write_tool_is_registered_but_never_exposed_or_run_automatically(monkeypatch):
    """أداة الفعل موجودة في السجل، مش في القايمة، وبترفض التنفيذ بلا أمر صريح."""
    names = {item["name"] for item in tool_executor.catalogue()}
    assert "memory.remember" not in names
    assert "assistant.schedule" not in names
    assert "memory.remember" in tool_executor.TOOLS
    assert "memory.remember" in tool_executor.write_tools()

    from app.brain import idempotency

    async def not_seen(key):
        return False

    async def ignore(key, tool, owner_id=""):
        return None

    monkeypatch.setattr(idempotency, "seen", not_seen)
    monkeypatch.setattr(idempotency, "remember", ignore)

    with pytest.raises(tool_executor.ToolError) as exc:
        asyncio.run(tool_executor.execute("memory.remember",
                                          {"fact": "س", "idempotency_key": "k-1"}))
    assert "أمر صريح" in str(exc.value)

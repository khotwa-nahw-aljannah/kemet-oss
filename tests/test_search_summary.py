"""ملخص نتائج البحث: سطر فايدة لكل نتيجة، ومفيش فايدة مخترعة."""

import pytest

from app import link_check, search_sources, tool_executor


class _Source:
    name = "fake"
    label = "fake"
    kind = "test"
    url = ""
    retries = 1

    def __init__(self, rows):
        self.rows = rows

    def fetch(self, query, limit):
        return 200, self.rows


def _pack(monkeypatch, rows, dead=()):
    monkeypatch.setattr(search_sources, "ordered", lambda: [_Source(rows)])
    monkeypatch.setattr(search_sources, "record", lambda *a, **k: None)

    async def fake_live(items, **kwargs):
        kept = [row for row in items if row.get("url") not in set(dead)]
        return kept, len(items) - len(kept)

    monkeypatch.setattr(link_check, "live_rows", fake_live)
    tool_executor._SEARCH_CACHE.clear()
    import asyncio

    return asyncio.get_event_loop().run_until_complete(
        tool_executor.execute("web.search", {"query": "الماء"}))


def test_wikipedia_snippet_is_cleaned_of_html():
    assert search_sources._plain("<b>الماء</b> سائل   شفاف") == "الماء سائل شفاف"


def test_the_summary_shows_a_snippet_under_its_title(monkeypatch):
    rows = [{"title": "الماء", "url": "https://example.invalid/a",
             "snippet": "الماء سائل شفاف عديم اللون."}]

    packed = _pack(monkeypatch, rows)

    assert "الماء — https://example.invalid/a" in packed["text"]
    assert "الماء سائل شفاف عديم اللون." in packed["text"]


def test_a_result_without_a_snippet_gets_no_invented_benefit(monkeypatch):
    rows = [{"title": "الماء", "url": "https://example.invalid/a"}]

    packed = _pack(monkeypatch, rows)

    # العنوان + سطر المصدر الواحد، مفيش سطر فايدة مخترع تحته
    assert packed["text"].count("\n") == 2


def test_the_snippet_is_trimmed_and_rows_are_capped(monkeypatch):
    rows = [{"title": f"عنوان {index}", "url": f"https://example.invalid/{index}",
             "snippet": "ط" * 400} for index in range(9)]

    packed = _pack(monkeypatch, rows)

    assert "عنوان 3" in packed["text"]
    assert "عنوان 4" not in packed["text"]
    assert max(len(line) for line in packed["text"].splitlines()) <= tool_executor.SEARCH_SNIPPET_CHARS + 60


def test_the_summary_names_the_source_and_says_it_is_a_single_one(monkeypatch):
    rows = [{"title": "الماء", "url": "https://example.invalid/a"}]

    packed = _pack(monkeypatch, rows)

    assert "من fake" in packed["text"]
    assert "مصدر واحد" in packed["text"]


def test_a_known_source_uses_its_arabic_label():
    assert search_sources.label_for("wikipedia") == "ويكيبيديا"
    assert search_sources.label_for("nope") == ""


def test_dead_links_are_dropped_from_the_summary(monkeypatch):
    rows = [{"title": "حي", "url": "https://example.invalid/ok"},
            {"title": "ميت", "url": "https://example.invalid/dead"}]

    packed = _pack(monkeypatch, rows, dead=["https://example.invalid/dead"])

    assert "حي" in packed["text"]
    assert "ميت" not in packed["text"]
    assert "شيلت 1 لينك مش شغال" in packed["text"]

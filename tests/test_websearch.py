"""بحث حيّ: مصدر مفتوح، ترتيب مفهوم، و«مش لاقي» بدل التخمين."""
from __future__ import annotations

from kemet_ext import websearch as ws

WIKI_PAYLOAD = {"query": {"search": [
    {"title": "القاهرة", "snippet": "القاهرة هي عاصمة <span>مصر</span> وأكبر مدنها"},
    {"title": "مصر", "snippet": "مصر دولة في شمال أفريقيا"},
]}}


def test_the_wikipedia_source_needs_no_key():
    source = [s for s in ws.SOURCES if s.name == "wikipedia-ar"][0]
    assert source.needs_key is False and source.free is True
    assert "mediawiki.org" in source.source_url


def test_the_query_url_is_encoded():
    url = ws.wikipedia_url("المنهج المصري")
    assert url.startswith(ws.WIKIPEDIA_AR) and "srsearch=" in url
    assert " " not in url


def test_wikipedia_results_are_parsed_with_real_links():
    results = ws.parse_wikipedia(WIKI_PAYLOAD)
    assert len(results) == 2
    assert results[0].url.startswith("https://ar.wikipedia.org/wiki/")


def test_html_in_snippets_is_stripped():
    results = ws.parse_wikipedia(WIKI_PAYLOAD)
    assert "<span>" not in results[0].snippet
    assert "مصر" in results[0].snippet


def test_ranking_prefers_a_title_match():
    results = ws.parse_wikipedia(WIKI_PAYLOAD)
    ranked = ws.rank(results, "القاهرة")
    assert ranked[0].title == "القاهرة"


def test_ranking_drops_duplicate_urls():
    dup = ws.Result("أ", "https://x.com/a", "نص", "s")
    ranked = ws.rank([dup, dup], "أ")
    assert len(ranked) == 1


def test_ranking_keeps_domains_diverse():
    items = [ws.Result(f"ع{i}", f"https://same.com/{i}", "نص", "s") for i in range(5)]
    ranked = ws.rank(items, "ع")
    assert len(ranked) == 2


def test_ranking_respects_the_limit():
    items = [ws.Result(f"ع{i}", f"https://d{i}.com/{i}", "نص", "s") for i in range(9)]
    assert len(ws.rank(items, "ع", limit=3)) == 3


def test_search_without_a_transport_says_so():
    outcome = ws.search("القاهرة")
    assert outcome.ok is False
    assert outcome.reason == "مفيش اتصال بالشبكة"
    assert "مش قادر" in ws.answer_line(outcome)


def test_search_uses_the_transport_and_returns_results():
    outcome = ws.search("القاهرة", transport=lambda url: WIKI_PAYLOAD)
    assert outcome.ok is True
    assert outcome.used == ("wikipedia-ar",)
    assert outcome.results


def test_search_reports_an_empty_result_instead_of_inventing_one():
    outcome = ws.search("سؤال غريب", transport=lambda url: {"query": {"search": []}})
    assert outcome.ok is False
    assert outcome.results == []
    assert "ملقتش" in ws.answer_line(outcome)


def test_a_failing_transport_is_not_a_result():
    def boom(url):
        raise RuntimeError("شبكة وقعت")

    outcome = ws.search("القاهرة", transport=boom)
    assert outcome.ok is False and outcome.results == []


def test_searx_is_skipped_without_a_self_hosted_url():
    calls = []

    def transport(url):
        calls.append(url)
        return WIKI_PAYLOAD

    ws.search("القاهرة", transport=transport)
    assert all("searx" not in url for url in calls)


def test_searx_is_used_when_configured():
    def transport(url):
        if "searx" in url:
            return {"results": [{"title": "نتيجة", "url": "https://example.org/x", "content": "شرح"}]}
        return {"query": {"search": []}}

    outcome = ws.search("كيميت", transport=transport, searx_url="https://searx.example")
    assert outcome.ok is True
    assert outcome.used == ("wikipedia-ar", "searxng")
    assert outcome.results[0].url == "https://example.org/x"


def test_empty_query_asks_for_one():
    outcome = ws.search("   ", transport=lambda url: WIKI_PAYLOAD)
    assert outcome.ok is False
    assert "اكتب" in ws.answer_line(outcome)


def test_citations_carry_title_and_url():
    outcome = ws.search("القاهرة", transport=lambda url: WIKI_PAYLOAD)
    cited = ws.citations(outcome)
    assert cited and all("http" in line for line in cited)

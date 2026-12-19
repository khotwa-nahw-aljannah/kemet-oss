"""فتوى بمصدرين: دار الإفتاء الأول، إسلام ويب تاني، وكل واحدة بمصدرها ولينكها."""

import pytest

from app import fatwa_lookup

DAR_HTML = """
<a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fwww.dar-alifta.org%2Far%2Ffatwas%2F1">حكم</a>
"""
ISLAM_HTML = """
<a class="result__a" href="https://www.islamweb.net/ar/fatwa/99/">فتوى</a>
<a class="result__a" href="https://example.com/x">موقع تاني</a>
"""


class _Response:
    def __init__(self, text, status_code=200):
        self.text = text
        self.status_code = status_code


def test_the_search_is_restricted_to_the_given_site():
    assert "site%3Adar-alifta.org" in fatwa_lookup.search_url("سؤال")
    assert "site%3Aislamweb.net" in fatwa_lookup.search_url("سؤال", "islamweb.net")


def test_only_the_requested_site_links_are_kept():
    links = fatwa_lookup.extract_links(ISLAM_HTML, "islamweb.net")

    assert len(links) == 1
    assert "islamweb.net" in links[0]["url"]


def test_the_redirect_wrapper_is_unwrapped():
    links = fatwa_lookup.extract_links(DAR_HTML, "dar-alifta.org")

    assert links[0]["url"] == "https://www.dar-alifta.org/ar/fatwas/1"


def test_the_summary_prompt_names_the_source_and_the_link():
    prompt = fatwa_lookup.summary_prompt("https://www.dar-alifta.org/ar/fatwas/1", "نص",
                                         "دار الإفتاء المصرية")

    assert "دار الإفتاء المصرية" in prompt
    assert "https://www.dar-alifta.org/ar/fatwas/1" in prompt
    assert "ممنوع تفتي من نفسك" in prompt
    assert "ممنوع تخلط بين مصدرين" in prompt


def test_the_islamweb_prompt_carries_the_neutral_context_line():
    prompt = fatwa_lookup.summary_prompt("https://www.islamweb.net/ar/fatwa/1", "نص",
                                         "إسلام ويب")

    assert "٢٠١٩" in prompt
    assert "غير منضبطة" in prompt


def test_the_dar_alifta_prompt_has_no_islamweb_context():
    prompt = fatwa_lookup.summary_prompt("https://www.dar-alifta.org/ar/fatwas/1", "نص",
                                         "دار الإفتاء المصرية")

    assert "إسلام ويب" not in prompt


def test_the_both_prompt_forbids_merging_and_ranking():
    prompt = fatwa_lookup.both_prompt(["دار الإفتاء المصرية", "إسلام ويب"])

    assert "سطر" in prompt
    assert "من غير ترجيح" in prompt


def test_the_no_result_text_names_both_sources():
    text = fatwa_lookup.no_result_text()

    assert "دار الإفتاء" in text
    assert "إسلام ويب" in text


async def _fake_get_factory(pages):
    async def _get_public(client, url):
        for needle, html in pages.items():
            if needle in url:
                return _Response(html)
        return _Response("<html>لا شيء</html>")
    return _get_public


@pytest.mark.asyncio
async def test_dar_alifta_alone_is_enough(monkeypatch):
    async def _get_public(client, url):
        if "html.duckduckgo.com" in url and "dar-alifta.org" in url:
            return _Response(DAR_HTML)
        if "dar-alifta.org" in url:
            return _Response("<html>" + "نص الفتوى " * 40 + "</html>")
        return _Response("<html>مفيش</html>")

    import app.net_guard as net_guard
    monkeypatch.setattr(net_guard, "get_public", _get_public)

    result = await fatwa_lookup.lookup("حكم")

    assert [item["source"] for item in result["findings"]] == ["دار الإفتاء المصرية"]
    assert result["missing"] == ["إسلام ويب"]


@pytest.mark.asyncio
async def test_islamweb_is_used_when_dar_alifta_has_nothing(monkeypatch):
    async def _get_public(client, url):
        if "html.duckduckgo.com" in url and "islamweb.net" in url:
            return _Response(ISLAM_HTML)
        if "islamweb.net" in url and "fatwa" in url:
            return _Response("<html>" + "نص الفتوى " * 40 + "</html>")
        return _Response("<html>مفيش</html>")

    import app.net_guard as net_guard
    monkeypatch.setattr(net_guard, "get_public", _get_public)

    result = await fatwa_lookup.lookup("حكم")

    assert [item["source"] for item in result["findings"]] == ["إسلام ويب"]
    assert result["missing"] == ["دار الإفتاء المصرية"]


@pytest.mark.asyncio
async def test_both_sources_are_returned_separately(monkeypatch):
    async def _get_public(client, url):
        if "html.duckduckgo.com" in url and "dar-alifta.org" in url:
            return _Response(DAR_HTML)
        if "html.duckduckgo.com" in url and "islamweb.net" in url:
            return _Response(ISLAM_HTML)
        if "dar-alifta.org" in url or "islamweb.net" in url:
            return _Response("<html>" + "نص الفتوى " * 40 + "</html>")
        return _Response("<html>مفيش</html>")

    import app.net_guard as net_guard
    monkeypatch.setattr(net_guard, "get_public", _get_public)

    result = await fatwa_lookup.lookup("حكم")

    assert [item["source"] for item in result["findings"]] == ["دار الإفتاء المصرية", "إسلام ويب"]
    assert result["missing"] == []


@pytest.mark.asyncio
async def test_the_tool_shows_both_sources_with_their_links(monkeypatch):
    from app import tool_executor

    async def _fake_lookup(question):
        return {"found": True, "missing": [], "text": "", "findings": [
            {"source": "دار الإفتاء المصرية", "url": "https://www.dar-alifta.org/ar/fatwas/1",
             "title": "أ", "text": "نص أ " * 30},
            {"source": "إسلام ويب", "url": "https://www.islamweb.net/ar/fatwa/9",
             "title": "ب", "text": "نص ب " * 30},
        ]}

    monkeypatch.setattr(fatwa_lookup, "lookup", _fake_lookup)

    result = await tool_executor.TOOLS["fatwa.lookup"].run({"query": "حكم"})

    assert "https://www.dar-alifta.org/ar/fatwas/1" in result["text"]
    assert "https://www.islamweb.net/ar/fatwa/9" in result["text"]
    assert result["sources"] == ["دار الإفتاء المصرية", "إسلام ويب"]
    assert "من غير ترجيح" in result["text"]


@pytest.mark.asyncio
async def test_the_tool_says_not_found_when_both_are_empty(monkeypatch):
    from app import tool_executor

    async def _fake_lookup(question):
        return {"found": False, "missing": ["دار الإفتاء المصرية", "إسلام ويب"],
                "findings": [], "text": fatwa_lookup.no_result_text()}

    monkeypatch.setattr(fatwa_lookup, "lookup", _fake_lookup)

    result = await tool_executor.TOOLS["fatwa.lookup"].run({"query": "حكم"})

    assert result["found"] is False
    assert "ملقيتش فتوى" in result["text"]

"""Web search inside a draft: one free search, never a blocked reply."""

import uuid
from types import SimpleNamespace

import httpx
import pytest
import pytest_asyncio

from app import web_search
from app.brain.drafting import BrainService

from tests.test_brain_drafting import (
    ScriptedClient,
    account_for,
    brain_settings,
    identities,
)
from tests.test_integration_outbox_flow import seed_connector

DDG_PAGE = """
<div class="result">
  <a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fmatch">
    نتيجة المباراة
  </a>
  <a class="result__snippet" href="#">الأهلي فاز ٢-١</a>
</div>
<div class="result">
  <a class="result__a" href="https://example.org/news">خبر تاني</a>
  <a class="result__snippet" href="#">تفاصيل الخبر</a>
</div>
"""


def test_a_question_is_recognised_and_a_statement_is_not():
    assert web_search.looks_like_question("المباراة امتى؟")
    assert web_search.looks_like_question("عايز أعرف سعر اللابتوب")
    assert not web_search.looks_like_question("تمام")
    assert not web_search.looks_like_question("")


def test_duckduckgo_html_is_parsed_without_a_parser():
    results = web_search.parse_duckduckgo(DDG_PAGE)
    assert len(results) == 2
    assert results[0]["url"] == "https://example.com/match"
    assert results[0]["title"] == "نتيجة المباراة"
    assert "الأهلي" in results[0]["snippet"]
    assert results[1]["url"] == "https://example.org/news"


async def test_wikipedia_is_used_when_duckduckgo_fails():
    def handler(request: httpx.Request):
        if "duckduckgo" in request.url.host:
            return httpx.Response(503, text="blocked")
        return httpx.Response(
            200,
            json={
                "query": {
                    "search": [
                        {"title": "القاهرة", "snippet": "<span>عاصمة</span> مصر"}
                    ]
                }
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    results = await web_search.search("القاهرة", client=client)
    await client.aclose()

    assert results[0]["title"] == "القاهرة"
    assert results[0]["url"] == "https://ar.wikipedia.org/wiki/القاهرة"
    assert results[0]["snippet"] == "عاصمة مصر"


async def test_everything_failing_is_an_empty_result_not_an_exception():
    def handler(request: httpx.Request):
        raise httpx.ConnectError("no network")

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    assert await web_search.search("أي حاجة", client=client) == []
    await client.aclose()

    assert web_search.format_for_prompt([]) == ""
    assert web_search.source_line([]) == ""


def test_the_prompt_block_carries_the_link():
    block = web_search.format_for_prompt(
        [{"title": "خبر", "url": "https://example.com/a", "snippet": "ملخص"}]
    )
    assert "https://example.com/a" in block and "خبر" in block
    assert web_search.source_line(
        [{"title": "خبر", "url": "https://example.com/a", "snippet": ""}]
    ) == "المصدر: https://example.com/a"


# ---------------------------------------------------------------------
# Inside a draft
# ---------------------------------------------------------------------


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session


async def test_the_draft_is_grounded_and_shows_the_source(
    db_session, identities, monkeypatch
):
    await seed_connector(db_session, identities)

    calls = []

    # A specific time is a claim the guard only lets through from two
    # independent sources that state it, or from the organisation's own page.
    results = [
        {
            "title": "موعد المباراة",
            "url": "https://example.com/match",
            "snippet": "المباراة الساعة ٨ مساءً",
        },
        {
            "title": "موعد المباراة بتوقيت القاهرة",
            "url": "https://example.org/match",
            "snippet": "المباراة الساعة ٨ مساءً بتوقيت القاهرة",
        },
    ]

    async def fake_search(query, **_kwargs):
        calls.append(query)
        return web_search.SearchOutcome("ok", list(results), providers=["stubbed"])

    monkeypatch.setattr(web_search, "search_outcome", fake_search)

    async def fake_pages(items, **_kwargs):
        return [
            {
                "text": item["snippet"],
                "url": item["url"],
                "context": item["title"],
                "origin": "page",
            }
            for item in items
        ]

    monkeypatch.setattr(web_search, "read_pages", fake_pages)

    client = ScriptedClient("المباراة الساعة ٨ بالليل.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="المباراة امتى؟",
        provider_message_id="wamid.SEARCH1",
    )

    assert result["status"] == "drafted"
    assert len(calls) == 1  # one search, no more
    # The reply names the source by domain; the model was given the full URL.
    assert "example.com" in result["reply"]
    assert "من نتيجة بحث" in result["reply"]
    assert result["reply"].startswith("المباراة الساعة ٨ بالليل")

    sent = client.calls[0][-1].content
    assert "https://example.com/match" in sent


async def test_a_statement_does_not_search(db_session, identities, monkeypatch):
    await seed_connector(db_session, identities)

    calls = []

    async def fake_search(query, **_kwargs):
        calls.append(query)
        return web_search.SearchOutcome("empty", [], providers=["stubbed"])

    monkeypatch.setattr(web_search, "search_outcome", fake_search)

    client = ScriptedClient("تمام يا أحمد.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="أنا وصلت البيت",
        provider_message_id="wamid.SEARCH2",
    )

    assert calls == []


async def test_a_failing_search_still_produces_a_draft(
    db_session, identities, monkeypatch
):
    await seed_connector(db_session, identities)

    async def broken_search(query, **_kwargs):
        raise RuntimeError("search exploded")

    monkeypatch.setattr(web_search, "search_outcome", broken_search)

    client = ScriptedClient("هرد عليك حالاً.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="الطقس بكرة إيه؟",
        provider_message_id="wamid.SEARCH3",
    )

    assert result["status"] == "drafted"
    assert result["reply"] == "هرد عليك حالاً."
    assert "المصدر" not in result["reply"]

"""Serper: نتايج جوجل بمفتاح، بعد الطبقات المجانية، وبحصته اليومية.

١٨ ديسمبر ٢٠٢٦ — الطبقات المجانية بترجّع صفر أو مقالات مالهاش علاقة لسؤال
سعر لابتوب أو سعر دولار. الاختبارات دي بتثبت إن الطلب بيروح لجوجل بسوق مصر
وباللغة العربية، وإن الإعلانات المدفوعة مش بتتحسب مصدر، وإن الحصة بتتقفل.
"""

import httpx
import pytest

from app import search_serper, web_search

REAL_OUTCOME = web_search.search_outcome

SERPER_PAYLOAD = {
    "organic": [
        {"title": "Lenovo IdeaPad Slim 3 سعر ومواصفات في مصر | تسعيرة",
         "link": "https://ts3era.com/lenovo-ideapad-slim-3",
         "snippet": "Lenovo Ideapad Slim 3 سعر ومواصفات في مصر - 42,355 ج.م"},
        {"title": "سعر Lenovo IdeaPad Slim 3 في مصر اليوم",
         "link": "https://connect4techs.com/lenovo-ideapad-slim-3",
         "snippet": "Price: EGP 43,499.00"},
    ],
    "ads": [{"title": "إعلان", "link": "https://ads.example/promo"}],
}


def test_only_organic_results_are_sources():
    results = search_serper.parse(SERPER_PAYLOAD, limit=5)

    assert [item["url"] for item in results] == [
        "https://ts3era.com/lenovo-ideapad-slim-3",
        "https://connect4techs.com/lenovo-ideapad-slim-3",
    ]
    assert "42,355" in results[0]["snippet"]


def test_the_key_can_come_from_the_environment(monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "serper_api_key", "serper-test-key", raising=False)

    assert search_serper.api_key() == "serper-test-key"
    assert search_serper.available() is True


def test_without_a_key_it_is_not_offered(monkeypatch):
    from app.config import settings
    from app import runtime_settings

    monkeypatch.setattr(settings, "serper_api_key", "", raising=False)
    monkeypatch.delenv("KEMET_SERPER_API_KEY", raising=False)
    monkeypatch.setattr(runtime_settings, "cached", lambda key: "")

    assert search_serper.available() is False


async def test_the_request_asks_google_for_egypt_in_arabic(monkeypatch):
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["key"] = request.headers.get("x-api-key")
        seen["body"] = request.read().decode()
        return httpx.Response(200, json=SERPER_PAYLOAD)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        results = await search_serper.search(
            "سعر لابتوب Lenovo IdeaPad Slim 3 في مصر",
            client=client, key="k", spend=False)

    assert results and results[0]["url"].startswith("https://ts3era.com")
    assert seen["url"] == "https://google.serper.dev/search"
    assert seen["key"] == "k"
    assert '"gl":"eg"' in seen["body"].replace(" ", "")
    assert '"hl":"ar"' in seen["body"].replace(" ", "")


async def test_a_spent_budget_stops_the_call(monkeypatch):
    from app import search_budget

    async def _spent(**kwargs):
        return {"allowed": False, "used": 4, "limit": 4, "left": 0}

    monkeypatch.setattr(search_budget, "try_spend", _spent)

    def handler(request):
        raise AssertionError('مايصحش نكلم Serper والحصة خلصت')

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        results = await search_serper.search("سعر لابتوب", client=client, key="k")

    assert results == []


async def test_an_irrelevant_free_set_escalates_to_google(monkeypatch):
    """السؤال اللي المجاني فشل فيه بيروح لجوجل قبل ما نستسلم."""
    from app import search_serper as serper_module

    async def free(query, *, client=None):
        return [{"title": "آيفون 7", "url": "https://ar.wikipedia.org/wiki/آيفون_7",
                 "snippet": "آيفون 7 هاتف من أبل."}]

    async def paid(query, *, client=None, **kwargs):
        return search_serper.parse(SERPER_PAYLOAD)

    monkeypatch.setattr(web_search, "PROVIDERS", (("free", free),))
    monkeypatch.setattr(web_search, "query_variants", lambda q, extended=False: ["استعلام"])
    monkeypatch.setattr(serper_module, "available", lambda: True)
    monkeypatch.setattr(serper_module, "search", paid)

    async with httpx.AsyncClient(transport=httpx.MockTransport(
            lambda request: httpx.Response(200, text=""))) as client:
        outcome = await REAL_OUTCOME("سعر لابتوب Lenovo IdeaPad Slim 3 في مصر",
                                     client=client, relevant=True)

    assert outcome.status == "ok"
    assert outcome.results[0]["url"].startswith("https://ts3era.com")
    assert "serper" in outcome.providers

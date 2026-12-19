"""النتيجة المجانية اللي مش بتجاوب ماتقفلش طريق الطبقة اللي بعدها.

١٨ ديسمبر ٢٠٢٦ — قياس حي: سؤال «سعر لابتوب Lenovo IdeaPad Slim 3 في مصر»
وسؤال سعر الدولار رجعوا «دورت وملقيتش مصدر واضح»، وويكيبيديا كانت بترجّع
مقالات مالهاش علاقة (آيفون ٧ لسؤال عن آيفون ١٦). النتيجة دي كانت بتتسجل
كاحتياطي وترجع على طول، فطبقة Tavily مااتسألتش خالص.
"""

from types import SimpleNamespace

import httpx
import pytest

from app import search_tavily, web_search

# السويت كلها بتستبدل البحث بنتيجة فاضية؛ الاختبار ده بيمتحن السلسلة نفسها.
REAL_OUTCOME = web_search.search_outcome


def _client(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def _run(monkeypatch, *, free_results, paid_results, question='سعر لابتوب Lenovo في مصر'):
    calls = []

    async def free(query, *, client=None):
        calls.append(('free', query))
        return list(free_results)

    async def paid(query, *, client=None, **kwargs):
        calls.append(('paid', query))
        return list(paid_results)

    monkeypatch.setattr(web_search, 'PROVIDERS', (('free', free),))
    monkeypatch.setattr(web_search, 'query_variants', lambda q, extended=False: ['استعلام واحد'])
    monkeypatch.setattr(search_tavily, 'available', lambda: True)
    monkeypatch.setattr(search_tavily, 'search', paid)

    async with _client(lambda request: httpx.Response(200, text='')) as client:
        outcome = await REAL_OUTCOME(question, client=client, relevant=True)
    return outcome, calls


IRRELEVANT = [{'title': 'آيفون 7', 'url': 'https://ar.wikipedia.org/wiki/آيفون_7',
               'snippet': 'آيفون 7 هاتف من أبل.'}]
RELEVANT = [{'title': 'Lenovo IdeaPad Slim 3 price in Egypt',
             'url': 'https://shop.example/lenovo-ideapad-slim-3',
             'snippet': 'Lenovo IdeaPad Slim 3 سعره 21,999 جنيه في مصر.'}]


async def test_irrelevant_free_results_still_ask_the_paid_layer(monkeypatch):
    outcome, calls = await _run(monkeypatch, free_results=IRRELEVANT, paid_results=RELEVANT)

    assert ('paid', 'استعلام واحد') in calls, calls
    assert outcome.status == 'ok'
    assert outcome.results[0]['url'].startswith('https://shop.example')
    assert 'tavily' in outcome.providers


async def test_a_free_result_that_answers_does_not_spend_the_paid_layer(monkeypatch):
    outcome, calls = await _run(monkeypatch, free_results=RELEVANT, paid_results=RELEVANT)

    assert calls == [('free', 'استعلام واحد')], calls
    assert outcome.status == 'ok' and outcome.results[0]['url'].startswith('https://shop.example')


async def test_the_irrelevant_set_is_kept_when_the_paid_layer_finds_nothing(monkeypatch):
    outcome, calls = await _run(monkeypatch, free_results=IRRELEVANT, paid_results=[])

    assert ('paid', 'استعلام واحد') in calls, calls
    assert outcome.status == 'ok'
    assert outcome.results[0]['url'].startswith('https://ar.wikipedia.org')

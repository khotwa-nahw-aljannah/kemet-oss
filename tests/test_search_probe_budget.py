"""A probe search must not spend the student's daily search budget.

The acceptance probes asked the live chat the same two questions again and
again, and every one of them took a paid search out of the four the student
has that day. A guard our own checks keep tripping is a guard that lies.
"""

import httpx

from app import search_serper, web_search

# السويت بتحط بديل للبحث عشان مفيش شبكة في الاختبارات؛ هنا عايزين السلسلة
# الحقيقية نفسها.
REAL_OUTCOME = web_search.search_outcome


def _client():
    return httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, text=""))
    )


def _serper_spy(seen):
    async def fake(query, *, client=None, limit=5, key=None, spend=True,
                   product="kemet"):
        seen["spend"] = spend
        seen["limit"] = limit
        return [{"title": "Lenovo IdeaPad Slim 3", "url": "https://2b.com.eg/x",
                 "snippet": "43,499 ج.م"}]

    return fake


async def test_a_probe_search_does_not_spend_the_budget(monkeypatch):
    seen = {}
    monkeypatch.setattr(web_search, "search_outcome", REAL_OUTCOME)
    monkeypatch.setattr(search_serper, "search", _serper_spy(seen))
    monkeypatch.setattr(search_serper, "available", lambda: True)
    async with _client() as client:
        await web_search.search_outcome(
            "سعر لابتوب Lenovo IdeaPad Slim 3 في مصر", client=client, exempt=True
        )
    assert seen["spend"] is False


async def test_a_real_question_still_spends_it(monkeypatch):
    seen = {}
    monkeypatch.setattr(web_search, "search_outcome", REAL_OUTCOME)
    monkeypatch.setattr(search_serper, "search", _serper_spy(seen))
    monkeypatch.setattr(search_serper, "available", lambda: True)
    async with _client() as client:
        await web_search.search_outcome(
            "سعر لابتوب Lenovo IdeaPad Slim 3 في مصر", client=client
        )
    assert seen["spend"] is True


async def test_a_question_that_uses_up_the_free_attempts_still_asks_the_paid_layer(monkeypatch):
    """سؤال السعر كان بيخلص سقف المحاولات المجانية ويرجع قبل الطبقة اللي بمفتاح."""
    seen = {}
    monkeypatch.setattr(web_search, "search_outcome", REAL_OUTCOME)
    monkeypatch.setattr(search_serper, "search", _serper_spy(seen))
    monkeypatch.setattr(search_serper, "available", lambda: True)
    async with _client() as client:
        outcome = await web_search.search_outcome(
            "سعر لابتوب Lenovo IdeaPad Slim 3 في مصر", client=client, max_attempts=1
        )
    assert "spend" in seen, "الطبقة اللي بمفتاح مااتسألتش"
    assert outcome.status == "ok"
    assert outcome.results[0]["url"] == "https://2b.com.eg/x"


async def test_a_paid_result_that_does_not_answer_is_still_handed_over(monkeypatch):
    """سؤال اللابتوب: الطبقة رجّعت صفحات من غير جملة سعر، والنتيجة اترمت."""
    seen = {}
    monkeypatch.setattr(web_search, "search_outcome", REAL_OUTCOME)
    monkeypatch.setattr(search_serper, "search", _serper_spy(seen))
    monkeypatch.setattr(search_serper, "available", lambda: True)
    async with _client() as client:
        outcome = await web_search.search_outcome(
            "سعر لابتوب Lenovo IdeaPad Slim 3 في مصر النهاردة؟",
            client=client, max_attempts=1, relevant=True,
        )
    assert "spend" in seen
    assert seen["limit"] == 8, "سؤال رقم لازم يطلب نتايج أكتر"
    assert outcome.results and outcome.results[0]["url"] == "https://2b.com.eg/x"


def test_a_social_post_or_a_storefront_front_page_is_not_a_source():
    """جوجل بيرجّع بوستات فيسبوك وصفحة متجر الرئيسية لسؤال سعر طويل."""
    results = [
        {"title": "بوست", "url": "https://www.facebook.com/shop/posts/1", "snippet": ""},
        {"title": "متجر", "url": "https://dream2000.com/", "snippet": ""},
        {"title": "لينوفو", "url": "https://2b.com.eg/ar/lenovo-ideapad-slim-3-15iru8",
         "snippet": "43,499 ج.م"},
    ]
    kept = web_search._usable_sources(results)
    assert [item["url"] for item in kept] == [
        "https://2b.com.eg/ar/lenovo-ideapad-slim-3-15iru8"
    ]


def test_the_paid_layer_is_asked_without_the_time_words_first():
    """«النهاردة» في آخر السؤال بترجّع بوستات فيسبوك بدل صفحات المتاجر."""
    variants = web_search.query_variants("سعر لابتوب Lenovo IdeaPad Slim 3 في مصر النهاردة؟")
    paid = web_search._paid_queries(variants)

    assert "النهاردة" not in paid[0]
    assert paid[0] == "سعر لابتوب Lenovo IdeaPad Slim 3 في مصر"
    # الصيغ الأصلية بتفضل موجودة كخطة ب
    assert any("النهاردة" in query for query in paid)


async def test_a_number_question_asks_the_paid_layer_first(monkeypatch):
    """الطبقات المجانية مابتجيبش سعر: مابنصرفش ميزانية الرد الأول عليها."""
    seen = {}
    called_free = {"n": 0}

    monkeypatch.setattr(web_search, "search_outcome", REAL_OUTCOME)
    monkeypatch.setattr(search_serper, "search", _serper_spy(seen))
    monkeypatch.setattr(search_serper, "available", lambda: True)

    original = web_search.PROVIDERS
    def counting_provider(query, client=None):
        called_free["n"] += 1
        return []

    async def fake_provider(query, client=None):
        called_free["n"] += 1
        return []

    monkeypatch.setattr(web_search, "PROVIDERS",
                        [(name, fake_provider) for name, _ in original])

    async with _client() as client:
        outcome = await web_search.search_outcome(
            "سعر لابتوب Lenovo IdeaPad Slim 3 في مصر النهاردة؟",
            client=client, relevant=True,
        )

    assert "spend" in seen
    assert called_free["n"] == 0
    assert outcome.results[0]["url"] == "https://2b.com.eg/x"


async def test_a_number_question_keeps_more_paid_results_for_the_gate(monkeypatch):
    """صفحة المتجر اللي فيها السعر مابتبقاش دايمًا أول تلاتة."""
    async def many(query, *, client=None, limit=5, key=None, spend=True,
                   product="kemet"):
        return [{"title": f"t{i}", "url": f"https://shop{i}.com.eg/p/{i}",
                 "snippet": "سعر"} for i in range(1, 9)]

    monkeypatch.setattr(web_search, "search_outcome", REAL_OUTCOME)
    monkeypatch.setattr(search_serper, "search", many)
    monkeypatch.setattr(search_serper, "available", lambda: True)

    async with _client() as client:
        outcome = await web_search.search_outcome(
            "سعر لابتوب Lenovo IdeaPad Slim 3 في مصر النهاردة؟",
            client=client, relevant=True,
        )
    assert len(outcome.results) == web_search.PAID_RESULTS_LIMIT

"""A price answer that compares like with like, and reaches the publisher.

The replay of his question on the live build answered honestly because two
tiers of the same subscription counted as "sources disagree", and because the
search never reached the publisher's own Egypt page. These tests hold both
fixes: the comparison, and the official page read.
"""

import httpx

from app import web_search
from app.brain import sourcing

QUESTION = "بكام اشتراك يوتيوب بريميوم؟"
# The suite stubs the search so no test touches the network; this one holds
# the real function.
REAL_OUTCOME = web_search.search_outcome
OFFICIAL = "https://www.youtube.com/premium?gl=EG&hl=ar"


def _sentence(text, url="https://example.com/a", title="سعر يوتيوب بريميوم"):
    # Only the page fetched as the publisher's own page for the product is
    # official; the domain alone never makes a source official.
    origin = "official" if url == OFFICIAL else "page"
    return {"text": text, "url": url, "context": title, "origin": origin}


def test_two_tiers_of_one_subscription_are_not_a_disagreement():
    accepted = sourcing.sources_that_answer(
        QUESTION,
        [
            _sentence("سعر اشتراك يوتيوب بريميوم العائلي في مصر ٢٢٩.٩٩ جنيه شهريًا."),
            _sentence("سعر اشتراك يوتيوب بريميوم في مصر ١١٤.٩٩ جنيه شهريًا.", url=OFFICIAL),
            _sentence("سعر اشتراك يوتيوب بريميوم الفردي في مصر ١١٤.٩٩ جنيه شهريًا."),
        ],
    )

    # The family row is a different tier, so it never reaches the answer at
    # all: a plain question takes the plain figure.
    assert all("٢٢٩.٩٩" not in source.sentence for source in accepted)
    assert sourcing.disagreement(accepted) == []
    answer = sourcing.number_answer(QUESTION, accepted)
    assert "١١٤.٩٩" in answer
    assert "٢٢٩.٩٩" not in answer


def test_the_same_money_in_two_currencies_is_not_a_disagreement():
    accepted = sourcing.sources_that_answer(
        QUESTION,
        [
            _sentence("سعر اشتراك يوتيوب بريميوم في مصر ١١٤.٩٩ جنيه شهريًا."),
            _sentence("سعر اشتراك يوتيوب بريميوم في مصر ١١٤.٩٩ جنيه (٢.١٣ دولار) شهريًا."),
        ],
    )

    assert sourcing.disagreement(accepted) == []


def test_a_yearly_figure_matches_the_same_monthly_figure():
    accepted = sourcing.sources_that_answer(
        QUESTION,
        [
            _sentence("سعر اشتراك يوتيوب بريميوم في مصر ١١٤.٩٩ جنيه شهريًا."),
            _sentence("سعر اشتراك يوتيوب بريميوم في مصر ١٣٧٩.٨٨ جنيه سنويًا."),
        ],
    )

    assert sourcing.disagreement(accepted) == []


def test_one_reseller_is_still_not_the_price():
    accepted = sourcing.sources_that_answer(
        QUESTION,
        [_sentence("يبدأ سعر اشتراك يوتيوب بريميوم مصر من 35 جنيه شهريًا.")],
    )

    assert accepted
    assert sourcing.answer_allowed(None, accepted, publisher_known=False) is False
    assert sourcing.number_answer(QUESTION, accepted) == ""


def test_the_official_page_carries_the_answer_and_outranks_a_reseller():
    accepted = sourcing.sources_that_answer(
        QUESTION,
        [
            _sentence("سعر اشتراك يوتيوب بريميوم في مصر ٣٥ جنيه شهريًا.", url="https://aiblaraby.com/x"),
            _sentence("سعر اشتراك يوتيوب بريميوم في مصر ١١٤.٩٩ جنيه شهريًا.", url=OFFICIAL),
        ],
    )

    answer = sourcing.number_answer(QUESTION, accepted)

    assert "١١٤.٩٩" in answer
    assert "٣٥" not in answer
    assert "المصدر الرسمي: youtube.com" in answer


def test_the_official_page_is_known_for_a_price_question():
    pages = web_search.official_price_pages(QUESTION)

    assert pages and pages[0].startswith("https://www.youtube.com/premium")
    assert "gl=EG" in pages[0]
    assert web_search.official_price_pages("عامل إيه؟") == []


def test_the_query_shapes_include_site_operators_and_the_current_year():
    from datetime import datetime
    from zoneinfo import ZoneInfo

    variants = web_search.query_variants(QUESTION, extended=True)
    year = str(datetime.now(ZoneInfo("Africa/Cairo")).year)

    assert any(variant.startswith("site:youtube.com") for variant in variants)
    assert any(year in variant for variant in variants)
    assert not any(
        "site:" in variant
        for variant in web_search.query_variants("عامل إيه؟", extended=True)
    )


async def test_a_site_query_is_not_sent_to_wikipedia(monkeypatch):
    monkeypatch.setenv("KEMET_WEB_SEARCH", "on")
    monkeypatch.setattr(web_search, "search_outcome", REAL_OUTCOME)
    seen = []

    def handler(request):
        seen.append(str(request.url))
        return httpx.Response(200, text="")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        await web_search.search_outcome(
            QUESTION, client=client, extended=True, max_attempts=40
        )

    assert seen
    assert not any("wikipedia.org" in url and "site" in url for url in seen)

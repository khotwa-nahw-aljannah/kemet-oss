"""Evidence that exists and is still not evidence.

Every wrong number he caught today came from a page that existed: a listicle
that copied a promo, an old price, a page selling the thing it priced. The
rule used to be "no source, no number"; these tests make it "bad source, no
number" too, and each one fails on the build before this change.
"""

from app.brain import sourcing

QUESTION = "بكام اشتراك يوتيوب بريميوم؟"


def _source(sentence, url, origin="snippet"):
    return sourcing.AnswerSource(
        sentence=sentence, url=url, domain=sourcing.domain_of(url), origin=origin
    )


def test_an_old_price_does_not_count_even_with_a_second_page_agreeing():
    stale = _source(
        "سعر اشتراك يوتيوب بريميوم في مصر 2023 كان 114.99 جنيه شهريًا.",
        "https://example.com/yt-2023",
    )
    fresh = _source(
        "سعر اشتراك يوتيوب بريميوم في مصر 114.99 جنيه شهريًا.",
        "https://example.org/yt",
    )

    # publisher_known=False so this is the bad-evidence rule talking,
    # not the publisher precondition answering for it.
    assert (
        sourcing.number_answer(QUESTION, [stale, fresh], publisher_known=False) == ""
    )
    assert sourcing.allowed_sources(QUESTION, [stale, fresh]) == []


def test_a_page_that_advertises_the_product_is_not_a_source():
    advert = _source(
        "اشترك في يوتيوب بريميوم في مصر 114.99 جنيه شهريًا، كود خصم لأول شهر.",
        "https://example.com/yt-offer",
    )
    clean = _source(
        "سعر اشتراك يوتيوب بريميوم في مصر 114.99 جنيه شهريًا.",
        "https://example.org/yt",
    )

    assert (
        sourcing.number_answer(QUESTION, [advert, clean], publisher_known=False) == ""
    )


def test_two_price_collectors_agreeing_are_still_not_a_source():
    first = _source(
        "سعر اشتراك يوتيوب بريميوم في مصر 114.99 جنيه شهريًا.",
        "https://bestprice-eg.com/yt",
    )
    second = _source(
        "اشتراك يوتيوب بريميوم في مصر 114.99 جنيه كل شهر.",
        "https://compareplans.net/yt",
    )

    assert (
        sourcing.number_answer(QUESTION, [first, second], publisher_known=False) == ""
    )


def test_two_clean_secondaries_still_answer():
    """The guard must not become a wall: ordinary pages still decide."""
    first = _source(
        "سعر اشتراك يوتيوب بريميوم في مصر 114.99 جنيه شهريًا.",
        "https://example.com/yt",
    )
    second = _source(
        "اشتراك يوتيوب بريميوم في مصر 114.99 جنيه كل شهر.",
        "https://example.org/yt",
    )

    answer = sourcing.number_answer(QUESTION, [first, second], publisher_known=False)

    assert "114.99" in answer or "١١٤.٩٩" in answer


def test_a_law_from_2019_is_not_stale():
    """Age is not decay: a law, a date or a timetable does not go bad."""
    old_law = _source(
        "قانون العمل المصري الصادر سنة 2019 ينص على 21 يوم إجازة سنوية.",
        "https://example.com/labour-law",
    )

    assert sourcing.is_stale(old_law.sentence) is False
    assert sourcing.usable_sources([old_law]) == [old_law]


def test_a_2023_price_and_a_2023_count_are_both_stale():
    price = _source(
        "سعر اشتراك يوتيوب بريميوم في مصر 2023 كان 89 جنيه شهريًا.",
        "https://example.com/yt-2023",
    )
    count = _source(
        "عدد سكان مصر في 2023 حوالي 105 مليون نسمة.",
        "https://example.com/pop-2023",
    )

    assert sourcing.is_stale(price.sentence) is True
    assert sourcing.is_stale(count.sentence) is True


def test_a_plain_page_that_advertises_the_product_is_dropped():
    """The rule is what the page does, not what its domain is called."""
    advert = _source(
        "اشترك الآن في يوتيوب بريميوم في مصر 114.99 جنيه شهريًا.",
        "https://ordinary-news.example/yt",
    )

    assert sourcing.usable_sources([advert]) == []

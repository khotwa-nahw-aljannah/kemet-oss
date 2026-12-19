"""His own caught failures, one test each, named after what he saw.

Every case here is a number he was given wrongly and had to catch himself.
They are not illustrations of a rule; they are the regression suite that
makes the rest of the list safe to touch. If one of these ever passes while
the code is wrong, the suite has stopped doing its job.
"""

from app import web_search
from app.brain import sourcing

YOUTUBE = "بكام اشتراك يوتيوب بريميوم؟"
WATCH_URL = "https://www.youtube.com/watch?v=abc123"
OFFICIAL_URL = "https://www.youtube.com/premium?gl=EG&hl=ar"


def _snippet(text, url):
    return {
        "text": text,
        "url": url,
        "context": "سعر الاشتراك",
        "origin": "snippet",
    }


def test_the_35_from_aiblaraby_is_never_the_price():
    """He caught 35 for YouTube Premium. It came from a page that copied a promo."""
    accepted = sourcing.sources_that_answer(
        YOUTUBE,
        [
            _snippet(
                "سعر اشتراك يوتيوب بريميوم في مصر 35 جنيه شهريًا.",
                "https://aiblaraby.com/youtube-premium-price",
            ),
            _snippet(
                "اشتراك يوتيوب بريميوم في مصر 35 جنيه كل شهر.",
                "https://www.reseller-example.com/yt",
            ),
        ],
    )

    assert sourcing.number_answer(YOUTUBE, accepted, publisher_known=False) == ""
    assert "35" not in sourcing.number_answer(YOUTUBE, accepted)


def test_a_youtube_watch_url_is_never_labelled_the_publisher():
    """He caught a video page carrying the official label."""
    source = sourcing.sources_that_answer(
        YOUTUBE,
        [_snippet("سعر اشتراك يوتيوب بريميوم في مصر 35 جنيه شهريًا.", WATCH_URL)],
    )

    assert source, "the sentence is still readable, just not official"
    assert all(not item.official for item in source)
    assert all(item.domain != "youtube.com" or not item.official for item in source)
    assert sourcing.number_answer(YOUTUBE, source) == ""


def test_the_family_tier_does_not_answer_a_plain_question():
    """He asked for the price and was given the family plan's price."""
    accepted = sourcing.sources_that_answer(
        YOUTUBE,
        [
            _snippet(
                "سعر اشتراك يوتيوب بريميوم العائلي في مصر ٢٢٩.٩٩ جنيه شهريًا.",
                OFFICIAL_URL,
            ),
            _snippet(
                "سعر اشتراك يوتيوب بريميوم العائلي في مصر ٢٢٩.٩٩ جنيه شهريًا.",
                "https://example.org/yt-family",
            ),
        ],
    )

    assert all("٢٢٩.٩٩" not in item.sentence for item in accepted)
    assert "٢٢٩.٩٩" not in sourcing.number_answer(YOUTUBE, accepted)


def test_a_struck_through_old_price_is_not_the_price():
    """He caught an old figure that was shown crossed out next to the new one."""
    sentence = "كان ١٣٠ جنيه، دلوقتي ١١٠ جنيه شهريًا."

    current = web_search._current_price_only(sentence)
    assert "١١٠" in current
    assert "١٣٠" not in current

    # With no new price to take, there is no price: never the old one.
    assert web_search._current_price_only("كان ١٣٠ جنيه شهريًا.") == ""


def test_two_resellers_agreeing_on_a_promo_are_not_the_price():
    """Two pages carrying the same discount is one promotion, not two sources."""
    accepted = sourcing.sources_that_answer(
        YOUTUBE,
        [
            _snippet(
                "سعر اشتراك يوتيوب بريميوم في مصر 35 جنيه شهريًا، كود خصم لأول شهر.",
                "https://first-example.com/yt",
            ),
            _snippet(
                "اشتراك يوتيوب بريميوم في مصر 35 جنيه كل شهر، عرض خاص.",
                "https://second-example.org/yt",
            ),
        ],
    )

    assert sourcing.number_answer(YOUTUBE, accepted, publisher_known=False) == ""

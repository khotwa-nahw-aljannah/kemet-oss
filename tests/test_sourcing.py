"""Relevance, not presence.

He asked the Egypt price of YouTube Premium and got 7.99 dollars, because the
number existed in the results and the guard only asked whether it existed.
These tests hold the three conditions that make a sentence a source, and the
rules about what a reply may say about its sources.
"""

from app.brain import sourcing


EGYPT_SENTENCE = "سعر اشتراك يوتيوب بريميوم في مصر ١١٤.٩٩ جنيه شهريًا."
US_SENTENCE = "YouTube Premium costs $13.99 a month in the US."


def _snippet(text, url="https://example.com/a", title="يوتيوب بريميوم"):
    return {"text": text, "url": url, "context": title, "origin": "snippet"}


def test_the_question_profile_knows_the_product_the_market_and_the_period():
    profile = sourcing.question_profile("بكام اشتراك يوتيوب بريميوم في الشهر؟")

    assert "يوتيوب" in profile.product_tokens
    assert "بريميوم" in profile.product_tokens
    assert "بكام" not in profile.product_tokens
    assert profile.locale == "eg"  # a price always belongs to a market
    assert profile.period == "month"
    assert profile.intent == "price"


def test_a_named_country_overrides_the_default_market():
    profile = sourcing.question_profile("بكام اشتراك يوتيوب بريميوم في السعودية؟")

    assert profile.locale == "sa"


def test_a_us_price_is_not_a_source_for_an_egypt_question():
    accepted = sourcing.sources_that_answer(
        "بكام اشتراك يوتيوب بريميوم؟", [_snippet(US_SENTENCE)]
    )

    assert accepted == []


def test_an_egyptian_sentence_for_the_same_product_is_a_source():
    accepted = sourcing.sources_that_answer(
        "بكام اشتراك يوتيوب بريميوم؟", [_snippet(EGYPT_SENTENCE)]
    )

    assert [item.sentence for item in accepted] == [EGYPT_SENTENCE]
    assert accepted[0].domain == "example.com"


def test_a_different_product_is_not_a_source():
    accepted = sourcing.sources_that_answer(
        "بكام اشتراك يوتيوب بريميوم؟",
        [
            _snippet(
                "سعر اشتراك نتفليكس في مصر ١٦٥ جنيه شهريًا.",
                title="سعر نتفليكس",
            )
        ],
    )

    assert accepted == []


def test_a_yearly_figure_does_not_answer_a_monthly_question():
    accepted = sourcing.sources_that_answer(
        "بكام اشتراك يوتيوب بريميوم في الشهر؟",
        [_snippet("سعر اشتراك يوتيوب بريميوم في مصر ١١٤٩ جنيه سنويًا.")],
    )

    assert accepted == []


def test_a_question_with_no_period_accepts_either():
    accepted = sourcing.sources_that_answer(
        "بكام اشتراك يوتيوب بريميوم؟", [_snippet(EGYPT_SENTENCE)]
    )

    assert len(accepted) == 1


def test_a_sentence_without_a_number_cannot_back_a_number():
    accepted = sourcing.sources_that_answer(
        "بكام اشتراك يوتيوب بريميوم؟",
        [_snippet("اشتراك يوتيوب بريميوم في مصر بقى غالي الفترة اللي فاتت.")],
    )

    assert accepted == []


def test_the_page_title_counts_as_context_for_the_product():
    """A page about the product can say "الاشتراك" without repeating its name."""
    accepted = sourcing.sources_that_answer(
        "بكام اشتراك يوتيوب بريميوم؟",
        [
            {
                "text": "الاشتراك في مصر ١١٤.٩٩ جنيه شهريًا.",
                "url": "https://example.com/youtube-premium",
                "context": "سعر يوتيوب بريميوم",
                "origin": "page",
            }
        ],
    )

    assert len(accepted) == 1


def test_the_source_line_names_the_domain_the_sentence_came_from():
    accepted = sourcing.sources_that_answer(
        "بكام اشتراك يوتيوب بريميوم؟",
        [_snippet(EGYPT_SENTENCE, url="https://www.youtube.com/premium-eg")],
    )

    assert sourcing.source_line(accepted) == "المصدر: youtube.com"
    assert sourcing.domains(accepted) == ["youtube.com"]


def test_the_code_built_answer_quotes_the_accepted_sentence_and_its_domain():
    """Two independent secondaries answer only when no publisher can be found."""
    shahid = sourcing.sources_that_answer(
        "بكام اشتراك شاهد بريميوم في مصر؟",
        [
            _snippet(
                "\u0633\u0639\u0631 \u0627\u0634\u062a\u0631\u0627\u0643 \u0634\u0627\u0647\u062f \u0628\u0631\u064a\u0645\u064a\u0648\u0645 \u0641\u064a \u0645\u0635\u0631 ١١٤.٩٩ \u062c\u0646\u064a\u0647 \u0634\u0647\u0631\u064a\u064b\u0627.",
                url="https://example.com/shahid",
            ),
            _snippet(
                "\u0627\u0634\u062a\u0631\u0627\u0643 \u0634\u0627\u0647\u062f \u0628\u0631\u064a\u0645\u064a\u0648\u0645 \u0641\u064a \u0645\u0635\u0631 ١١٤.٩٩ \u062c\u0646\u064a\u0647 \u0643\u0644 \u0634\u0647\u0631.",
                url="https://example.org/shahid",
            ),
        ],
    )

    answer = sourcing.number_answer("بكام اشتراك شاهد بريميوم في مصر؟", shahid, publisher_known=False)

    assert "١١٤.٩٩" in answer
    assert "example.com" in answer and "example.org" in answer


def test_a_source_the_reply_names_that_is_not_the_accepted_one_is_dropped():
    accepted = sourcing.sources_that_answer(
        "بكام اشتراك يوتيوب بريميوم؟",
        [_snippet(EGYPT_SENTENCE, url="https://www.youtube.com/premium-eg")],
    )

    kept, dropped = sourcing.strip_foreign_sources(
        "السعر ١١٤.٩٩ جنيه حسب statista.com. وهو موجود على youtube.com.", accepted
    )

    assert "statista.com" in dropped
    assert "statista.com" not in kept
    assert "youtube.com" in kept


def test_asking_dar_al_ifta_about_a_subscription_price_is_dropped():
    kept, dropped = sourcing.strip_ask_someone_else(
        "السعر ١١٤.٩٩ جنيه. لو عايز تفاصيل أكتر اسأل دار الإفتاء أو شوف الموقع الرسمي."
    )

    assert "الإفتاء" not in kept
    assert "١١٤.٩٩" in kept
    assert dropped


def test_a_normal_offer_to_look_is_not_a_deflection():
    line = "مش متأكد من الرقم ده. تحب أدور وأرجعلك بالمصدر؟"

    kept, dropped = sourcing.strip_ask_someone_else(line)

    assert kept == line
    assert dropped == []


def test_a_word_that_contains_an_ask_verb_is_not_a_deflection():
    kept, _ = sourcing.strip_ask_someone_else("لو تشوف السعر قولي.")

    assert kept == "لو تشوف السعر قولي."

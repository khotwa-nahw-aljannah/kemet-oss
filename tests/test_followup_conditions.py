"""Round thirty-one: a condition is a position, not a word list.

Every case here fails on the batch-30 head b287d86, where «لو دفعته سنة؟»
carries a word of its own and is therefore left alone, and where the pronoun
openers are not a class at all.

The two defects this file pins, both found by measurement rather than by
reading the code:
  * the pronoun opener never fired, because «وانا» arrives as one token while
    the material before it ends in a conjunction. Checking the opener for a
    glued «و» was not enough; the leftover conjunction sits in the prefix.
  * the paying verb leaked into the composed question, so «لو كنت بدفع سنة»
    asked for a year of him paying rather than the price of a year.
"""

import pytest

from app.brain import followup


ANCHOR = [{"direction": "inbound", "text": "بكام اشتراك أنغامي؟"}]


@pytest.mark.parametrize(
    "text",
    [
        "وكام وانا بدفع كاش؟",
        "وكام وأنا بدفع كاش؟",
        "وكام انا بدفع كاش؟",
    ],
)
def test_every_spelling_of_the_pronoun_opener_composes(text):
    resolved = followup.resolve(text, ANCHOR)
    assert resolved.subject == "أنغامي", (text, resolved)
    assert "كاش" in resolved.question, (text, resolved)


@pytest.mark.parametrize(
    "text",
    [
        "وكام لو دفعته سنة؟",
        "وكام بس لو دفعت سنة؟",
        "وكام لو كنت بدفع سنة؟",
    ],
)
def test_the_condition_travels_without_the_verb_that_framed_it(text):
    resolved = followup.resolve(text, ANCHOR)
    assert resolved.subject == "أنغامي", (text, resolved)
    assert "سنه" in resolved.question, (text, resolved)
    for verb in ("دفعت", "دفعته", "بدفع", "كنت"):
        assert verb not in resolved.question, (verb, text, resolved.question)


@pytest.mark.parametrize(
    "text",
    ["وكام لو خدته سنة؟", "وكام لو جددت؟", "وكام وانا مشترك من زمان؟"],
)
def test_an_act_the_classes_do_not_hold_asks_back_instead_of_assuming(text):
    resolved = followup.resolve(text, ANCHOR)
    assert resolved.asks_back is True, (text, resolved)
    assert resolved.subject == "أنغامي", (text, resolved)
    assert "أنغامي" in resolved.ask, (text, resolved)


@pytest.mark.parametrize(
    "text",
    ["وكام شامل الضريبة؟", "وكام على طول؟", "وكام للعائلة؟"],
)
def test_the_machinery_of_a_question_still_resolves_from_the_anchor(text):
    resolved = followup.resolve(text, ANCHOR)
    assert resolved.subject == "أنغامي", (text, resolved)
    assert resolved.asks_back is False, (text, resolved)


@pytest.mark.parametrize(
    "text",
    ["بكام اشتراك توليت؟", "وكام لو توليت في السنة؟", "بكام اشتراك فودافون؟", "تمام"],
)
def test_a_name_or_a_filler_is_still_left_alone(text):
    resolved = followup.resolve(text, ANCHOR)
    assert resolved.asks_back is False, (text, resolved)
    assert resolved.subject is None, (text, resolved)

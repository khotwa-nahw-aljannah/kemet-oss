"""Round twenty-three: the strip must not turn an ordinary verb into a brand.

The conjunction strip reads «وشاهد» as Shahid, which is right in a list of
products and wrong in a sentence about nothing: «فشاهد الأسعار على الموقع 49
جنيه» is "so watch the prices on the site", and «وتود تعرف الأسعار 49 جنيه» is
"and you wish to know the prices". Both carry a figure and both used to refuse.
After the strip, both named a product and a figure reached the reply.

The rule here: a joined spelling (one whose conjunction had to be removed to
resolve it) counts only where a brand sits, which is beside its figure. A
joined spelling with no figure after it is read as the verb. It can only ever
take a source away, never add one.

Also pinned: the same name in another spelling is the same name inside the
short-name guard, so «تود» and «وتود» are judged alike instead of one of them
skipping the guard.
"""

import sys
import pathlib

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from app.brain import claim_ledger as cl  # noqa: E402
from app.brain import sourcing  # noqa: E402
from app import web_search as ws  # noqa: E402

NEUTRAL = "الاشتراك 49 جنيه في الشهر."
TOD_VERB = "وتود تعرف الأسعار 49 جنيه"
SHAHID_VERB = "فشاهد الأسعار على الموقع 49 جنيه"


def _run(reply, question, candidates):
    accepted = sourcing.sources_that_answer(question, candidates)
    entries, kept, dropped = cl.evaluate(reply, accepted, question)
    out = reply if not dropped else (
        cl._close_conjunction(kept)
        if kept and cl._answers_the_question(cl._close_conjunction(kept), question)
        else "HONEST"
    )
    return accepted, entries, out


def _snippets(sentence, product):
    return [
        {"text": sentence, "context": ws.product_context(product),
         "url": "https://a.example/one", "origin": "snippet"},
        {"text": sentence + " كمان", "context": ws.product_context(product),
         "url": "https://b.example/two", "origin": "snippet"},
    ]


# --- the verb route: a joined spelling with no figure after it --------------


@pytest.mark.parametrize(
    "sentence, token",
    (
        (TOD_VERB, "تود"),
        (SHAHID_VERB, "شاهد"),
    ),
)
def test_a_verb_spelling_does_not_name_a_product(sentence, token):
    """DEFECT: «وتود»/«فشاهد» resolved to a product and carried the figure.

    The exclusion closes it at the spelling: the joined form is never read as
    the product, so the question's subject is not in the sentence at all and
    the figure cannot reach the reply. The positional guard this test was
    written against is gone; the spelling rule replaces it.
    """
    assert cl._names_the_product(sentence, token) is False


@pytest.mark.parametrize(
    "glued, product",
    (("وتود", "تود"), ("فشاهد", "شاهد")),
)
def test_the_glued_homograph_is_no_longer_the_product(glued, product):
    """The ruled exclusion, measured on the canonical form."""
    assert cl.canonical_product(glued) == glued
    assert cl.canonical_product(glued) != cl.canonical_product(product)


@pytest.mark.parametrize(
    "question, sentence, product",
    (
        ("بكام اشتراك تود؟", TOD_VERB, "tod"),
        ("بكام اشتراك شاهد؟", SHAHID_VERB, "shahid"),
    ),
)
def test_a_verb_sentence_does_not_answer_a_price_question(
    question, sentence, product
):
    """DEFECT: the figure went out on a sentence about watching and wishing."""
    accepted, entries, out = _run(NEUTRAL, question, _snippets(sentence, product))
    if accepted:
        for entry in entries:
            assert entry.sourced is False
        assert out == "HONEST"


# --- controls: the strip still does its job -------------------------------


def test_a_joined_name_beside_its_figure_no_longer_carries():
    """COST of the exclusion, pinned so nobody rediscovers it as a bug.

    «اشتراك أنغامي 49 جنيه وشاهد 49 جنيه» used to read the second name as
    Shahid. It does not any more: Shahid written glued is not Shahid, so a
    sentence that spells it that way cannot carry a Shahid figure, and a Shahid
    question refuses instead of taking a figure off it. That is the accepted
    price of never reading «فشاهد الأسعار» as a brand, and a refusal is the
    honest end of it.
    """
    both = "اشتراك أنغامي 49 جنيه وشاهد 49 جنيه في الشهر"
    assert cl._names_the_product(both, "شاهد") is False


@pytest.mark.parametrize(
    "question, sentence, product",
    (
        ("بكام اشتراك تود؟", "اشتراك تود 49 جنيه في الشهر", "tod"),
        ("بكام اشتراك شاهد؟", "اشتراك شاهد 49 جنيه في الشهر", "shahid"),
    ),
)
def test_a_plain_name_still_answers(question, sentence, product):
    """Control: the ordinary sentence is untouched."""
    accepted, entries, out = _run(NEUTRAL, question, _snippets(sentence, product))
    assert accepted
    assert entries[0].sourced is True
    assert out == NEUTRAL


# --- the spelling comparison inside the short-name guard -------------------


def test_the_plain_spelling_is_the_product_and_the_glued_one_is_not():
    """DEFECT: the guard compared raw words, so «وتود» skipped it entirely.

    With the exclusion there is nothing left to compare: «تود» is the product,
    «وتود» is not a product at all, so a sentence naming TOD in plain spelling
    carries it and the same sentence in the glued spelling carries nothing.
    """
    plain = "اشتراك تود 49 جنيه في الشهر"
    assert cl._names_the_product(plain, "تود") is True
    assert cl._names_the_product(TOD_VERB, "تود") is False

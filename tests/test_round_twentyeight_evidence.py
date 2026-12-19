"""Round twenty-eight: line seven, a figure in a nameless clause is nobody's.

Ruled: a figure whose clause names no product belongs to nobody. This is the
smallest batch that closes the punctuation list without bringing any
positional guard back.

The sentence the reviewer bisected:

    «شاهد وأنغامي: 49 جنيه و79 جنيه»

The names sit in one clause and the prices in the next, which names neither.
Batch twenty-four answered all four claims off it, because the gate has never
asked which name a figure belongs to and the old positional guard's accidental
refusal used to cover for that. The tempting fix is to carry the last name
across the comma; it hands Anghami the 79, since Anghami is the name nearest
the comma, and every wrong figure survives. So the rule refuses instead.

Every assertion here fails on the deployed batch twenty-four (all four claims
sourced, and the 10 increment sourced), and the four pins are green there and
must stay green.
"""

import sys
import pathlib

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from app.brain import claim_ledger as cl  # noqa: E402
from app.brain import sourcing  # noqa: E402
from app import web_search as ws  # noqa: E402

ANGHAMI_Q = "بكام اشتراك أنغامي؟"
SHAHID_Q = "بكام اشتراك شاهد؟"
LIST = "شاهد وأنغامي: 49 جنيه و79 جنيه"
NEUTRAL = "الاشتراك 49 جنيه في الشهر."


def _pair(sentence):
    """Two independent snippets that agree on tier, period and amount."""
    return [
        {"text": sentence, "url": "https://a.example/1", "context": "مقارنة",
         "origin": "snippet"},
        {"text": sentence + " حسب الموقع", "url": "https://b.example/2",
         "context": "مقارنة", "origin": "snippet"},
    ]


def _run(reply, question, candidates):
    accepted = sourcing.sources_that_answer(question, candidates)
    entries, kept, dropped = cl.evaluate(reply, accepted, question)
    return accepted, entries, kept


# --- the defect: a list prices itself in a clause that names nobody --------


@pytest.mark.parametrize(
    "question,reply",
    (
        (ANGHAMI_Q, "اشتراك أنغامي 49 جنيه في الشهر."),
        (ANGHAMI_Q, "اشتراك أنغامي 79 جنيه في الشهر."),
        (SHAHID_Q, "اشتراك شاهد 49 جنيه في الشهر."),
        (SHAHID_Q, "اشتراك شاهد 79 جنيه في الشهر."),
    ),
)
def test_a_figure_in_a_nameless_clause_is_nobody_s(question, reply):
    """DEFECT on batch 24: all four of these sourced."""
    accepted, entries, kept = _run(reply, question, _pair(LIST))
    assert accepted, "the search layer accepted the two snippets"
    assert entries[0].sourced is False
    assert kept == ""


def test_an_increment_in_a_nameless_clause_is_nobody_s():
    """The same line, on the sentence the reviewer ruled it for.

    «وبيزيد 10 جنيه للعائلة» is an increment, not a price, and the clause it
    sits in names no product.
    """
    accepted, entries, kept = _run(
        "اشتراك أنغامي 10 جنيه في الشهر.", ANGHAMI_Q,
        _pair("اشتراك أنغامي 49 جنيه، وبيزيد 10 جنيه للعائلة"),
    )
    assert entries[0].sourced is False
    assert kept == ""


# --- the pins: nothing that answers today may stop answering --------------


def test_pin_a_figure_beside_its_one_name_still_answers():
    accepted, entries, kept = _run(
        "اشتراك أنغامي 49 جنيه في الشهر.", ANGHAMI_Q,
        _pair("اشتراك أنغامي 49 جنيه وسعره للعائلة 59 جنيه"),
    )
    assert entries[0].sourced is True
    assert kept == "اشتراك أنغامي 49 جنيه في الشهر."


def test_pin_a_nameless_official_sentence_still_answers():
    accepted, entries, kept = _run(
        NEUTRAL, SHAHID_Q,
        [{"text": "الاشتراك الشهري 49 جنيه في مصر",
          "url": "https://shahid.mbc.net/ar/subscribe",
          "context": ws.product_context("shahid"), "origin": "official"}],
    )
    assert accepted
    assert entries[0].sourced is True


def test_pin_a_nameless_snippet_still_refuses():
    accepted, entries, kept = _run(
        NEUTRAL, SHAHID_Q,
        [{"text": "الاشتراك 49 جنيه في الشهر", "url": "https://a.example/1",
          "context": "مقارنة", "origin": "snippet"},
         {"text": "سعر الاشتراك 49 جنيه شهريا", "url": "https://b.example/2",
          "context": "مقارنة", "origin": "snippet"}],
    )
    assert entries[0].sourced is False
    assert kept == ""


def test_pin_a_named_sentence_in_its_own_clause_still_answers():
    """A name and its figure in the same clause is untouched by line seven."""
    accepted, entries, kept = _run(
        "اشتراك شاهد 79 جنيه في الشهر.", SHAHID_Q,
        _pair("اشتراك شاهد 79 جنيه في الشهر، وأنغامي 49 جنيه"),
    )
    assert entries[0].sourced is True


# --- the price-list shape: the colon and the comma are transparent ---------


@pytest.mark.parametrize(
    "sentence",
    (
        "اشتراك أنغامي: 49 جنيه في الشهر",
        "اشتراك أنغامي، 49 جنيه في الشهر",
    ),
)
def test_pin_the_price_list_shape_still_answers(sentence):
    """«منتج: السعر» is how a price list is written, not a list of products.

    Batch twenty-eight as first built refused both of these while batch 24
    answered them, because the colon and the comma split the name away from
    the figure. They are transparent when the clause on the other side holds
    only a figure, its currency and a period.
    """
    accepted, entries, kept = _run(
        "اشتراك أنغامي 49 جنيه في الشهر.", ANGHAMI_Q, _pair(sentence)
    )
    assert accepted
    assert entries[0].sourced is True
    assert kept == "اشتراك أنغامي 49 جنيه في الشهر."


def test_the_list_with_two_figures_is_not_the_price_list_shape():
    """The transparency must not reach a clause holding a second figure."""
    accepted, entries, kept = _run(
        "اشتراك أنغامي 49 جنيه في الشهر.", ANGHAMI_Q, _pair(LIST)
    )
    assert entries[0].sourced is False
    assert kept == ""

"""Round twenty-nine: ownership, lines one to four, and the plan line.

Ruled, in the order they apply:

1. A clause naming exactly one product owns every figure in it.
2. Several names before a figure with none of them holding a figure of its own
   between it and the next name: ambiguous, the figure belongs to nobody, every
   claim on it refuses.
3. Otherwise the nearest preceding name owns it, and a claim about another
   product refuses.
4. A joined homograph that no figure follows names nothing.

Plus two shapes that are scrambled rather than nearest, so they refuse too:
prices written before any name, and a clause that puts every name before every
figure. And the plan line: a figure belongs to the plan it is priced for, so a
family figure cannot answer a plain-price claim.

Every case here sources on the deployed batch twenty-eight and refuses now,
except the four green pins at the end, which answer on both.
"""

import sys
import pathlib

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from app.brain import claim_ledger as cl  # noqa: E402
from app.brain import sourcing  # noqa: E402

ANGHAMI_Q = "بكام اشتراك أنغامي؟"
SHAHID_Q = "بكام اشتراك شاهد؟"


def _pair(sentence):
    return [
        {"text": sentence, "url": "https://a.example/1", "context": "مقارنة",
         "origin": "snippet"},
        {"text": sentence + " حسب الموقع", "url": "https://b.example/2",
         "context": "مقارنة", "origin": "snippet"},
    ]


def _run(reply, question, sentence):
    accepted = sourcing.sources_that_answer(question, _pair(sentence))
    entries, kept, dropped = cl.evaluate(reply, accepted, question)
    return entries, kept


# --- line 2: several names before a figure, none of them priced -----------


def test_line2_a_shared_price_belongs_to_neither_name():
    """«شاهد وأنغامي 49 جنيه»: 49 sits behind two names, so it is neither's."""
    for question, reply in (
        (ANGHAMI_Q, "اشتراك أنغامي 49 جنيه في الشهر."),
        (SHAHID_Q, "اشتراك شاهد 49 جنيه في الشهر."),
    ):
        entries, kept = _run(reply, question, "اشتراك شاهد وأنغامي 49 جنيه في الشهر")
        assert entries[0].sourced is False
        assert kept == ""


def test_line2_prices_before_any_name_hand_over_nothing():
    """«49 جنيه لاشتراك أنغامي و79 جنيه لاشتراك شاهد» is scrambled, not nearest."""
    entries, kept = _run(
        "اشتراك أنغامي 79 جنيه في الشهر.", ANGHAMI_Q,
        "49 جنيه لاشتراك أنغامي و79 جنيه لاشتراك شاهد",
    )
    assert entries[0].sourced is False
    assert kept == ""


def test_line2_all_names_before_all_figures_is_ambiguous():
    """«اشتراك شاهد وأنغامي 49 جنيه و79 جنيه»: nearest-name would take 49 wrongly."""
    for question, reply in (
        (ANGHAMI_Q, "اشتراك أنغامي 49 جنيه في الشهر."),
        (ANGHAMI_Q, "اشتراك أنغامي 79 جنيه في الشهر."),
        (SHAHID_Q, "اشتراك شاهد 49 جنيه في الشهر."),
        (SHAHID_Q, "اشتراك شاهد 79 جنيه في الشهر."),
    ):
        entries, kept = _run(
            reply, question, "اشتراك شاهد وأنغامي 49 جنيه و79 جنيه"
        )
        assert entries[0].sourced is False
        assert kept == ""


# --- line 3: nearest preceding name, and only that one --------------------


def test_line3_each_product_keeps_its_own_figure():
    """«شاهد 79 جنيه وأنغامي 49 جنيه»: the 49 is Anghami's and the 79 is not."""
    entries, kept = _run(
        "اشتراك أنغامي 49 جنيه في الشهر.", ANGHAMI_Q,
        "اشتراك شاهد 79 جنيه وأنغامي 49 جنيه في الشهر",
    )
    assert entries[0].sourced is True

    entries, kept = _run(
        "اشتراك أنغامي 79 جنيه في الشهر.", ANGHAMI_Q,
        "اشتراك شاهد 79 جنيه وأنغامي 49 جنيه في الشهر",
    )
    assert entries[0].sourced is False
    assert kept == ""


# --- line 4: a homograph that no figure follows names nothing -------------


def test_line4_a_homograph_verb_does_not_make_the_clause_a_two_name_clause():
    """«وشاهد القنوات» is the verb, so the clause keeps its single product."""
    entries, kept = _run(
        "اشتراك أنغامي 49 جنيه في الشهر.", ANGHAMI_Q,
        "49 جنيه لاشتراك أنغامي وشاهد القنوات",
    )
    assert entries[0].sourced is True


def test_line4_a_homograph_beside_its_figure_takes_its_own():
    """«أنغامي بـ49 وشاهد بـ79»: 49 is Anghami's, 79 is Shahid's."""
    entries, kept = _run(
        "اشتراك أنغامي 49 جنيه في الشهر.", ANGHAMI_Q,
        "أنغامي بـ49 وشاهد بـ79 جنيه",
    )
    assert entries[0].sourced is True

    entries, kept = _run(
        "اشتراك أنغامي 79 جنيه في الشهر.", ANGHAMI_Q,
        "أنغامي بـ49 وشاهد بـ79 جنيه",
    )
    assert entries[0].sourced is False
    assert kept == ""


# --- the plan line --------------------------------------------------------


def test_a_family_figure_does_not_answer_a_plain_price():
    """«وسعره للعائلة 59 جنيه» is the family price, not the plain one."""
    entries, kept = _run(
        "اشتراك أنغامي 59 جنيه في الشهر.", ANGHAMI_Q,
        "اشتراك أنغامي 49 جنيه وسعره للعائلة 59 جنيه",
    )
    assert entries[0].sourced is False
    assert kept == ""


def test_a_family_claim_gets_the_family_figure():
    entries, kept = _run(
        "اشتراك أنغامي للعائلة 59 جنيه في الشهر.", ANGHAMI_Q,
        "اشتراك أنغامي للعائلة 59 جنيه",
    )
    assert entries[0].sourced is True


# --- the pins: the answers that must survive ------------------------------


def test_pin_the_first_figure_in_a_one_name_clause_still_answers():
    entries, kept = _run(
        "اشتراك أنغامي 49 جنيه في الشهر.", ANGHAMI_Q,
        "اشتراك أنغامي 49 جنيه وسعره للعائلة 59 جنيه",
    )
    assert entries[0].sourced is True
    assert kept == "اشتراك أنغامي 49 جنيه في الشهر."


def test_pin_the_price_list_shape_still_answers():
    entries, kept = _run(
        "اشتراك أنغامي 49 جنيه في الشهر.", ANGHAMI_Q,
        "اشتراك أنغامي: 49 جنيه في الشهر",
    )
    assert entries[0].sourced is True

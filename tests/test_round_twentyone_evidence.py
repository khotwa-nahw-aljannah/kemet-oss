"""Round twenty-one, rulings 13 and 14.

Ruling 13: the short-name rule was defeated by the price noun in the clause.
«اشتراك شاهد وي نتفليكس 49 جنيه في الشهر» is "Shahid and Netflix" with a plan
word in it, so «وي» counted as WE and a WE price was sourced and sent. A short
name wedged between product names is the connective: the neighbours decide,
not the price noun.

Ruling 14: «دو» was stripped as a tier word through the "duo" marker, so a Du
question was read as a Duo-plan question and Du's own page could never answer
it. The tier strips the Latin spelling only; «دو» is the brand.
"""

import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from app.brain import claim_ledger as cl  # noqa: E402
from app.brain import sourcing  # noqa: E402
from app import web_search as ws  # noqa: E402

WE_PAGE = "https://www.te.eg/ar/prices"


def _run(reply, question, candidates):
    accepted = sourcing.sources_that_answer(question, candidates)
    entries, kept, dropped = cl.evaluate(reply, accepted, question)
    out = reply if not dropped else (
        cl._close_conjunction(kept)
        if kept and cl._answers_the_question(cl._close_conjunction(kept), question)
        else "HONEST"
    )
    return accepted, entries, out


# --- ruling 13: a short name between two products is "and" -----------------


def test_a_short_name_between_two_products_is_the_connective():
    """DEFECT: the plan word in the clause made the connective name WE."""
    accepted, entries, out = _run(
        "اشتراك وي 49 جنيه في الشهر", "بكام اشتراك وي؟",
        [
            {"text": "اشتراك شاهد وي نتفليكس 49 جنيه في الشهر", "context": "مقارنة",
             "url": "https://a.example/w", "origin": "snippet"},
            {"text": "اشتراك شاهد وي نتفليكس 49 جنيه كل شهر", "context": "مقارنة",
             "url": "https://b.example/w", "origin": "snippet"},
        ],
    )
    assert accepted, "the search layer did accept the two snippets"
    for entry in entries:
        assert entry.sourced is False
    assert out == "HONEST"


def test_the_short_name_beside_its_figure_still_carries():
    """Control: flanked by a plan word and the figure, it is the brand."""
    accepted, entries, out = _run(
        "اشتراك وي 49 جنيه في الشهر", "بكام اشتراك وي؟",
        [{"text": "اشتراك وي 49 جنيه في الشهر", "context": "وي",
          "url": WE_PAGE, "origin": "official"}],
    )
    assert accepted
    assert entries[0].sourced is True
    assert out == "اشتراك وي 49 جنيه في الشهر"


def test_the_latin_short_name_still_carries_anywhere():
    """The Latin branch, asked where it is decided.

    A Latin-only sentence against an Arabic question reaches no candidate
    through the snippet route, and there is no WE publisher page, so an
    end-to-end version of this control could only pass through a hand-built
    page: green over a path production cannot take. The rule it is about is
    the gate's, so this asks the gate.
    """
    assert cl._names_the_product("WE 49 جنيه في الشهر", "we") is True
    assert cl._names_the_product("اشتراك شاهد و وي 49 جنيه في الشهر", "وي") is False


# --- ruling 14: «دو» is the brand, "duo" is the plan ----------------------


def test_the_arabic_word_for_du_is_not_a_tier():
    """DEFECT: the question was read as a Duo-plan question."""
    assert sourcing.tier_of("اشتراك دو 49 جنيه في الشهر") is None
    assert "دو" not in cl._TIER_WORDS


def test_the_latin_duo_is_still_a_tier():
    """Control: the plan word still separates the plans in English."""
    assert sourcing.tier_of("Spotify Duo 49 جنيه في الشهر") == "duo"

"""Round nineteen: a short name is a word too, and the subject is the product.

Ruling 8: «وي» is the connective "and" and «تود» is the verb "you wish", so a
sentence that mentions Shahid and Netflix was carrying a WE price through the
"and" between them. `present` was a bag of tokens, and a two-letter brand
matches anywhere in a bag. A short name now counts only in the Latin spelling,
or in the same clause as the figure and a word that says money or a plan -
where a brand actually sits in a price sentence.

Ruling 9: an Arabic question opens with whatever word it needs, and nineteen
of those openers were becoming the subject - «مش شاهد بكام؟» resolved to «مش»
and refused. The openers are not a list to extend; the rule is that a word the
alias table knows as a product is the subject wherever it sits, and the first
surviving word stands in only when the question names no product at all.

Ruling 11: the two alias tables have to be the same set by construction, not
by discipline. The walk goes over `web_search.PRODUCT_ALIASES` itself, so a
product without a publisher page is covered, and the mutant proves the walk
goes red when one table is edited alone.

Every source here is built the way production builds one.
"""

import sys
import pathlib

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from app.brain import claim_ledger as cl  # noqa: E402
from app.brain import sourcing  # noqa: E402
from app import web_search as ws  # noqa: E402

SHAHID_PAGE = "https://shahid.mbc.net/ar/subscribe"
SHAHID_SENTENCE = "الاشتراك الشهري 49 جنيه في مصر"

WE_PAGE = "https://www.te.eg/ar/prices"
TOD_PAGE = "https://www.tod.tv/ar/prices"


def _run(reply, question, candidates):
    accepted = sourcing.sources_that_answer(question, candidates)
    entries, kept, dropped = cl.evaluate(reply, accepted, question)
    out = reply if not dropped else (
        cl._close_conjunction(kept)
        if kept and cl._answers_the_question(cl._close_conjunction(kept), question)
        else "HONEST"
    )
    return accepted, entries, out


def _official(question, product, sentence, url):
    """The production shape: the page's own product as the context."""
    return _run(
        sentence, question,
        [{
            "text": sentence,
            "url": url,
            "context": ws.product_context(product),
            "origin": "official",
        }],
    )


# --- ruling 8: a short name is a word too ----------------------------------


def test_a_connective_does_not_carry_a_we_price():
    """DEFECT: «وي» between two products carried WE's price for Shahid."""
    question = "بكام اشتراك وي؟"
    candidates = [
        {"text": "شاهد وي نتفليكس 49 جنيه في الشهر", "context": "مقارنة",
         "url": "https://a.example/c"},
        {"text": "شاهد وي نتفليكس 49 جنيه كل شهر", "context": "مقارنة",
         "url": "https://b.example/p"},
    ]
    accepted, entries, out = _run(
        "اشتراك وي 49 جنيه في الشهر", question, candidates
    )
    assert accepted, "the search layer did accept the two snippets"
    for entry in entries:
        assert entry.sourced is False
    assert out == "HONEST"


def test_a_verb_does_not_carry_a_tod_price():
    """DEFECT: «تود» as "you wish" carried TOD's price the same way."""
    accepted, entries, out = _run(
        "اشتراك تود 49 جنيه في الشهر", "بكام اشتراك تود؟",
        [{"text": "تود تشترك في شاهد 49 جنيه في الشهر", "context": "مقارنة",
          "url": "https://a.example/t"},
         {"text": "تود تدفع 49 جنيه في الشهر لشاهد", "context": "مقارنة",
          "url": "https://b.example/t"}],
    )
    assert accepted, "the search layer did accept the two snippets"
    for entry in entries:
        assert entry.sourced is False
    assert out == "HONEST"


def test_the_short_name_next_to_its_figure_still_carries():
    """Control: the guard is where the name sits, not a ban on the product."""
    accepted, entries, out = _run(
        "اشتراك وي 49 جنيه في الشهر", "بكام اشتراك وي؟",
        [{"text": "اشتراك وي 49 جنيه في الشهر", "context": "وي",
          "url": WE_PAGE, "origin": "official"}],
    )
    assert accepted
    assert entries[0].sourced is True
    assert out == "اشتراك وي 49 جنيه في الشهر"


def test_the_latin_spelling_names_the_product_anywhere():
    """The other branch of the rule: no Arabic sentence collides with "WE"."""
    accepted, entries, out = _run(
        "اشتراك وي 49 جنيه في الشهر", "بكام اشتراك وي؟",
        [{"text": "WE 49 جنيه في الشهر", "context": "وي",
          "url": WE_PAGE, "origin": "official"}],
    )
    assert accepted
    assert entries[0].sourced is True


def test_a_long_name_is_judged_wherever_it_appears():
    """Control: the rule is about short names, and Netflix is not one."""
    accepted, entries, out = _run(
        "الاشتراك في نتفليكس 49 جنيه في الشهر.", "بكام اشتراك نتفليكس؟",
        [{"text": "نتفليكس رفعت سعرها. الاشتراك الشهري 49 جنيه في الشهر",
          "context": "مقارنة", "url": "https://a.example/n"},
         {"text": "الاشتراك الشهري 49 جنيه في الشهر، قالت نتفليكس",
          "context": "مقارنة", "url": "https://b.example/n"}],
    )
    assert accepted
    assert entries[0].sourced is True


# --- ruling 9: the subject is the product the question names ---------------


OPENERS = (
    "لم", "لن", "مع", "زي", "هم", "ترى", "اذا", "ازا", "فين", "مين",
    "ولا", "حتى", "غير", "عند", "لحد", "دول", "انت", "احنا", "مش",
)


@pytest.mark.parametrize("opener", OPENERS)
def test_an_opener_is_not_the_subject(opener):
    """DEFECT: the opener became the subject and the page could not match."""
    question = f"{opener} شاهد بكام؟"
    assert cl.question_entity(question) == "شاهد", question


@pytest.mark.parametrize(
    "question",
    ("مش شاهد بكام؟", "فين أرخص اشتراك شاهد؟", "لم شاهد بكام؟"),
)
def test_the_natural_openers_answer_from_the_publishers_page(question):
    accepted, entries, out = _official(
        question, "شاهد", SHAHID_SENTENCE, SHAHID_PAGE
    )
    assert accepted, "the production path would not have produced this source"
    assert entries[0].sourced is True, question
    assert out != "HONEST", question


def test_a_question_naming_no_product_still_takes_its_first_word():
    """Control: the fallback is untouched for a brand the tables do not know."""
    assert cl.question_entity("أنغامي بكام في مصر؟") == "انغامي"


def test_a_question_naming_two_products_has_no_single_page():
    """Ruling 12: either name may win the subject; neither page may answer."""
    question = "أنغامي ولا شاهد؟"
    assert cl.question_entity(question) in ("انغامي", "شاهد")
    claim = cl.build_claim("الاشتراك 49 جنيه في الشهر.", cl.MONEY, question)
    for product in ("shahid", "anghami"):
        assert cl._product_gate(
            claim, "الاشتراك الشهري 49 جنيه في مصر", question,
            web=True, official=True, page_product=ws.product_context(product),
        ) is False, product


# --- ruling 11: the tables are the same set by construction -----------------


def _table_breaks(aliases=None):
    """Every product whose page product does not read as exactly its own name."""
    table = ws.PRODUCT_ALIASES if aliases is None else aliases
    broken = {}
    for key, names in table.items():
        page = cl._page_subject(ws.product_context(key))
        expected = {cl.canonical_product(names[0])}
        if page != expected:
            broken[key] = sorted(page or ())
    return broken


def _ledger_keys_missing(aliases=None):
    """Ledger products the search table cannot join a spelling for."""
    table = ws.PRODUCT_ALIASES if aliases is None else aliases
    known = {cl.canonical_product(names[0]) for names in table.values()}
    return sorted(key for key in cl.PRODUCT_ALIASES if key not in known)


def test_every_product_in_the_search_table_reads_as_one_name():
    """Walks the table itself, so a product without a page is still covered."""
    assert _table_breaks() == {}


def test_the_two_tables_are_the_same_set():
    assert _ledger_keys_missing() == []


def test_a_search_table_product_with_no_ledger_pair_goes_red(monkeypatch):
    """The mutant: a spelling the search table joins alone reads as two names."""
    monkeypatch.setitem(ws.PRODUCT_ALIASES, "deezer", ("ديزر", "deezer"))
    assert _table_breaks() == {"deezer": ["deezer", "ديزر"]}


def test_a_ledger_product_the_search_table_cannot_join_goes_red(monkeypatch):
    """The mutant the other way round: a ledger name no search key can join."""
    monkeypatch.setitem(cl.PRODUCT_ALIASES, "ديزر", ("ديزر", "deezer"))
    assert _ledger_keys_missing() == ["ديزر"]

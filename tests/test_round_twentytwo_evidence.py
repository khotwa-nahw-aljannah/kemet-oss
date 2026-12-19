"""Round twenty-two: the conjunction strip, and the disjunction rule.

Two changes, in the order the ruling asked for them.

1. The strip. Arabic glues the conjunction to the word («وشاهد», «ونتفليكس»),
   so a spelling lookup missed the product. A leading «و» / «أو» / «ف» is
   stripped only when what remains resolves in the alias tables, and a token
   that is itself a known product («وي», «دو») is never stripped.

2. The disjunction rule. «ديزر ولا شاهد؟» names two things and the second one
   is in no table, so the strip cannot help it: a page for Shahid alone is not
   an answer to a question about Shahid and Deezer. When the question carries
   a disjunction or comparison marker, every name it carries is required, with
   no alias filter, minus the words it uses to ask. This can only ever refuse
   more; it never adds a source or a figure, and a one-product question that
   compares prices rather than products is untouched.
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
NEUTRAL = "الاشتراك 49 جنيه في الشهر."


def _run(reply, question, candidates):
    accepted = sourcing.sources_that_answer(question, candidates)
    entries, kept, dropped = cl.evaluate(reply, accepted, question)
    out = reply if not dropped else (
        cl._close_conjunction(kept)
        if kept and cl._answers_the_question(cl._close_conjunction(kept), question)
        else "HONEST"
    )
    return accepted, entries, out


def _official(product, sentence, url):
    return [{"text": sentence, "url": url,
             "context": ws.product_context(product), "origin": "official"}]


SHAHID = _official("shahid", SHAHID_SENTENCE, SHAHID_PAGE)
BOTH = "اشتراك شاهد 49 جنيه وأنغامي 49 جنيه في الشهر"


# --- the strip -------------------------------------------------------------


@pytest.mark.parametrize(
    "glued, bare",
    (
        ("ونتفليكس", "نتفليكس"),
        ("وأنغامي", "أنغامي"),
    ),
)
def test_a_glued_conjunction_is_the_name(glued, bare):
    """DEFECT: the glued spelling resolved to nothing, so the name was lost."""
    assert cl.canonical_product(glued) == cl.canonical_product(bare)


@pytest.mark.parametrize("glued", ("وشاهد", "أوشاهد", "وتود", "فشاهد"))
def test_a_homograph_is_never_joined(glued):
    """The ruled exclusion, and the cost that comes with it.

    «شاهد» is the verb "watch" and «تود» is "you wish", so the glued spelling
    is a coin flip that position cannot settle: the same «وشاهد 49 جنيه» is a
    price in a list and a verb in a sentence. The ruling keeps them out of the
    join entirely. The cost is real and accepted: Shahid written glued is no
    longer Shahid, so a sentence that spells it that way cannot carry a Shahid
    figure. A refusal is the honest end of that, and a wrong figure is not.
    """
    assert cl.canonical_product(glued) == glued
    assert cl.canonical_product(glued) != cl.canonical_product(glued[1:])


@pytest.mark.parametrize("name", ("وي", "دو", "و", "أو"))
def test_a_known_product_is_never_stripped(name):
    """GUARD: a token that is itself a name keeps its spelling."""
    assert cl.canonical_product(name) == name


# --- the disjunction family ------------------------------------------------


@pytest.mark.parametrize(
    "question",
    (
        "ديزر ولا شاهد؟",
        "أمازون ولا شاهد؟",
        "مش شاهد، ديزر بكام؟",
        "شاهد زي ديزر بكام؟",
        "شاهد أغلى من ديزر؟",
        "شاهد أو ديزر؟",
    ),
)
def test_a_question_that_names_two_things_does_not_take_one_page(question):
    """DEFECT: the unknown second name was dropped and Shahid's price sent."""
    accepted, entries, out = _run(NEUTRAL, question, SHAHID)
    if accepted:
        for entry in entries:
            assert entry.sourced is False
        assert out == "HONEST"


def test_the_rule_never_refuses_a_page_that_names_both():
    """Control: the two-name rule adds to the required set, it does not blanket-refuse.

    This control went red under the homograph exclusion, and it was measuring
    the wrong thing: the second name in «شاهد ولا أنغامي؟» comes out of
    `entity_tokens` spelled without the hamza, and the marker branch compared
    that spelling against the alias table's keys, which are canonical. So
    «انغامي» read as a name no table knows, the inverted default refused the
    whole question, and a page that names both products was thrown out. The
    comparison is canonicalised now, which is what this control pins: a
    question that names two known products is answered by a sentence that
    names both.
    """
    accepted, entries, out = _run(BOTH, "شاهد ولا أنغامي؟", [
        {"text": BOTH, "url": "https://a.example/both", "context": "مقارنة",
         "origin": "snippet"},
        {"text": "اشتراك شاهد 49 جنيه وأنغامي 49 جنيه كل شهر",
         "url": "https://b.example/both", "context": "مقارنة",
         "origin": "snippet"},
    ])
    assert accepted, "the search layer did accept the two snippets"
    assert out == BOTH


# --- controls: what must not change ---------------------------------------


def test_a_one_product_question_still_answers():
    """Control: no marker, one name, unchanged."""
    accepted, entries, out = _run(NEUTRAL, "بكام اشتراك شاهد؟", SHAHID)
    assert accepted
    assert entries[0].sourced is True
    assert out == NEUTRAL


@pytest.mark.parametrize(
    "question",
    (
        "فين أرخص اشتراك شاهد؟",
        "أرخص اشتراك شاهد بكام؟",
        "بكام أغلى اشتراك شاهد؟",
        "شاهد بكام في مصر؟",
    ),
)
def test_comparing_prices_is_not_comparing_products(question):
    """Control: these compare prices, not products, and name one thing."""
    accepted, entries, out = _run(NEUTRAL, question, SHAHID)
    assert accepted
    assert entries[0].sourced is True
    assert out == NEUTRAL


# --- the «دو وي» gap: a recorded decision, not an oversight ----------------


def test_du_beside_we_no_longer_names_we_and_the_rule_is_a_list_rule():
    """«دو و وي» used to count وي as named. The neighbour rule closes it.

    Du is in neither table on purpose: «دو» also spells the plan "duo", so
    teaching the tables that it is a brand would let «باقة دو 49 جنيه» source
    a Du figure, and there is no priceable Du page in this app's world. The
    rule instead reads the shape: a short name behind a conjunction whose
    other side is an ordinary word is the second item of a list, whatever the
    first item is. It only ever blocks, and a short name that is not behind a
    conjunction is untouched.
    """
    assert cl._names_the_product("اشتراك دو و وي 49 جنيه", "وي") is False
    assert cl._names_the_product("اشتراك وي 49 جنيه في الشهر", "وي") is True
    assert "du" not in ws.PRODUCT_ALIASES
    assert "du" not in ws.OFFICIAL_PRICE_PAGES


def test_a_we_figure_is_reachable_through_two_snippets():
    """Why the gap above is not inert: WE is sourceable, just not officially.

    WE has no page in OFFICIAL_PRICE_PAGES, so nothing arrives through the
    official route. It is still reachable the other way: two snippets on two
    domains carrying the name and the figure are accepted, and the reply goes
    out with the figure. So a sentence like «اشتراك دو و وي 49 جنيه» can
    carry a WE figure into an answer; the gap is reachable, not theoretical.
    """
    assert "we" not in ws.OFFICIAL_PRICE_PAGES
    sources = [
        {"text": "اشتراك وي 49 جنيه في الشهر",
         "context": ws.product_context("we"),
         "url": "https://a.example/we", "origin": "snippet"},
        {"text": "اشتراك وي 49 جنيه كل شهر",
         "context": ws.product_context("we"),
         "url": "https://b.example/we", "origin": "snippet"},
    ]
    accepted, entries, out = _run(NEUTRAL, "بكام اشتراك وي؟", sources)
    assert accepted
    assert entries[0].sourced is True
    assert out == NEUTRAL

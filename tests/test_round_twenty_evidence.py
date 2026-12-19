"""Round twenty, ruling 12: the required set is every product the question names.

`question_entity` prefers the first product the alias table knows, so a question
naming two products handed the subject to one of them, and the other product's
own page could answer a neutral sentence: «أنغامي ولا شاهد؟» with a Shahid page,
«مش شاهد، أنغامي بكام؟» with the product he excluded, «لو سبوتيفاي غلي، شاهد
بكام؟» with Spotify's page. Every known product the question names is required
now, so a one-product page cannot carry a two-product question, and the page
test stays equality.

The single-product question is untouched, including the words around it: a
place («في مصر»), a plan («بريميوم») and a brand the table does not know are
not products the question names.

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
    return [{
        "text": sentence,
        "url": url,
        "context": ws.product_context(product),
        "origin": "official",
    }]


# --- ruling 12: two products in the question, one page in the answer --------


@pytest.mark.parametrize(
    "question,reply,candidates",
    (
        # New in batch nineteen: the second name won the subject.
        ("أنغامي ولا شاهد؟", "الاشتراك 49 جنيه في الشهر.",
         _official("shahid", SHAHID_SENTENCE, SHAHID_PAGE)),
        # The product he excluded won the subject.
        ("مش شاهد، أنغامي بكام؟", "الاشتراك 49 جنيه في الشهر.",
         _official("shahid", SHAHID_SENTENCE, SHAHID_PAGE)),
        # Pre-existing, same route: the other product's page answered.
        ("لو سبوتيفاي غلي، شاهد بكام؟", "الاشتراك 79 جنيه في الشهر.",
         _official("spotify", "الاشتراك الشهري 79 جنيه في مصر",
                   "https://www.spotify.com/eg-ar/premium/")),
    ),
)
def test_a_question_naming_two_products_refuses_a_one_product_page(
    question, reply, candidates
):
    """DEFECT: one of the two products' pages carried the neutral sentence."""
    accepted, entries, out = _run(reply, question, candidates)
    assert accepted, "the search layer did accept the publisher's sentence"
    assert entries[0].sourced is False
    assert out == "HONEST"


def test_the_required_set_is_every_product_the_question_names():
    claim = cl.build_claim("الاشتراك 49 جنيه في الشهر.", cl.MONEY, "أنغامي ولا شاهد؟")
    assert cl._product_gate(
        claim, SHAHID_SENTENCE, "أنغامي ولا شاهد؟",
        web=True, official=True, page_product=ws.product_context("shahid"),
    ) is False
    assert cl._product_gate(
        claim, SHAHID_SENTENCE, "شاهد بكام؟",
        web=True, official=True, page_product=ws.product_context("shahid"),
    ) is True


# --- the single-product question is untouched ------------------------------


@pytest.mark.parametrize(
    "question",
    (
        "شاهد بكام؟",
        "شاهد بكام في مصر؟",
        "فين أرخص اشتراك شاهد؟",
        "مش شاهد بكام؟",
    ),
)
def test_one_product_still_answers(question):
    accepted, entries, out = _run(
        "الاشتراك في شاهد 49 جنيه في الشهر.", question,
        _official("shahid", SHAHID_SENTENCE, SHAHID_PAGE),
    )
    assert accepted
    assert entries[0].sourced is True, question
    assert out != "HONEST", question


@pytest.mark.parametrize(
    "product,question,sentence,reply,url",
    (
        ("netflix", "الاشتراك في نتفليكس بكام؟", "الاشتراك الشهري 165 جنيه في مصر",
         "الاشتراك 165 جنيه في الشهر.", "https://www.netflix.com/eg/"),
        ("youtube", "بكام اشتراك يوتيوب بريميوم؟", "الاشتراك الشهري 79 جنيه في مصر",
         "الاشتراك 79 جنيه في الشهر.",
         "https://support.google.com/youtube/answer/6307365"),
        ("spotify", "الاشتراك في سبوتيفاي بكام؟", "الاشتراك الشهري 79 جنيه في مصر",
         "الاشتراك 79 جنيه في الشهر.", "https://www.spotify.com/eg-ar/premium/"),
    ),
)
def test_the_publishers_still_carry_their_prices(
    product, question, sentence, reply, url
):
    """A place, a plan and a question word are not products the question names."""
    _, entries, out = _run(reply, question, _official(product, sentence, url))
    assert entries[0].sourced is True, product
    assert out == reply, product


def test_a_brand_the_tables_do_not_know_keeps_its_subject():
    """The fallback: one unknown name is still one subject."""
    assert cl.question_entity("ديزر بكام؟") == "ديزر"
    _, entries, out = _run(
        "الاشتراك في ديزر 49 جنيه في الشهر.", "ديزر بكام؟",
        [
            {"text": "الاشتراك في ديزر 49 جنيه في الشهر.", "context": "مقارنة",
             "url": "https://a.example/d"},
            {"text": "ديزر بتاخد 49 جنيه في الشهر.", "context": "مقارنة",
             "url": "https://b.example/d"},
        ],
    )
    assert entries[0].sourced is True
    assert out == "الاشتراك في ديزر 49 جنيه في الشهر."

"""Round sixteen: the publisher's own page carries its price again.

Round fifteen scoped the official exemption to the subject's own page, but it
compared the page's product as one string. Production hands the gate the alias
join - «نتفليكس netflix» - so the comparison never matched and every product
with an official page lost its price and came back as the honest line. These
tests are the regression: red on the batch-fifteen tree, green here.

Every source in this file is built the way production builds one, through
web_search.product_context and sourcing.sources_that_answer. A hand-written
page product is what let the round-fifteen suite stay green while the live
route refused Netflix, YouTube and Spotify.
"""

import sys
import pathlib
import uuid

import pytest
import pytest_asyncio

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_integration_outbox_flow import seed_connector  # noqa: E402

from app.brain import claim_ledger as cl  # noqa: E402
from app.brain import sourcing  # noqa: E402
from app import web_search as ws  # noqa: E402

E = cl.Evidence

# product key, question, the publisher's own sentence, the neutral reply, url
PUBLISHERS = (
    (
        "netflix",
        "الاشتراك في نتفليكس بكام؟",
        "الاشتراك الشهري 165 جنيه في مصر",
        "الاشتراك 165 جنيه في الشهر.",
        "https://www.netflix.com/eg/",
    ),
    (
        "youtube",
        "الاشتراك في يوتيوب بكام؟",
        "الاشتراك الشهري 79 جنيه في مصر",
        "الاشتراك 79 جنيه في الشهر.",
        "https://support.google.com/youtube/answer/6307365",
    ),
    (
        "spotify",
        "الاشتراك في سبوتيفاي بكام؟",
        "الاشتراك الشهري 79 جنيه في مصر",
        "الاشتراك 79 جنيه في الشهر.",
        "https://www.spotify.com/eg-ar/premium/",
    ),
)


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session


@pytest.fixture
def identities():
    return {
        "owner_id": uuid.uuid4(),
        "account_id": uuid.uuid4(),
        "recipient_id": uuid.uuid4(),
        "outbox_id": uuid.uuid4(),
    }


def _official(product, sentence, url):
    """The production shape: the page's product is the alias join."""
    return [
        {
            "text": sentence,
            "url": url,
            "context": ws.product_context(product),
            "origin": "official",
        }
    ]


def _official_checked(question, product, sentence, url):
    """Build the source the way production does, and prove the page product.

    The assertion is the fixture rule: a source whose page product is not what
    production would put there is not a control, however green it looks.
    """
    accepted = sourcing.sources_that_answer(question, _official(product, sentence, url))
    assert accepted, "the production path would not have produced this source"
    assert accepted[0].page_product == ws.product_context(product)
    return accepted


def _run(reply, question, candidates):
    accepted = sourcing.sources_that_answer(question, candidates)
    entries, kept, dropped = cl.evaluate(reply, accepted, question)
    out = reply if not dropped else (
        cl._close_conjunction(kept)
        if kept and cl._answers_the_question(cl._close_conjunction(kept), question)
        else "HONEST"
    )
    return accepted, entries, out


@pytest.mark.parametrize("product,question,sentence,reply,url", PUBLISHERS)
def test_the_publishers_own_page_carries_its_price(product, question, sentence, reply, url):
    """DEFECT 1: the alias join is the page product, and it has to match."""
    accepted, entries, out = _run(reply, question, _official(product, sentence, url))
    assert accepted, "the production path would not have produced this source"
    assert accepted[0].page_product == ws.product_context(product)
    assert entries[0].sourced is True
    assert out == reply


def test_the_fixture_rule_holds_for_both_shapes():
    """A bare-word page product and the multi-token alias join, both enforced."""
    assert ws.product_context("شاهد") == "شاهد"
    assert ws.product_context("netflix") == "نتفليكس netflix"
    for product, question, sentence, url in (
        ("شاهد", "الاشتراك في شاهد بكام؟", "الاشتراك الشهري 49 جنيه في مصر",
         "https://shahid.mbc.net/ar/subscribe"),
        ("netflix", "الاشتراك في نتفليكس بكام؟", "الاشتراك الشهري 165 جنيه في مصر",
         "https://www.netflix.com/eg/"),
    ):
        accepted = _official_checked(question, product, sentence, url)
        assert accepted[0].page_product == ws.product_context(product)


def test_the_page_product_reaches_the_gate_as_the_alias_join():
    """The fixture rule, asserted: production's page product is the alias join."""
    assert ws.product_context("netflix") == "نتفليكس netflix"
    accepted = sourcing.sources_that_answer(
        "الاشتراك في نتفليكس بكام؟",
        _official("netflix", "الاشتراك الشهري 165 جنيه في مصر", "https://www.netflix.com/eg/"),
    )
    assert accepted[0].page_product == "نتفليكس netflix"


def test_the_alias_join_is_judged_by_its_words():
    """One word of the alias join naming the subject is enough."""
    claim = cl.build_claim(
        "الاشتراك 165 جنيه في الشهر.", cl.MONEY, "الاشتراك في نتفليكس بكام؟"
    )
    assert cl._product_gate(
        claim,
        "الاشتراك الشهري 165 جنيه في مصر",
        "الاشتراك في نتفليكس بكام؟",
        web=True,
        official=True,
        page_product="نتفليكس netflix",
    ) is True


def test_another_products_alias_join_still_carries_nothing():
    """Control: tokens do not make every page match every claim."""
    claim = cl.build_claim(
        "الاشتراك 165 جنيه في الشهر.", cl.MONEY, "الاشتراك في نتفليكس بكام؟"
    )
    assert cl._product_gate(
        claim,
        "الاشتراك الشهري 165 جنيه في مصر",
        "الاشتراك في نتفليكس بكام؟",
        web=True,
        official=True,
        page_product="أنغامي anghami",
    ) is False


def test_round_fifteen_defect_one_is_still_closed():
    """Control: a named other product on the subject's page is refused."""
    accepted, entries, out = _run(
        "الاشتراك في أنغامي 49 جنيه في الشهر.",
        "الاشتراك في شاهد بكام؟",
        [{"text": "الاشتراك الشهري 49 جنيه في الشهر", "url": "https://shahid.mbc.net/ar",
          "context": "شاهد", "origin": "official"}],
    )
    assert entries[0].sourced is False
    assert out == "HONEST"


def test_round_fifteen_defect_two_is_still_closed():
    """Control: a vague subject repeated back by two pages names nothing."""
    _, entries, out = _run(
        "المنصة فيها 40 قناة.",
        "المنصة فيها كام قناة؟",
        [
            {"text": "المنصة فيها 40 قناة.", "context": "أنغامي: المنصة فيها باقات",
             "url": "https://a.example/anghami"},
            {"text": "المنصة فيها 40 قناة كمان.", "context": "دليل المنصات",
             "url": "https://b.example/x"},
        ],
    )
    assert entries[0].sourced is False
    assert out == "HONEST"


def test_the_earlier_rounds_stay_closed():
    """Control: rounds eleven to fifteen are all still refused."""
    cases = [
        ("الاشتراك في شاهد 49 جنيه في الشهر.", "الاشتراك في شاهد بكام؟",
         [{"text": "الاشتراك في نتفليكس 49 جنيه في الشهر.", "context": "مقارنة", "url": "https://a.example/c"},
          {"text": "نتفليكس بتاخد 49 جنيه كل شهر.", "context": "مقارنة", "url": "https://b.example/p"}]),
        ("شاهد فيه 40 قناة.", "شاهد فيه كام قناة؟",
         [{"text": "نتفليكس فيها 40 قناة.", "context": "دليل", "url": "https://a.example/g"},
          {"text": "نتفليكس فيه 40 قناة.", "context": "دليل", "url": "https://b.example/c"}]),
        ("المباراة يوم 8 ديسمبر.", "المباراة امتى؟",
         [{"text": "امتحانك يوم 8 ديسمبر.", "context": "مباراة", "url": "https://a.example/x"},
          {"text": "امتحاناتك يوم 8 ديسمبر.", "context": "مباراة", "url": "https://b.example/y"}]),
        ("الاشتراك في OSN 49 جنيه في الشهر.", "OSN بكام في مصر؟",
         [{"text": "الاشتراك في TOD 49 جنيه في الشهر.", "context": "OSN ولا TOD", "url": "https://a.example/c"},
          {"text": "TOD بتاخد 49 جنيه كل شهر.", "context": "مقارنة", "url": "https://b.example/p"}]),
        ("الاشتراك في أنغامي 49 جنيه في الشهر.", "أنغامي بكام في مصر؟",
         [{"text": "الاشتراك في ديزر 49 جنيه في الشهر.", "context": "أنغامي ولا ديزر", "url": "https://a.example/a"},
          {"text": "ديزر بتاخد 49 جنيه كل شهر.", "context": "مقارنة", "url": "https://b.example/b"}]),
    ]
    for reply, question, cands in cases:
        _, entries, out = _run(reply, question, cands)
        assert entries[0].sourced is False, reply
        assert out == "HONEST", reply


def test_his_own_life_still_answers_and_his_foreign_payment_still_refuses():
    """Control: the his-words route keeps its lax test and its subject test."""
    entries, kept, dropped = cl.evaluate(
        "امتحانك يوم 8 ديسمبر.", (), "امتحاني امتى؟",
        [E("امتحاني يوم 8 ديسمبر", cl.HIS_WORDS)],
    )
    assert entries[0].sourced is True
    entries, kept, dropped = cl.evaluate(
        "بتدفع 49 جنيه في شاهد.", (), "بدفع كام في شاهد؟",
        [E("بدفع 49 جنيه في نتفليكس كل شهر", cl.HIS_WORDS)],
    )
    assert entries[0].sourced is False


@pytest.mark.asyncio(loop_scope="function")
async def test_no_laundering_through_recent_spans(db_session, identities):
    """Control: a context span is not handed back as web evidence."""
    await seed_connector(db_session, identities)
    owner = identities["owner_id"]
    personal = cl.build_claim("بتدفع 49 جنيه في شاهد.", cl.MONEY, "بدفع كام في شاهد؟")
    await cl.record(
        db_session, owner_id=owner, turn_id="turn-r16", surface="whatsapp",
        entries=[cl.LedgerEntry(claim=personal, spans=(cl.SupportSpan("بدفع 49 جنيه في شاهد كل شهر", "context"),))],
    )
    await db_session.commit()
    assert await cl.recent_spans(db_session, owner_id=owner) == []

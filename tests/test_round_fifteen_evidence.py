"""Round fifteen: a page carries only its own product, and a word is not a thing.

The reviewer's two defects, with the expectation the fix has to produce:

1. Shahid's own subscribe page carried a sentence about Anghami's price,
   because the exemption for a neutral official sentence never asked whose
   page it was.
2. «المنصة فيها 40 قناة.» was sourced by two pages saying the same thing about
   an unnamed platform, because the subject word matched itself.

Both are fail-first: they are red on the batch-fourteen tree and green here.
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

E = cl.Evidence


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


def _web(reply, question, candidates):
    accepted = sourcing.sources_that_answer(question, candidates)
    entries, kept, dropped = cl.evaluate(reply, accepted, question)
    out = reply if not dropped else (
        cl._close_conjunction(kept)
        if kept and cl._answers_the_question(cl._close_conjunction(kept), question)
        else "HONEST"
    )
    return accepted, entries, out


def _official_sources(question, sentence, url, product):
    """A source built the way production builds one.

    The page product is never a literal here: it comes from
    web_search.product_context, the alias join the drafting layer puts on the
    candidate. A fixture that hands the gate a page product production never
    produces is not a control, which is exactly how the round-fifteen green
    suite hid a regression that refused every publisher's own page.
    """
    from app import web_search

    candidates = [
        {
            "text": sentence,
            "url": url,
            "context": web_search.product_context(product),
            "origin": "official",
        }
    ]
    accepted = sourcing.sources_that_answer(question, candidates)
    assert accepted, "the production path would not have produced this source"
    # The fixture rule, enforced here so no file can quietly switch back to a
    # hand-built source with a page product production never produces. That is
    # the exact fixture that hid round sixteen's regression.
    expected = web_search.product_context(product)
    assert accepted[0].page_product == expected, (
        "the source carries "
        f"{accepted[0].page_product!r}, production would carry {expected!r}"
    )
    return accepted


SHAHID_PAGE = "https://shahid.mbc.net/ar/subscribe"
SHAHID_SENTENCE = "الاشتراك الشهري 49 جنيه في مصر"


def test_an_official_page_of_another_product_cannot_carry_the_claim():
    """DEFECT 1: Shahid's page said 49, the reply said Anghami costs 49."""
    question = "الاشتراك في شاهد بكام؟"
    accepted = _official_sources(question, SHAHID_SENTENCE, SHAHID_PAGE, "شاهد")
    entries, kept, dropped = cl.evaluate(
        "الاشتراك في أنغامي 49 جنيه في الشهر.", accepted, question
    )
    assert entries[0].sourced is False
    assert entries[0].spans == ()
    assert dropped == ["الاشتراك في أنغامي 49 جنيه في الشهر."]
    assert kept == ""


def test_the_control_the_official_page_should_carry():
    """Control: the same page carries the price when the reply names its product."""
    question = "الاشتراك في شاهد بكام؟"
    accepted = _official_sources(question, SHAHID_SENTENCE, SHAHID_PAGE, "شاهد")
    entries, kept, dropped = cl.evaluate(
        "الاشتراك في شاهد 49 جنيه في الشهر.", accepted, question
    )
    assert entries[0].sourced is True
    assert entries[0].spans[0].domain == "shahid.mbc.net"
    assert kept == "الاشتراك في شاهد 49 جنيه في الشهر."


def test_a_neutral_claim_from_the_subjects_own_page_still_counts():
    """Control: this is what the exemption is for."""
    question = "الاشتراك في شاهد بكام؟"
    accepted = _official_sources(question, SHAHID_SENTENCE, SHAHID_PAGE, "شاهد")
    entries, _, _ = cl.evaluate("الاشتراك 49 جنيه في الشهر.", accepted, question)
    assert entries[0].sourced is True


def test_a_page_for_another_product_cannot_carry_a_neutral_claim():
    """A page labelled with another product carries nothing, even when neutral.

    Built at the gate, because the search layer would not have accepted
    Anghami's page for a Shahid question in the first place: this is the shape
    that arises when a page is read for one question and its sentence reaches
    a claim about another product.
    """
    claim = cl.build_claim(
        "الاشتراك 49 جنيه في الشهر.", cl.MONEY, "الاشتراك في شاهد بكام؟"
    )
    assert cl._product_gate(
        claim,
        "الاشتراك الشهري 49 جنيه في مصر",
        "الاشتراك في شاهد بكام؟",
        web=True,
        official=True,
        page_product="أنغامي anghami",
    ) is False


def test_a_vague_subject_is_not_carried_by_repeating_the_vague_word():
    """DEFECT 2: «المنصة» is a word, not a thing, and nothing named one."""
    accepted, entries, out = _web(
        "المنصة فيها 40 قناة.",
        "المنصة فيها كام قناة؟",
        [
            {"text": "المنصة فيها 40 قناة.", "context": "أنغامي: المنصة فيها باقات",
             "url": "https://a.example/anghami"},
            {"text": "المنصة فيها 40 قناة كمان.", "context": "دليل المنصات",
             "url": "https://b.example/x"},
        ],
    )
    assert len(accepted) == 2
    assert entries[0].sourced is False
    assert out == "HONEST"


def test_a_named_product_still_carries_the_count():
    """Control: the count answers when the sentence says which service has it."""
    _, entries, out = _web(
        "TOD فيها 40 قناة.",
        "TOD فيها كام قناة؟",
        [
            {"text": "TOD فيها 40 قناة.", "context": "TOD", "url": "https://a.example/t"},
            {"text": "TOD فيها 40 قناة كمان.", "context": "TOD", "url": "https://b.example/t"},
        ],
    )
    assert entries[0].sourced is True
    assert out == "TOD فيها 40 قناة."


def test_the_question_subject_requirement_is_load_bearing_for_a_reply_that_names_nothing():
    """Why the deployer added it: a reply with no product is carried by a comparison page."""
    question = "الاشتراك في شاهد بكام؟"
    accepted = sourcing.sources_that_answer(
        question,
        [
            {"text": "الاشتراك في نتفليكس 49 جنيه في الشهر.", "context": "مقارنة شاهد ونتفليكس",
             "url": "https://a.example/c"},
            {"text": "نتفليكس بتاخد 49 جنيه كل شهر.", "context": "أرخص اشتراك شاهد ونتفليكس",
             "url": "https://b.example/p"},
        ],
    )
    entries, kept, dropped = cl.evaluate("الاشتراك 49 جنيه في الشهر.", accepted, question)
    assert entries[0].sourced is False
    assert dropped


def test_a_question_that_names_no_product_does_not_refuse_everything():
    """Control: no subject on either side means the gate stands down, not refuse."""
    entries, kept, dropped = cl.evaluate(
        "الاشتراك 49 جنيه في الشهر.", (), "بكام الاشتراك؟"
    )
    assert entries and entries[0].claim.claim_type == cl.MONEY


def test_the_earlier_rounds_stay_closed():
    """Control: rounds eleven to fourteen are all still refused."""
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
        # Round fourteen: a product outside the alias table must not cross.
        ("الاشتراك في أنغامي 49 جنيه في الشهر.", "أنغامي بكام في مصر؟",
         [{"text": "الاشتراك في ديزر 49 جنيه في الشهر.", "context": "ديزر", "url": "https://a.example/d"},
          {"text": "ديزر بتاخد 49 جنيه كل شهر.", "context": "ديزر", "url": "https://b.example/d"}]),
    ]
    for reply, question, cands in cases:
        _, entries, out = _web(reply, question, cands)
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
        db_session, owner_id=owner, turn_id="turn-r15", surface="whatsapp",
        entries=[cl.LedgerEntry(claim=personal, spans=(cl.SupportSpan("بدفع 49 جنيه في شاهد كل شهر", "context"),))],
    )
    await db_session.commit()
    assert await cl.recent_spans(db_session, owner_id=owner) == []

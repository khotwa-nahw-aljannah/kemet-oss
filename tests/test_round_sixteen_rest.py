"""Round sixteen, the rest: a tier is not a product, and a short name is one.

Ruling 2: publishers price by tier, so «باقة VIP 199 جنيه» is the ordinary
shape of a price sentence. VIP says which plan, not which service, and reading
it as a product made Shahid's own page refuse its own price.

Ruling 3: the extractor dropped every token shorter than three characters, so
«وي» - a real Egyptian product - was invisible and a Shahid page carried a WE
price.

Plus the question that follows from round sixteen's intersection: a page
product naming two services must not carry a claim about either.

Every official source here is built the way production builds one.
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
    return [
        {
            "text": sentence,
            "url": url,
            "context": ws.product_context(product),
            "origin": "official",
        }
    ]


def _run(reply, question, candidates):
    accepted = sourcing.sources_that_answer(question, candidates)
    entries, kept, dropped = cl.evaluate(reply, accepted, question)
    out = reply if not dropped else (
        cl._close_conjunction(kept)
        if kept and cl._answers_the_question(cl._close_conjunction(kept), question)
        else "HONEST"
    )
    return accepted, entries, out


# --- ruling 2: a tier is not a product -------------------------------------


def test_a_tier_word_in_the_page_sentence_does_not_block_the_exemption():
    """DEFECT 2: «باقة VIP 199» was read as naming a product called VIP."""
    accepted, entries, out = _run(
        "باقة شاهد 199 جنيه في الشهر.",
        "باقة شاهد بكام؟",
        [{"text": "باقة VIP 199 جنيه في الشهر", "url": "https://shahid.mbc.net/ar",
          "context": "شاهد", "origin": "official"}],
    )
    assert accepted, "the production path would not have produced this source"
    assert entries[0].sourced is True
    assert out == "باقة شاهد 199 جنيه في الشهر."


def test_the_page_sentence_without_the_tier_still_counts():
    """Control for ruling 2: same page, same figure, no tier word."""
    accepted, entries, out = _run(
        "باقة شاهد 199 جنيه في الشهر.",
        "باقة شاهد بكام؟",
        [{"text": "باقة 199 جنيه في الشهر", "url": "https://shahid.mbc.net/ar",
          "context": "شاهد", "origin": "official"}],
    )
    assert entries[0].sourced is True
    assert out == "باقة شاهد 199 جنيه في الشهر."


def test_a_tier_alone_never_counts_as_naming_a_product():
    """The rule itself, at the gate: VIP is a plan."""
    assert cl._names_a_product("باقة VIP 199 جنيه في الشهر") is False
    assert cl._names_a_product("الاشتراك العائلي 249 جنيه في الشهر") is False
    assert cl._names_a_product("باقة شاهد 199 جنيه في الشهر") is True


# --- ruling 3: a two-letter brand is a brand -------------------------------


def test_a_two_letter_brand_is_visible_to_the_extractor():
    """DEFECT 3: «وي» was dropped for being short."""
    assert cl.entity_tokens("الاشتراك في وي 49 جنيه في الشهر.") == {"وي"}


def test_a_question_can_name_a_two_letter_product():
    assert cl.question_entity("بكام اشتراك وي؟") == "وي"


def test_a_shahid_page_does_not_carry_a_we_price():
    """DEFECT 3, end to end: the claim names WE, the page is Shahid's."""
    accepted, entries, out = _run(
        "الاشتراك في وي 49 جنيه في الشهر.",
        "الاشتراك في شاهد بكام؟",
        [{"text": "الاشتراك الشهري 49 جنيه في الشهر", "url": "https://shahid.mbc.net/ar",
          "context": "شاهد", "origin": "official"}],
    )
    assert accepted, "the production path would not have produced this source"
    assert entries[0].sourced is False
    assert out == "HONEST"


def test_a_we_question_still_answers_from_a_we_page():
    """Control: the same short name carries its own price."""
    accepted, entries, out = _run(
        "الاشتراك في وي 49 جنيه في الشهر.",
        "الاشتراك في وي بكام؟",
        [{"text": "الاشتراك الشهري 49 جنيه في الشهر", "url": "https://we.example/prices",
          "context": ws.product_context("وي"), "origin": "official"}],
    )
    assert accepted
    assert entries[0].sourced is True


# --- the intersection: a page naming two services carries neither ----------


def test_a_page_naming_two_services_carries_neither():
    """Ruling 4: the page test is equality, not intersection."""
    claim = cl.build_claim(
        "الاشتراك 165 جنيه في الشهر.", cl.MONEY, "الاشتراك في نتفليكس بكام؟"
    )
    assert cl._product_gate(
        claim, "الاشتراك الشهري 165 جنيه في مصر", "الاشتراك في نتفليكس بكام؟",
        web=True, official=True, page_product="نتفليكس شاهد",
    ) is False
    # And the same for the subject itself: a page naming Shahid and Netflix
    # does not carry a Shahid claim either.
    shahid = cl.build_claim(
        "الاشتراك 49 جنيه في الشهر.", cl.MONEY, "الاشتراك في شاهد بكام؟"
    )
    assert cl._product_gate(
        shahid, "الاشتراك الشهري 49 جنيه في مصر", "الاشتراك في شاهد بكام؟",
        web=True, official=True, page_product="شاهد نتفليكس",
    ) is False


def test_a_page_naming_only_the_subject_still_carries_it():
    claim = cl.build_claim(
        "الاشتراك 165 جنيه في الشهر.", cl.MONEY, "الاشتراك في نتفليكس بكام؟"
    )
    assert cl._product_gate(
        claim, "الاشتراك الشهري 165 جنيه في مصر", "الاشتراك في نتفليكس بكام؟",
        web=True, official=True, page_product="نتفليكس netflix",
    ) is True


# --- the earlier rounds stay closed ----------------------------------------


def test_the_earlier_rounds_stay_closed():
    cases = [
        ("الاشتراك في شاهد 49 جنيه في الشهر.", "الاشتراك في شاهد بكام؟",
         [{"text": "الاشتراك في نتفليكس 49 جنيه في الشهر.", "context": "مقارنة", "url": "https://a.example/c"},
          {"text": "نتفليكس بتاخد 49 جنيه كل شهر.", "context": "مقارنة", "url": "https://b.example/p"}]),
        ("شاهد فيه 40 قناة.", "شاهد فيه كام قناة؟",
         [{"text": "نتفليكس فيها 40 قناة.", "context": "دليل", "url": "https://a.example/g"},
          {"text": "نتفليكس فيه 40 قناة.", "context": "دليل", "url": "https://b.example/c"}]),
        ("المنصة فيها 40 قناة.", "المنصة فيها كام قناة؟",
         [{"text": "المنصة فيها 40 قناة.", "context": "أنغامي: المنصة فيها باقات",
           "url": "https://a.example/anghami"},
          {"text": "المنصة فيها 40 قناة كمان.", "context": "دليل المنصات",
           "url": "https://b.example/x"}]),
        ("المباراة يوم 8 ديسمبر.", "المباراة امتى؟",
         [{"text": "امتحانك يوم 8 ديسمبر.", "context": "مباراة", "url": "https://a.example/x"},
          {"text": "امتحاناتك يوم 8 ديسمبر.", "context": "مباراة", "url": "https://b.example/y"}]),
    ]
    for reply, question, cands in cases:
        _, entries, out = _run(reply, question, cands)
        assert entries[0].sourced is False, reply
        assert out == "HONEST", reply


@pytest.mark.parametrize(
    "product,question,sentence,reply,url",
    (
        ("netflix", "الاشتراك في نتفليكس بكام؟", "الاشتراك الشهري 165 جنيه في مصر",
         "الاشتراك 165 جنيه في الشهر.", "https://www.netflix.com/eg/"),
        ("youtube", "الاشتراك في يوتيوب بكام؟", "الاشتراك الشهري 79 جنيه في مصر",
         "الاشتراك 79 جنيه في الشهر.", "https://support.google.com/youtube/answer/6307365"),
    ),
)
def test_round_sixteen_still_carries_the_publishers_price(
    product, question, sentence, reply, url
):
    """Control: ruling 1 stays fixed while rulings 2 and 3 land."""
    _, entries, out = _run(reply, question, _official(product, sentence, url))
    assert entries[0].sourced is True
    assert out == reply


def test_his_own_life_still_answers_and_his_foreign_payment_still_refuses():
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
    await seed_connector(db_session, identities)
    owner = identities["owner_id"]
    personal = cl.build_claim("بتدفع 49 جنيه في شاهد.", cl.MONEY, "بدفع كام في شاهد؟")
    await cl.record(
        db_session, owner_id=owner, turn_id="turn-r16b", surface="whatsapp",
        entries=[cl.LedgerEntry(claim=personal, spans=(cl.SupportSpan("بدفع 49 جنيه في شاهد كل شهر", "context"),))],
    )
    await db_session.commit()
    assert await cl.recent_spans(db_session, owner_id=owner) == []

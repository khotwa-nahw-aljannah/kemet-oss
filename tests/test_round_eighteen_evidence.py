"""Round eighteen: the particles are a closed class, and the alias tables agree.

Ruling 6: «ما», «لا», «او», «يا», «كل», «اي», «ان», «قد», «بل», «ثم» are
particles, not products. Left out of the generic list, the opening particle
became the question's subject and Shahid's own page could not match it, so the
most ordinary way he asks a price - «ما هو سعر اشتراك شاهد؟» - came back as the
honest line. «وي» and «دو» stay out: they are products.

Ruling 7: the two alias tables are separate, and a product with a publisher's
page that is missing from the claim alias map is refused silently - the page
product becomes two names and the equality test fails. The lockstep test walks
the publisher pages and proves every one of them collapses to a single name.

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

SHAHID_PAGE = "https://shahid.mbc.net/ar/subscribe"
SHAHID_SENTENCE = "الاشتراك الشهري 49 جنيه في مصر"

# The ways he actually opens a price question about one product.
PARTICLE_QUESTIONS = (
    "ما هو سعر اشتراك شاهد؟",
    "كل الاشتراكات في شاهد بكام؟",
    "او شاهد بكام؟",
    "لا شاهد بكام؟",
    "ان شاهد بكام؟",
    "ما بكام اشتراك شاهد؟",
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


def _official_checked(question, product, sentence, url):
    """The production shape, with the fixture rule asserted."""
    candidates = [
        {
            "text": sentence,
            "url": url,
            "context": ws.product_context(product),
            "origin": "official",
        }
    ]
    accepted = sourcing.sources_that_answer(question, candidates)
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


# --- ruling 6: the particles -----------------------------------------------


@pytest.mark.parametrize("question", PARTICLE_QUESTIONS)
def test_a_question_opening_with_a_particle_still_names_its_product(question):
    """DEFECT: the particle became the subject, so the page could not match."""
    assert cl.question_entity(question) == "شاهد"
    accepted = _official_checked(question, "شاهد", SHAHID_SENTENCE, SHAHID_PAGE)
    entries, kept, dropped = cl.evaluate(
        "الاشتراك في شاهد 49 جنيه في الشهر.", accepted, question
    )
    assert entries[0].sourced is True
    assert kept == "الاشتراك في شاهد 49 جنيه في الشهر."


def test_the_bare_question_still_answers():
    """Control: the plain phrasing, unchanged by this batch."""
    accepted = _official_checked(
        "شاهد بكام؟", "شاهد", SHAHID_SENTENCE, SHAHID_PAGE
    )
    entries, kept, _ = cl.evaluate("الاشتراك في شاهد 49 جنيه في الشهر.", accepted, "شاهد بكام؟")
    assert entries[0].sourced is True


@pytest.mark.parametrize("particle", ("ما", "لا", "او", "يا", "كل", "اي", "ان", "قد", "بل", "ثم"))
def test_every_particle_is_generic(particle):
    assert particle in sourcing._GENERIC


def test_the_two_letter_products_are_not_particles():
    """«وي» and «دو» are products: WE and Du, not filler words."""
    assert "وي" not in sourcing._GENERIC
    assert "دو" not in sourcing._GENERIC
    assert cl.entity_tokens("الاشتراك في وي 49 جنيه في الشهر.") == {"وي"}


# --- ruling 7: the two alias tables agree ----------------------------------


@pytest.mark.parametrize("product", tuple(ws.OFFICIAL_PRICE_PAGES))
def test_every_publisher_page_is_one_name(product):
    """The lockstep: the page has to read as the product, not just as one name."""
    context = ws.product_context(product)
    expected = {cl.canonical_product(ws.PRODUCT_ALIASES[product][0])}
    page = cl._page_subject(context)
    assert page is not None
    assert page == expected, (
        f"{product}'s page product {context!r} reads as {sorted(page)}, not "
        f"{sorted(expected)}: a count of one passes for the wrong product"
    )
    for other, aliases in ws.PRODUCT_ALIASES.items():
        if other == product:
            continue
        theirs = {cl.canonical_product(aliases[0])}
        assert page != theirs, (
            f"{product}'s page reads as {sorted(page)}, which is {other}'s name"
        )


@pytest.mark.parametrize(
    "left,right",
    (("وي", "we"), ("أون", "osn"), ("تود", "tod")),
)
def test_the_latent_pairs_are_one_name(left, right):
    """A product whose page does not exist yet, already one name if it appears."""
    assert cl.canonical_product(left) == cl.canonical_product(right)


# --- the earlier rounds stay closed ----------------------------------------


def test_the_earlier_rounds_stay_closed():
    cases = [
        ("الاشتراك في شاهد 49 جنيه في الشهر.", "شاهد بكام؟",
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
        ("الاشتراك في وي 49 جنيه في الشهر.", "الاشتراك في شاهد بكام؟",
         [{"text": "الاشتراك الشهري 49 جنيه في الشهر", "context": "شاهد",
           "url": "https://shahid.mbc.net/ar", "origin": "official"}]),
    ]
    for reply, question, cands in cases:
        _, entries, out = _run(reply, question, cands)
        assert entries[0].sourced is False, reply
        assert out == "HONEST", reply


def test_the_publishers_price_still_comes_through():
    """Control: rulings 1 to 5 hold through this batch."""
    accepted = _official_checked(
        "ما هو سعر اشتراك نتفليكس؟",
        "netflix",
        "الاشتراك الشهري 165 جنيه في مصر",
        "https://www.netflix.com/eg/",
    )
    entries, kept, _ = cl.evaluate(
        "الاشتراك 165 جنيه في الشهر.", accepted, "ما هو سعر اشتراك نتفليكس؟"
    )
    assert entries[0].sourced is True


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
        db_session, owner_id=owner, turn_id="turn-r18", surface="whatsapp",
        entries=[cl.LedgerEntry(claim=personal, spans=(cl.SupportSpan("بدفع 49 جنيه في شاهد كل شهر", "context"),))],
    )
    await db_session.commit()
    assert await cl.recent_spans(db_session, owner_id=owner) == []

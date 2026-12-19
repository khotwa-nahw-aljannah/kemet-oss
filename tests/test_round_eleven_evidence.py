"""Round ten's ruling, held down: evidence is classified.

Each class may prove only what it can actually prove. His own words prove a
claim about him and never a claim about the world; a source sentence has to
carry the entity and the same attribute as the claim; our own earlier prose
proves nothing, though a span an earlier turn earned may be reused.

The consequence is deliberate: "sourced" gets rare. A rare true sourced claim
is worth more than a common false one, and anything unsourced falls back to
the honest line instead of going out as fact.
"""

from __future__ import annotations

import pytest

from app.brain import claim_ledger, grounding
from app.brain.drafting import BrainService
from app.brain import sourcing
from app.brain.sourcing import AnswerSource
from sqlalchemy import text

from tests.conftest import _database_url  # noqa: F401 - imported for parity
from tests.test_brain_drafting import ScriptedClient, brain_settings
from tests.test_brain_drafting import db_session, identities  # noqa: F401
from tests.test_integration_outbox_flow import seed_connector


def _source(sentence: str, url: str = "https://shahid.mbc.net/ar/subscribe"):
    return AnswerSource(
        sentence=sentence, url=url, domain="shahid.mbc.net", origin="official"
    )


# The five phrasings the reviewer listed, plus one bare question mark. Each of
# them asks; none of them states. The class rule refuses his words for a world
# claim whatever the phrasing, and the shape test refuses them for a personal
# one.
QUESTION_PHRASINGS = (
    "عايز أعرف لو شاهد شغال في مصر",
    "قولي شاهد شغال في مصر ولا لأ",
    "نفسي اعرف شاهد شغال في مصر",
    "شاهد شغال في مصر صح",
    "محتاج أعرف سعر شاهد في مصر",
    "شاهد شغال في مصر؟",
)


@pytest.mark.parametrize("question", QUESTION_PHRASINGS)
async def test_no_phrasing_of_his_question_proves_the_world(
    db_session, identities, question
):
    await seed_connector(db_session, identities)

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-phrasing",
        surface="whatsapp",
        reply="شاهد شغال في مصر.",
        accepted=[],
        question=question,
        evidence=[claim_ledger.Evidence(question, claim_ledger.HIS_WORDS)],
    )

    assert settled == grounding.HONEST_UNCERTAIN
    row = (
        await db_session.execute(
            text("SELECT status FROM kemet_claims WHERE turn_id = :t"),
            {"t": "turn-phrasing"},
        )
    ).mappings().one()
    assert row["status"] == "unsourced"


async def test_a_personal_question_still_proves_nothing_about_him(
    db_session, identities
):
    """The shape test, on the one class where his words are allowed at all."""
    await seed_connector(db_session, identities)
    question = "عايز أعرف امتحاني يوم كام"

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-personal-question",
        surface="whatsapp",
        reply="امتحانك يوم 8 ديسمبر.",
        accepted=[],
        question=question,
        evidence=[claim_ledger.Evidence(question, claim_ledger.HIS_WORDS)],
    )

    assert settled == grounding.HONEST_UNCERTAIN


async def test_no_entity_and_no_personal_marker_is_the_world(
    db_session, identities
):
    """«المنصة فيها 40 قناة.» names nothing, so his words cannot prove it."""
    await seed_connector(db_session, identities)

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-no-marker",
        surface="whatsapp",
        reply="المنصة فيها 40 قناة.",
        accepted=[],
        question="شاهد فيه كام قناة؟",
        evidence=[
            claim_ledger.Evidence(
                "المنصة فيها 40 قناة", claim_ledger.HIS_WORDS
            )
        ],
    )

    assert settled == grounding.HONEST_UNCERTAIN


async def test_a_generic_noun_is_not_a_subject(db_session, identities):
    """A Netflix page cannot certify a Shahid price through «اشتراك».

    The gate does the product match, over the page's own title and snippet,
    and it is the gate's verdict the ledger records. What the ledger changed
    is that «اشتراك» is no longer a subject at all.
    """
    await seed_connector(db_session, identities)
    question = "شاهد بكام في مصر؟"
    candidates = [
        {
            "text": "الاشتراك 165 جنيه في الشهر",
            "title": "خطة نتفليكس الأساسية والسعر الشهري",
            "url": "https://help.netflix.com/ar/node/24926",
            "origin": "official",
        }
    ]
    accepted = sourcing.sources_that_answer(question, candidates)
    assert accepted == []

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-generic",
        surface="whatsapp",
        reply="الاشتراك 165 جنيه في الشهر.",
        accepted=accepted,
        question=question,
        evidence=[],
    )

    assert settled == grounding.HONEST_UNCERTAIN
    assert claim_ledger._subject_key("الاشتراك 165 جنيه في الشهر", question) is None


async def test_a_source_naming_another_product_is_refused(db_session, identities):
    """The real wrong-product case, not a source that already agrees.

    A comparison page states a Netflix price in a sentence the gate accepts;
    it must not certify a Shahid price, while the Shahid page still does.
    """
    await seed_connector(db_session, identities)
    question = "شاهد بكام في مصر؟"
    netflix = AnswerSource(
        sentence="الاشتراك في نتفليكس 49 جنيه في الشهر.",
        url="https://help.netflix.com/ar/node/24926",
        domain="help.netflix.com",
        origin="official",
    )
    shahid = _source("شاهد الشهري 165 جنيه في مصر")

    refused = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-wrong-product",
        surface="whatsapp",
        reply="شاهد 49 جنيه في الشهر.",
        accepted=[netflix],
        question=question,
        evidence=[],
    )
    assert refused == grounding.HONEST_UNCERTAIN

    kept = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-right-product",
        surface="whatsapp",
        reply="شاهد 165 جنيه في الشهر.",
        accepted=[shahid],
        question=question,
        evidence=[],
    )
    assert "165" in kept


async def test_a_date_claim_needs_the_entity_not_only_the_figures(
    db_session, identities
):
    await seed_connector(db_session, identities)

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-date-entity",
        surface="whatsapp",
        reply="المباراة يوم 8 ديسمبر.",
        accepted=[],
        question="شاهد بيعرض مباريات امتى؟",
        evidence=[
            claim_ledger.Evidence(
                "المباراة يوم 8 ديسمبر",
                claim_ledger.WEB,
                url="https://example.test/matches",
            )
        ],
    )

    assert settled == grounding.HONEST_UNCERTAIN


async def test_a_count_claim_needs_the_entity_not_only_the_figures(
    db_session, identities
):
    await seed_connector(db_session, identities)

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-count-entity",
        surface="whatsapp",
        reply="المنصة فيها 40 قناة.",
        accepted=[],
        question="شاهد فيه كام قناة؟",
        evidence=[
            claim_ledger.Evidence(
                "فيه 40 قناة على المنصة",
                claim_ledger.WEB,
                url="https://example.test/channels",
            )
        ],
    )

    assert settled == grounding.HONEST_UNCERTAIN


async def test_our_own_earlier_reply_is_never_evidence(db_session, identities):
    await seed_connector(db_session, identities)

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-own-reply",
        surface="whatsapp",
        reply="شاهد بـ 165 جنيه في الشهر.",
        accepted=[],
        question="شاهد بكام في مصر؟",
        evidence=[
            claim_ledger.Evidence(
                "شاهد بـ 165 جنيه في الشهر.", claim_ledger.OUR_REPLY
            )
        ],
    )

    assert settled == grounding.HONEST_UNCERTAIN


async def test_a_real_earlier_span_is_reused(db_session, identities):
    """A sentence a source really said does not stop being usable."""
    await seed_connector(db_session, identities)

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-span",
        surface="whatsapp",
        reply="شاهد بـ 165 جنيه في الشهر.",
        accepted=[],
        question="شاهد بكام في مصر؟",
        evidence=[
            claim_ledger.Evidence(
                "شاهد الشهري 165 جنيه في مصر",
                claim_ledger.WEB,
                url="https://shahid.mbc.net/ar/subscribe",
            )
        ],
    )

    assert "165" in settled
    row = (
        await db_session.execute(
            text(
                "SELECT c.status, s.source_kind, s.url FROM kemet_claims c"
                " JOIN kemet_claim_spans s ON s.claim_id = c.id"
                " WHERE c.turn_id = :t"
            ),
            {"t": "turn-span"},
        )
    ).mappings().one()
    assert row["status"] == "sourced"
    assert row["source_kind"] == "span"
    assert row["url"] == "https://shahid.mbc.net/ar/subscribe"


async def test_a_span_that_does_not_carry_the_attribute_is_not_reused(
    db_session, identities
):
    """A span recorded for a date cannot prove a price."""
    await seed_connector(db_session, identities)

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-span-wrong",
        surface="whatsapp",
        reply="شاهد بـ 165 جنيه في الشهر.",
        accepted=[],
        question="شاهد بكام في مصر؟",
        evidence=[
            claim_ledger.Evidence(
                "شاهد بيعرض المباراة يوم 8 ديسمبر",
                claim_ledger.WEB,
                url="https://shahid.mbc.net/ar/matches",
            )
        ],
    )

    assert settled == grounding.HONEST_UNCERTAIN


async def test_recent_spans_come_back_from_the_record(db_session, identities):
    """The reuse route works end to end: recorded once, usable next turn."""
    await seed_connector(db_session, identities)
    await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-first",
        surface="whatsapp",
        reply="شاهد بـ 165 جنيه في الشهر.",
        accepted=[_source("شاهد الشهري 165 جنيه في مصر")],
        question="شاهد بكام في مصر؟",
        evidence=[],
    )

    spans = await claim_ledger.recent_spans(
        db_session, owner_id=identities["owner_id"]
    )
    assert any(span.text == "شاهد الشهري 165 جنيه في مصر" for span in spans)

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-second",
        surface="whatsapp",
        reply="شاهد بـ 165 جنيه في الشهر.",
        accepted=[],
        question="شاهد بكام في مصر؟",
        evidence=spans,
    )
    assert "165" in settled


async def test_a_named_fact_does_not_answer_a_price_question(
    db_session, identities
):
    """«شاهد فيه أفلام حلوة.» must not survive as the answer to a price."""
    await seed_connector(db_session, identities)

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-wrong-attribute",
        surface="whatsapp",
        reply="شاهد فيه أفلام حلوة.",
        accepted=[_source("شاهد فيه أفلام حلوة كتير")],
        question="شاهد بكام في مصر؟",
        evidence=[],
    )

    assert settled == grounding.HONEST_UNCERTAIN


async def test_the_evidence_list_carries_no_search_snippets(
    db_session, identities
):
    """A snippet the gate refused is not evidence, so it is never passed in."""
    service = BrainService(
        db_session, settings=brain_settings(), client=ScriptedClient()
    )

    evidence = service._evidence_for(
        inbound_text="شاهد بكام؟",
        owner_name="أحمد",
        memories=[{"content": "بذاكر فيزياء كل يوم الساعة 8"}],
        history=[
            {"direction": "inbound", "text": "شاهد بكام في مصر؟"},
            {"direction": "outbound", "text": "شاهد بـ 13.99 دولار."},
        ],
    )

    kinds = [item.kind for item in evidence]
    assert kinds == [
        claim_ledger.HIS_WORDS,
        claim_ledger.HIS_WORDS,
        claim_ledger.HIS_WORDS,
        claim_ledger.HIS_WORDS,
        claim_ledger.OUR_REPLY,
    ]
    assert all(item.kind != claim_ledger.WEB for item in evidence)


# --- his own spending: the one money claim his words can prove ---


async def test_what_he_pays_is_answered_from_his_own_words(
    db_session, identities
):
    """«بدفع كام في شاهد؟» when he already said what he pays."""
    await seed_connector(db_session, identities)

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-spending",
        surface="whatsapp",
        reply="بدفع 49 جنيه في الشهر.",
        accepted=[],
        question="بدفع كام في شاهد؟",
        evidence=[
            claim_ledger.Evidence(
                "بدفع 49 جنيه في شاهد كل شهر", claim_ledger.HIS_WORDS
            )
        ],
    )

    assert "49" in settled
    row = (
        await db_session.execute(
            text(
                "SELECT c.status, s.source_kind FROM kemet_claims c"
                " JOIN kemet_claim_spans s ON s.claim_id = c.id"
                " WHERE c.turn_id = :t"
            ),
            {"t": "turn-spending"},
        )
    ).mappings().one()
    assert row["status"] == "sourced"
    assert row["source_kind"] == "context"


async def test_the_same_words_do_not_prove_a_price(db_session, identities):
    """The other direction: a price question is about the world."""
    await seed_connector(db_session, identities)

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-spending-world",
        surface="whatsapp",
        reply="شاهد بـ 49 جنيه في الشهر.",
        accepted=[],
        question="شاهد بكام في مصر؟",
        evidence=[
            claim_ledger.Evidence(
                "بدفع 49 جنيه في شاهد كل شهر", claim_ledger.HIS_WORDS
            )
        ],
    )

    assert settled == grounding.HONEST_UNCERTAIN


async def test_a_spending_claim_needs_his_spending_words(db_session, identities):
    """His note that the price is 49 is not his statement of what he pays."""
    await seed_connector(db_session, identities)

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-spending-missing",
        surface="whatsapp",
        reply="بدفع 49 جنيه في الشهر.",
        accepted=[],
        question="بدفع كام في شاهد؟",
        evidence=[
            claim_ledger.Evidence(
                "شاهد الاشتراك بتاعه 49 جنيه في الشهر", claim_ledger.HIS_WORDS
            )
        ],
    )

    assert settled == grounding.HONEST_UNCERTAIN


# --- round eleven findings: the entity is the product, on every route ---


async def test_his_payment_elsewhere_does_not_prove_what_he_pays_here(
    db_session, identities
):
    """Finding 1: personal money is not subject-free."""
    await seed_connector(db_session, identities)

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-paying-elsewhere",
        surface="whatsapp",
        reply="بتدفع 49 جنيه في شاهد.",
        accepted=[],
        question="بدفع كام في شاهد؟",
        evidence=[
            claim_ledger.Evidence(
                "بدفع 49 جنيه في نتفليكس كل شهر", claim_ledger.HIS_WORDS
            )
        ],
    )

    assert settled == grounding.HONEST_UNCERTAIN


async def test_a_mixed_reply_keeps_only_the_right_product(db_session, identities):
    """Finding 3: the survivor has to be about the thing he asked about."""
    await seed_connector(db_session, identities)
    shahid = _source("شاهد الشهري 165 جنيه في مصر")
    netflix = AnswerSource(
        sentence="الاشتراك في نتفليكس 49 جنيه في الشهر.",
        url="https://help.netflix.com/ar/node/24926",
        domain="help.netflix.com",
        origin="official",
    )

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-mixed",
        surface="whatsapp",
        reply="شاهد 165 جنيه في الشهر. نتفليكس 49 جنيه في الشهر.",
        accepted=[shahid, netflix],
        question="شاهد بكام في مصر؟",
        evidence=[],
    )

    assert "165" in settled
    assert "49" not in settled


def test_the_post_check_tests_the_entity_before_the_attribute():
    """Finding 3, at the function: a price about another product is no answer."""
    question = "شاهد بكام في مصر؟"
    assert claim_ledger._answers_the_question(
        "نتفليكس 49 جنيه في الشهر.", question
    ) is False
    assert claim_ledger._answers_the_question("شاهد 49 جنيه في الشهر.", question)
    assert claim_ledger._answers_the_question(
        "الاشتراك 49 جنيه في الشهر.", question
    )


# --- finding 4: intent, not a keyword list ---

SPENDING_PHRASINGS = (
    "بدفع كام في شاهد؟",
    "بادفع كام في شاهد؟",
    "بصرف كام على شاهد في الشهر؟",
    "شاهد بيكلفني كام؟",
    "الشهر بيدخل مني كام على شاهد؟",
    "مصروفي على شاهد كام؟",
)

WORLD_PHRASINGS = (
    "شاهد بكام في مصر؟",
    "شاهد سعره كام؟",
    "بستلم كام رسالة من شاهد في الشهر؟",
)


@pytest.mark.parametrize("question", SPENDING_PHRASINGS)
async def test_his_spending_questions_are_answered_from_his_words(
    db_session, identities, question
):
    await seed_connector(db_session, identities)

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-spending-six",
        surface="whatsapp",
        reply="بدفع 49 جنيه في شاهد في الشهر.",
        accepted=[],
        question=question,
        evidence=[
            claim_ledger.Evidence(
                "بدفع 49 جنيه في شاهد كل شهر", claim_ledger.HIS_WORDS
            )
        ],
    )

    assert "49" in settled, question


@pytest.mark.parametrize("question", WORLD_PHRASINGS)
async def test_the_same_words_never_prove_a_price(
    db_session, identities, question
):
    await seed_connector(db_session, identities)

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-world-six",
        surface="whatsapp",
        reply="شاهد بـ 49 جنيه في الشهر.",
        accepted=[],
        question=question,
        evidence=[
            claim_ledger.Evidence(
                "بدفع 49 جنيه في شاهد كل شهر", claim_ledger.HIS_WORDS
            )
        ],
    )

    assert settled == grounding.HONEST_UNCERTAIN, question


# --- batch twelve: the product gate covers every type, and aliases join ---


async def test_a_count_from_another_product_is_refused(db_session, identities):
    """«نتفليكس فيها 40 قناة.» must not certify a Shahid count."""
    await seed_connector(db_session, identities)
    netflix_a = AnswerSource(
        sentence="نتفليكس فيها 40 قناة.",
        url="https://a.example.test/netflix",
        domain="a.example.test",
        origin="snippet",
    )
    netflix_b = AnswerSource(
        sentence="نتفليكس فيها 40 قناة.",
        url="https://b.example.test/netflix",
        domain="b.example.test",
        origin="snippet",
    )

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-count-netflix",
        surface="whatsapp",
        reply="شاهد فيه 40 قناة.",
        accepted=[netflix_a, netflix_b],
        question="شاهد فيه كام قناة؟",
        evidence=[],
    )

    assert settled == grounding.HONEST_UNCERTAIN


async def test_a_personal_sentence_is_not_evidence_about_a_match(
    db_session, identities
):
    """«امتحانك يوم 8 ديسمبر.» must not certify a match on the same day."""
    await seed_connector(db_session, identities)

    exam = AnswerSource(
        sentence="امتحانك يوم 8 ديسمبر.",
        url="https://c.example.test/calendar",
        domain="c.example.test",
        origin="snippet",
    )
    physics = AnswerSource(
        sentence="امتحان الفيزياء يوم 8 ديسمبر.",
        url="https://d.example.test/schedule",
        domain="d.example.test",
        origin="snippet",
    )

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-date-personal",
        surface="whatsapp",
        reply="المباراة يوم 8 ديسمبر.",
        accepted=[exam, physics],
        question="شاهد بيعرض مباريات امتى؟",
        evidence=[],
    )

    assert settled == grounding.HONEST_UNCERTAIN


async def test_a_neutral_sentence_needs_an_official_source(
    db_session, identities
):
    """Two listicles with a neutral bullet cannot carry a Shahid price."""
    await seed_connector(db_session, identities)
    a = AnswerSource(
        sentence="الاشتراك 49 جنيه في الشهر.",
        url="https://a.example.test/cheapest",
        domain="a.example.test",
        origin="snippet",
    )
    b = AnswerSource(
        sentence="الاشتراك 49 جنيه في الشهر.",
        url="https://b.example.test/guide",
        domain="b.example.test",
        origin="snippet",
    )

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-neutral-secondary",
        surface="whatsapp",
        reply="شاهد 49 جنيه في الشهر.",
        accepted=[a, b],
        question="شاهد بكام في مصر؟",
        evidence=[],
    )

    assert settled == grounding.HONEST_UNCERTAIN


async def test_the_official_page_can_still_use_a_neutral_sentence(
    db_session, identities
):
    """The Shahid page's own sentence never says Shahid, and still counts."""
    await seed_connector(db_session, identities)

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-neutral-official",
        surface="whatsapp",
        reply="شاهد 13.99 دولار في الشهر.",
        accepted=[_source("الاشتراك الشهري 13.99 دولار في مصر")],
        question="شاهد بكام في مصر؟",
        evidence=[],
    )

    assert "13.99" in settled


@pytest.mark.parametrize(
    "sentence",
    ("الاشتراك في SHAHID 49 جنيه في الشهر.", "شاهدنت 49 جنيه في الشهر."),
)
async def test_an_alias_spelling_names_the_same_product(
    db_session, identities, sentence
):
    await seed_connector(db_session, identities)

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-alias",
        surface="whatsapp",
        reply="شاهد 49 جنيه في الشهر.",
        accepted=[_source(sentence)],
        question="شاهد بكام في مصر؟",
        evidence=[],
    )

    assert "49" in settled


async def test_an_alias_never_bridges_two_products(db_session, identities):
    """Netflix in Latin is still Netflix, not Shahid."""
    await seed_connector(db_session, identities)

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-alias-hole",
        surface="whatsapp",
        reply="شاهد 49 جنيه في الشهر.",
        accepted=[_source("الاشتراك في Netflix 49 جنيه في الشهر.")],
        question="شاهد بكام في مصر؟",
        evidence=[],
    )

    assert settled == grounding.HONEST_UNCERTAIN


# --- round thirteen: the rule holds for products nobody typed in ---


async def test_a_product_outside_the_table_still_cannot_cross(
    db_session, identities
):
    """OSN and TOD are not in the alias table, and the rule is not the table."""
    await seed_connector(db_session, identities)
    first = AnswerSource(
        sentence="الاشتراك في TOD 49 جنيه في الشهر.",
        url="https://a.example.test/tod",
        domain="a.example.test",
        origin="snippet",
    )
    second = AnswerSource(
        sentence="الاشتراك في TOD 49 جنيه في الشهر.",
        url="https://b.example.test/tod",
        domain="b.example.test",
        origin="snippet",
    )

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-outsider-money",
        surface="whatsapp",
        reply="الاشتراك في OSN 49 جنيه في الشهر.",
        accepted=[first, second],
        question="الاشتراك في OSN بكام في مصر؟",
        evidence=[],
    )

    assert settled == grounding.HONEST_UNCERTAIN


@pytest.mark.parametrize(
    "sentence",
    (
        "TOD فيها 40 قناة.",
        "نتفليكس فيها 40 قناة.",
    ),
)
async def test_a_vague_subject_refuses_a_named_product(
    db_session, identities, sentence
):
    """«المنصة فيها 40 قناة» cannot lean on a sentence about any product."""
    await seed_connector(db_session, identities)
    first = AnswerSource(
        sentence=sentence,
        url="https://a.example.test/channels",
        domain="a.example.test",
        origin="snippet",
    )
    second = AnswerSource(
        sentence=sentence,
        url="https://b.example.test/channels",
        domain="b.example.test",
        origin="snippet",
    )

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-vague-count",
        surface="whatsapp",
        reply="المنصة فيها 40 قناة.",
        accepted=[first, second],
        question="المنصة فيها كام قناة؟",
        evidence=[],
    )

    assert settled == grounding.HONEST_UNCERTAIN


async def test_his_own_words_do_not_come_back_as_web_evidence(
    db_session, identities
):
    """The ledger must not launder his words into a later world claim."""
    await seed_connector(db_session, identities)

    first = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-personal-money",
        surface="whatsapp",
        reply="بتدفع 49 جنيه في شاهد كل شهر.",
        accepted=[],
        question="بدفع كام في شاهد؟",
        evidence=["بدفع 49 جنيه في شاهد كل شهر"],
    )
    assert "49" in first

    spans = await claim_ledger.recent_spans(
        db_session, owner_id=identities["owner_id"]
    )
    assert all(span.url for span in spans), spans

    second = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-world-money",
        surface="whatsapp",
        reply="الاشتراك في شاهد 49 جنيه في الشهر.",
        accepted=[],
        question="شاهد بكام في مصر؟",
        evidence=spans,
    )

    assert second == grounding.HONEST_UNCERTAIN

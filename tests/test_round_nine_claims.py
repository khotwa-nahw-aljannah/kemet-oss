"""Round nine, item 3: the claim ledger.

A claim is recorded with the source sentences that carry it, or recorded as
unsourced and kept out of the reply. The provenance is in Postgres, so it
survives a restart, and the existing number gate keeps its authority: the
ledger records alongside it, and one test holds the two to the same verdict.
"""

from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
import pytest_asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.brain import claim_ledger, grounding, sourcing
from app.brain.sourcing import AnswerSource
from app.db import get_session
from app.ops_api import router as ops_router
from app.security import get_current_user

from tests.conftest import _database_url
from tests.test_brain_drafting import identities  # noqa: F401 - fixture re-exported
from tests.test_integration_outbox_flow import seed_connector


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session


@pytest.fixture
def client(db_session_factory, identities):
    app = FastAPI()
    app.include_router(ops_router)

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=identities["owner_id"],
        user_id=identities["owner_id"],
    )
    return TestClient(app, raise_server_exceptions=False)


def test_a_greeting_and_a_question_are_not_claims():
    assert claim_ledger.classify("صباح الخير يا أحمد") is None
    assert claim_ledger.classify("تحب ألاقيلك بديل؟") is None
    assert claim_ledger.classify("جرب تشترك من الموقع الرسمي") is None
    assert claim_ledger.classify("شاهد مش متاح في مصر") == claim_ledger.AVAILABILITY
    assert claim_ledger.classify("الاشتراك بـ 13.99 دولار في الشهر") == claim_ledger.MONEY
    assert claim_ledger.classify("الميعاد يوم 15 يونيو") == claim_ledger.DATE
    assert claim_ledger.classify("فيه 3 باقات مختلفة") == claim_ledger.COUNT
    assert (
        claim_ledger.classify("شاهد فيه مسلسلات كتير", "شاهد فيه مسلسلات؟")
        == claim_ledger.NAMED_FACT
    )


async def test_an_unsourced_claim_is_not_sent_as_fact(
    db_session, identities
):
    await seed_connector(db_session, identities)

    reply = "صباح الخير. شاهد مش متاح في مصر."
    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-unsourced",
        surface="whatsapp",
        reply=reply,
        accepted=[],
        question="شاهد متاح في مصر؟",
    )

    # The availability claim is gone, and what is left (a greeting) no longer
    # answers the question he asked, so the honest line goes out instead of
    # half an answer to a different question.
    assert "شاهد مش متاح في مصر" not in settled
    assert settled == grounding.HONEST_UNCERTAIN

    rows = (
        await db_session.execute(
            text(
                "SELECT sentence, claim_type, status FROM kemet_claims"
                " WHERE turn_id = :t"
            ),
            {"t": "turn-unsourced"},
        )
    ).mappings().all()
    assert len(rows) == 1
    assert rows[0]["status"] == "unsourced"
    assert rows[0]["claim_type"] == claim_ledger.AVAILABILITY

    spans = (
        await db_session.execute(
            text(
                "SELECT count(*) FROM kemet_claim_spans s"
                " JOIN kemet_claims c ON c.id = s.claim_id"
                " WHERE c.turn_id = :t"
            ),
            {"t": "turn-unsourced"},
        )
    ).scalar_one()
    assert spans == 0


async def test_a_sourced_price_keeps_its_sentence_and_its_source(
    db_session, identities
):
    await seed_connector(db_session, identities)

    official = AnswerSource(
        sentence="الاشتراك الشهري 13.99 دولار في مصر",
        url="https://shahid.mbc.net/ar/subscribe",
        domain="shahid.mbc.net",
        origin="official",
    )
    reply = "الاشتراك بـ 13.99 دولار في الشهر."

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-sourced",
        surface="telegram",
        reply=reply,
        accepted=[official],
        question="شاهد بكام في مصر؟",
    )

    assert settled == reply

    claim = (
        await db_session.execute(
            text(
                "SELECT id, status, figure, subject_key FROM kemet_claims"
                " WHERE turn_id = :t"
            ),
            {"t": "turn-sourced"},
        )
    ).mappings().one()
    assert claim["status"] == "sourced"
    assert claim["figure"] and "13.99" in claim["figure"]

    span = (
        await db_session.execute(
            text(
                "SELECT url, domain, quote, quote_hash, evidence_hash,"
                " fetched_at, position FROM kemet_claim_spans"
                " WHERE claim_id = :c ORDER BY position"
            ),
            {"c": claim["id"]},
        )
    ).mappings().all()
    assert len(span) == 1
    assert span[0]["url"] == official.url
    assert span[0]["domain"] == "shahid.mbc.net"
    assert span[0]["quote"] == official.sentence
    assert span[0]["quote_hash"] == span[0]["evidence_hash"]
    assert span[0]["fetched_at"] is not None


async def test_the_provenance_survives_a_restart(db_session, identities):
    await seed_connector(db_session, identities)
    official = AnswerSource(
        sentence="الاشتراك الشهري 13.99 دولار في مصر",
        url="https://shahid.mbc.net/ar/subscribe",
        domain="shahid.mbc.net",
        origin="official",
    )
    await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-restart",
        surface="whatsapp",
        reply="الاشتراك بـ 13.99 دولار في الشهر.",
        accepted=[official],
        question="شاهد بكام في مصر؟",
    )

    # A fresh engine and a fresh session maker: no process state is shared
    # with the one that wrote the rows.
    engine = create_async_engine(_database_url(), poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as fresh:
            row = (
                await fresh.execute(
                    text(
                        "SELECT c.sentence, c.status, s.quote, s.url"
                        " FROM kemet_claims c"
                        " JOIN kemet_claim_spans s ON s.claim_id = c.id"
                        " WHERE c.turn_id = :t"
                    ),
                    {"t": "turn-restart"},
                )
            ).mappings().one()
    finally:
        await engine.dispose()

    assert row["status"] == "sourced"
    assert row["quote"] == official.sentence
    assert row["url"] == official.url


# A small corpus of the shapes the gate already decides. Each case is a reply,
# the question it answers, and the sources that were accepted for it.
CORPUS = (
    (
        "الاشتراك بـ 13.99 دولار في الشهر.",
        "شاهد بكام في مصر؟",
        [
            AnswerSource(
                sentence="الاشتراك الشهري 13.99 دولار في مصر",
                url="https://shahid.mbc.net/ar/subscribe",
                domain="shahid.mbc.net",
                origin="official",
            )
        ],
    ),
    (
        "الاشتراك بـ 25 دولار في الشهر.",
        "شاهد بكام في مصر؟",
        [
            AnswerSource(
                sentence="الاشتراك الشهري 13.99 دولار في مصر",
                url="https://shahid.mbc.net/ar/subscribe",
                domain="shahid.mbc.net",
                origin="official",
            )
        ],
    ),
    (
        # The plural: the gate compares digits, so "40 قنوات" against a source
        # that says "40 قناة" is the same count and must not be dropped by the
        # ledger alone.
        "شاهد فيها 40 قنوات.",
        "شاهد فيه كام قناة؟",
        [
            AnswerSource(
                sentence="شاهد فيه 40 قناة على المنصة",
                url="https://shahid.mbc.net/ar/channels",
                domain="shahid.mbc.net",
                origin="official",
            )
        ],
    ),
    (
        "نتفليكس بـ 165 جنيه في الشهر.",
        "نتفليكس بكام في مصر؟",
        [
            AnswerSource(
                sentence="خطة نتفليكس الأساسية 165 جنيه شهريا",
                url="https://help.netflix.com/ar/node/24926",
                domain="help.netflix.com",
                origin="official",
            )
        ],
    ),
)


@pytest.mark.parametrize("reply,question,accepted", CORPUS)
def test_the_ledger_agrees_with_the_number_gate(reply, question, accepted):
    """Whatever the gate allows is sourced; whatever it drops is not.

    The gate keeps its authority in this slice, so a disagreement has to show
    up here as a red test rather than as a silent change in behaviour.
    """
    allowed = sourcing.allowed_sources(question, accepted)
    # The question is deliberately not in here: a question is not evidence for
    # its own answer, so the two sides are compared over the same sources.
    number_sources = ["أحمد"] + sourcing.sentences(allowed)
    gate_text, _removed = grounding.strip_unsupported(reply, number_sources)
    gate_allowed = grounding.allowed_numbers(number_sources)

    entries, _kept, _dropped = claim_ledger.evaluate(
        reply, accepted, question, evidence=["أحمد"]
    )
    figure_claims = [
        entry
        for entry in entries
        if entry.claim.claim_type in (
            claim_ledger.MONEY,
            claim_ledger.DATE,
            claim_ledger.COUNT,
        )
    ]
    assert figure_claims, "the corpus case should carry a figure claim"

    for entry in figure_claims:
        figures = grounding.numbers_in(entry.claim.sentence)
        gate_keeps = bool(figures) and figures <= gate_allowed
        assert entry.sourced == gate_keeps, (
            entry.claim.sentence,
            figures,
            gate_allowed,
            gate_text,
        )


async def test_the_claims_surface_is_owner_scoped(
    db_session, db_session_factory, identities, client
):
    await seed_connector(db_session, identities)
    await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-ops",
        surface="whatsapp",
        reply="شاهد مش متاح في مصر.",
        accepted=[],
        question="شاهد متاح في مصر؟",
    )

    response = client.get("/ops/claims")
    assert response.status_code == 200
    body = response.json()
    assert body["counts"]["claims"] == 1
    assert body["counts"]["unsourced"] == 1
    assert body["claims"][0]["status"] == "unsourced"
    assert body["claims"][0]["spans"] == []

    # The same endpoint under a different owner sees nothing of his.
    app = FastAPI()
    app.include_router(ops_router)

    async def _session():
        async with db_session_factory() as session:
            yield session

    stranger = uuid.uuid4()
    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=stranger, user_id=stranger
    )
    other = TestClient(app, raise_server_exceptions=False)
    assert other.get("/ops/claims").json()["counts"]["claims"] == 0

    # And without a signed-in owner it is not readable at all.
    bare = FastAPI()
    bare.include_router(ops_router)
    bare.dependency_overrides[get_session] = _session
    unauthenticated = TestClient(bare, raise_server_exceptions=False)
    assert unauthenticated.get("/ops/claims").status_code == 401


async def test_a_number_he_wrote_is_evidence_not_an_unsourced_claim(
    db_session, identities
):
    """His own words are a source. The gate already counts them; so does this."""
    await seed_connector(db_session, identities)

    reply = "تمام، 8 مساء ميعاد المذاكرة."
    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-evidence",
        surface="whatsapp",
        reply=reply,
        accepted=[],
        question="فكرني بميعاد المذاكرة",
        evidence=["أنا بذاكر الساعة 8 مساء كل يوم"],
    )

    assert "8" in settled

    row = (
        await db_session.execute(
            text(
                "SELECT c.status, s.source_kind, s.quote FROM kemet_claims c"
                " JOIN kemet_claim_spans s ON s.claim_id = c.id"
                " WHERE c.turn_id = :t"
            ),
            {"t": "turn-evidence"},
        )
    ).mappings().one()
    assert row["status"] == "sourced"
    assert row["source_kind"] == "context"
    assert "8 مساء" in row["quote"]


# --- round nine, finding 1: the context route is a licence, not a link ---


async def test_a_question_is_not_evidence_for_its_own_answer(db_session, identities):
    """The circular case: «ينفع اشترك في شاهد من مصر؟» proving itself."""
    await seed_connector(db_session, identities)
    question = "ينفع اشترك في شاهد من مصر؟"

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-circular",
        surface="whatsapp",
        reply="شاهد شغال في مصر.",
        accepted=[],
        question=question,
        evidence=[question],
    )

    assert settled == grounding.HONEST_UNCERTAIN
    row = (
        await db_session.execute(
            text("SELECT status FROM kemet_claims WHERE turn_id = :t"),
            {"t": "turn-circular"},
        )
    ).mappings().one()
    assert row["status"] == "unsourced"


async def test_a_stray_number_is_not_a_price_for_the_thing_asked_about(
    db_session, identities
):
    """The laundering case: 49 pounds of pocket money certifying a price."""
    await seed_connector(db_session, identities)

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-launder",
        surface="whatsapp",
        reply="الاشتراك 49 جنيه في الشهر.",
        accepted=[],
        question="شاهد بكام في الشهر؟",
        evidence=["عندي 49 جنيه فاضلين من المصروف"],
    )

    assert "49" not in settled
    row = (
        await db_session.execute(
            text(
                "SELECT c.status, count(s.id) AS spans FROM kemet_claims c"
                " LEFT JOIN kemet_claim_spans s ON s.claim_id = c.id"
                " WHERE c.turn_id = :t GROUP BY c.status"
            ),
            {"t": "turn-launder"},
        )
    ).mappings().one()
    assert row["status"] == "unsourced"
    assert row["spans"] == 0


async def test_a_price_he_stated_is_not_evidence_for_the_price(
    db_session, identities
):
    """Round ten's ruling, on purpose: his words never prove the world.

    He can say what a subscription costs him; that does not make it what it
    costs. This test used to assert the opposite and its meaning changed with
    the ruling, which is the point of naming it here.
    """
    await seed_connector(db_session, identities)

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-his-price",
        surface="whatsapp",
        reply="الاشتراك 49 جنيه في الشهر.",
        accepted=[],
        question="شاهد بكام في الشهر؟",
        evidence=[
            claim_ledger.Evidence(
                "شاهد الاشتراك بتاعه 49 جنيه في الشهر",
                claim_ledger.HIS_WORDS,
            )
        ],
    )

    assert settled == grounding.HONEST_UNCERTAIN
    row = (
        await db_session.execute(
            text(
                "SELECT c.status, count(s.id) AS spans FROM kemet_claims c"
                " LEFT JOIN kemet_claim_spans s ON s.claim_id = c.id"
                " WHERE c.turn_id = :t GROUP BY c.status"
            ),
            {"t": "turn-his-price"},
        )
    ).mappings().one()
    assert row["status"] == "unsourced"
    assert row["spans"] == 0


# --- round nine, finding 3: a broken ledger must not cost him the reply ---


async def test_a_failed_write_keeps_the_reply_and_is_counted(
    db_session, identities, monkeypatch
):
    await seed_connector(db_session, identities)

    async def _boom(*_args, **_kwargs):
        raise RuntimeError("ledger down")

    before = claim_ledger.failure_count()
    monkeypatch.setattr(claim_ledger, "record", _boom)

    reply = "شاهد مش متاح في مصر."
    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-boom",
        surface="whatsapp",
        reply=reply,
        accepted=[],
        question="شاهد متاح في مصر؟",
    )

    assert settled == reply
    assert claim_ledger.failure_count() == before + 1
    assert claim_ledger.last_failure() == "RuntimeError"

    written = (
        await db_session.execute(
            text("SELECT count(*) FROM kemet_claims WHERE turn_id = :t"),
            {"t": "turn-boom"},
        )
    ).scalar_one()
    assert written == 0


# --- round nine, finding 4: a dropped claim must not leave a wrong answer ---


async def test_a_reply_that_no_longer_answers_the_question_falls_back(
    db_session, identities
):
    """«الاشتراك بكام؟» must not come back as «وفيه 40 قناة.»

    The count claim survives on its source, so something is left to send. What
    is left answers a different question, so it must not go out at all.
    """
    await seed_connector(db_session, identities)
    channels = AnswerSource(
        sentence="شاهد فيه 40 قناة على المنصة",
        url="https://shahid.mbc.net/ar/channels",
        domain="shahid.mbc.net",
        origin="official",
    )

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-wrong-question",
        surface="whatsapp",
        reply="الاشتراك 49 جنيه في الشهر. وفيه 40 قناة.",
        accepted=[channels],
        question="الاشتراك بكام؟",
        evidence=[],
    )

    assert settled == grounding.HONEST_UNCERTAIN
    assert "40" not in settled


async def test_kept_text_that_still_carries_the_subject_goes_out(
    db_session, identities
):
    """One claim dropped, the other kept and still about the thing asked."""
    await seed_connector(db_session, identities)
    channels = AnswerSource(
        sentence="شاهد فيه 40 قناة على المنصة",
        url="https://shahid.mbc.net/ar/channels",
        domain="shahid.mbc.net",
        origin="official",
    )

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-kept-subject",
        surface="whatsapp",
        reply="شاهد فيه 40 قناة. وسعره 13.99 دولار في الشهر.",
        accepted=[channels],
        question="شاهد فيه كام قناة؟",
        evidence=[],
    )

    assert settled == "شاهد فيه 40 قناة."
    assert "13.99" not in settled


async def test_a_question_that_carries_the_figure_still_proves_nothing(
    db_session, identities
):
    """The shape test covers the figure route too, not only money.

    «امتحاني يوم 8 ديسمبر؟» must not certify «امتحانك يوم 8 ديسمبر.» just
    because the number is sitting in the question.
    """
    await seed_connector(db_session, identities)
    question = "امتحاني يوم 8 ديسمبر؟"

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-question-figure",
        surface="whatsapp",
        reply="امتحانك يوم 8 ديسمبر.",
        accepted=[],
        question=question,
        evidence=[question],
    )

    assert settled == grounding.HONEST_UNCERTAIN
    row = (
        await db_session.execute(
            text("SELECT status FROM kemet_claims WHERE turn_id = :t"),
            {"t": "turn-question-figure"},
        )
    ).mappings().one()
    assert row["status"] == "unsourced"


async def test_a_statement_he_wrote_is_still_evidence(db_session, identities):
    """The case the guard must not eat: he stated the date himself."""
    await seed_connector(db_session, identities)

    settled = await claim_ledger.settle(
        db_session,
        owner_id=identities["owner_id"],
        turn_id="turn-his-date",
        surface="whatsapp",
        reply="خد بالك من امتحانك يوم 8 ديسمبر.",
        accepted=[],
        question="امتحاني يوم 8 ديسمبر وأنا قلقان منه",
        evidence=["امتحاني يوم 8 ديسمبر وأنا قلقان منه"],
    )

    assert "8" in settled
    row = (
        await db_session.execute(
            text(
                "SELECT c.status, s.source_kind FROM kemet_claims c"
                " JOIN kemet_claim_spans s ON s.claim_id = c.id"
                " WHERE c.turn_id = :t"
            ),
            {"t": "turn-his-date"},
        )
    ).mappings().one()
    assert row["status"] == "sourced"
    assert row["source_kind"] == "context"

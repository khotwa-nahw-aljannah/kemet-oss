"""Round nine, the parked quirk: a count answer that quotes a price.

The reviewer's sentence, from round six: «فيه 40 قناة وسعره 13.99 دولار في
الشهر» came back as the answer to a counting question, with the price quoted.
The question was how many channels, so the price is not part of the answer and
quoting it reads as if it were. A question that does ask the price still gets
the price: this is not a ban on money, it is a ban on money nobody asked for.
"""

from __future__ import annotations

from sqlalchemy import text

from app.brain import sourcing
from app.brain.drafting import _number_reply
from app.brain.sourcing import AnswerSource

from tests.test_brain_drafting import (  # noqa: F401 - fixtures re-exported
    db_session,
    identities,
)


def _source(sentence: str) -> AnswerSource:
    return AnswerSource(
        sentence=sentence,
        url="https://www.shahid.mbc.net/ar/subscribe",
        domain="shahid.mbc.net",
        origin="official",
    )


def test_a_count_question_does_not_quote_the_price():
    accepted = [_source("فيه 40 قناة وسعره 13.99 دولار في الشهر")]

    answer = sourcing.number_answer(
        "كام قناة فيه؟", accepted, publisher_known=True
    )

    assert "40" in answer
    assert "13.99" not in answer


def test_a_price_question_still_quotes_the_price():
    accepted = [_source("الاشتراك الشهري 13.99 دولار في مصر")]

    answer = sourcing.number_answer(
        "شاهد بكام في مصر؟", accepted, publisher_known=True
    )

    assert "13.99" in answer


def test_the_model_reply_does_not_present_an_unasked_price():
    accepted = [_source("فيه 40 قناة وسعره 13.99 دولار في الشهر")]

    reply = _number_reply(
        "فيه 40 قناة وسعره 13.99 دولار في الشهر.",
        "كام قناة فيه؟",
        accepted,
        [],
    )

    assert "40" in reply
    assert "13.99" not in reply


def test_a_sentence_that_cannot_be_split_is_quoted_whole():
    """The trim never costs the answer it was meant to keep."""
    accepted = [_source("40 قناة")]

    assert sourcing.answer_clause("40 قناة", "كام قناة فيه؟") == "40 قناة"


def test_the_counting_sentence_is_still_an_accepted_source():
    """The round-six fix stays: that sentence still answers the count."""
    candidates = [
        {"text": "فيه 40 قناة وسعره 13.99 دولار", "url": "https://a.example/x"},
        {"text": "عدد القنوات 40 قناة على الجهاز", "url": "https://b.example/y"},
    ]

    accepted = sourcing.sources_that_answer("كام قناة فيه؟", candidates)

    assert accepted


async def _ask_and_read_ledger(
    db_session, identities, monkeypatch, *, question, model_reply, sentence, turn_id
):
    from app import web_search
    from app.brain.drafting import BrainService
    from tests.test_brain_drafting import ScriptedClient, brain_settings
    from tests.test_integration_outbox_flow import seed_connector

    await seed_connector(db_session, identities)
    monkeypatch.setattr(web_search, "looks_like_question", lambda text: True)
    monkeypatch.setattr(web_search, "wants_numbers", lambda text: True)

    source = _source(sentence)
    service = BrainService(
        db_session, settings=brain_settings(), client=ScriptedClient(model_reply)
    )

    async def fake_search(inbound_text, *, number_question):
        return {
            "status": "ok",
            "results": [
                {
                    "title": "شاهد",
                    "url": source.url,
                    "snippet": source.sentence,
                }
            ],
            "accepted": [source],
        }

    monkeypatch.setattr(service, "_search_for", fake_search)

    reply = await service._ask(
        owner_id=identities["owner_id"],
        connector_account_id=identities["account_id"],
        recipient_id=identities["recipient_id"],
        inbound_text=question,
        provider="whatsapp",
        turn_id=turn_id,
    )

    rows = (
        await db_session.execute(
            text(
                "SELECT claim_type, status, sentence FROM kemet_claims"
                " WHERE turn_id = :t ORDER BY claim_type"
            ),
            {"t": turn_id},
        )
    ).mappings().all()
    return reply, rows


async def test_the_ledger_holds_the_count_and_not_the_price(
    db_session, identities, monkeypatch
):
    """The trim runs before the record, so the ledger matches what he sees."""
    reply, rows = await _ask_and_read_ledger(
        db_session,
        identities,
        monkeypatch,
        question="كام قناة فيه؟",
        model_reply="فيه 40 قناة وسعره 13.99 دولار في الشهر.",
        sentence="فيه 40 قناة وسعره 13.99 دولار في الشهر",
        turn_id="turn-quirk-count",
    )

    assert "40" in reply
    assert "13.99" not in reply

    assert [row["claim_type"] for row in rows] == ["count"]
    assert rows[0]["status"] == "sourced"


async def test_a_price_question_leaves_the_price_in_both_places(
    db_session, identities, monkeypatch
):
    reply, rows = await _ask_and_read_ledger(
        db_session,
        identities,
        monkeypatch,
        question="شاهد بكام في مصر؟",
        model_reply="الاشتراك الشهري 13.99 دولار في مصر.",
        sentence="الاشتراك الشهري 13.99 دولار في مصر",
        turn_id="turn-quirk-price",
    )

    assert "13.99" in reply

    assert [row["claim_type"] for row in rows] == ["money"]
    assert rows[0]["status"] == "sourced"

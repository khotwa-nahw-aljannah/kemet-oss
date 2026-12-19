"""Round fourteen: the gate is the claim's subject, not a list of scripts.

The reviewer's twelve cases, with the two defects corrected. Every case here
that used to pass on the buggy behaviour now refuses, and every case that has
to keep working still answers.
"""

from __future__ import annotations

import uuid

import pytest
import pytest_asyncio

from app.brain import claim_ledger as cl
from app.brain import sourcing
from sqlalchemy import text

from tests.conftest import _database_url  # noqa: F401 - parity with the suite
from tests.test_brain_drafting import db_session, identities  # noqa: F401
from tests.test_integration_outbox_flow import seed_connector

HONEST = "HONEST"


def _run(reply, question, candidates):
    accepted = sourcing.sources_that_answer(question, candidates)
    entries, kept, dropped = cl.evaluate(reply, accepted, question)
    out = reply if not dropped else (
        cl._close_conjunction(kept)
        if kept and cl._answers_the_question(cl._close_conjunction(kept), question)
        else HONEST
    )
    return entries, out


def _pair(sentence_a, sentence_b, context="مقارنة"):
    return [
        {"text": sentence_a, "context": context, "url": "https://a.example/x"},
        {"text": sentence_b, "context": context, "url": "https://b.example/y"},
    ]


def test_an_anghami_price_is_not_sourced_by_deezer_sentences():
    """Defect 1, corrected: two Deezer sentences are not Anghami's price."""
    entries, out = _run(
        "الاشتراك في أنغامي 49 جنيه في الشهر.",
        "أنغامي بكام في مصر؟",
        _pair("الاشتراك في ديزر 49 جنيه في الشهر.", "ديزر بتاخد 49 جنيه كل شهر.",
              "أنغامي ولا ديزر"),
    )

    assert entries[0].sourced is False
    assert out == HONEST


def test_an_anghami_price_from_anghami_sentences_is_sourced():
    """The same claim, sourced by its own subject."""
    entries, out = _run(
        "الاشتراك في أنغامي 49 جنيه في الشهر.",
        "أنغامي بكام في مصر؟",
        _pair("الاشتراك في أنغامي 49 جنيه في الشهر.", "أنغامي بتاخد 49 جنيه كل شهر."),
    )

    assert entries[0].sourced is True
    assert out == "الاشتراك في أنغامي 49 جنيه في الشهر."


@pytest.mark.parametrize(
    "sentence",
    ("ديزر فيها 40 قناة.", "TOD فيها 40 قناة.", "نتفليكس فيها 40 قناة."),
)
def test_a_vague_subject_refuses_any_named_product(sentence):
    """Defect 2, corrected: «المنصة» has no product to borrow, whatever the script."""
    entries, out = _run(
        "المنصة فيها 40 قناة.",
        "المنصة فيها كام قناة؟",
        _pair(sentence, sentence.replace("فيها", "فيه"), "دليل المنصات"),
    )

    assert entries[0].sourced is False
    assert out == HONEST


def test_a_shahid_count_from_shahid_sentences_is_sourced():
    entries, out = _run(
        "شاهد فيه 40 قناة.",
        "شاهد فيه كام قناة؟",
        _pair("شاهد فيه 40 قناة.", "شاهد يضم 40 قناة.", "دليل"),
    )

    assert entries[0].sourced is True


def test_the_earlier_rounds_stay_closed():
    """Rounds eleven to thirteen: the cases they closed are still refused."""
    cases = [
        ("الاشتراك في شاهد 49 جنيه في الشهر.", "الاشتراك في شاهد بكام؟",
         _pair("الاشتراك في نتفليكس 49 جنيه في الشهر.", "نتفليكس بتاخد 49 جنيه كل شهر.")),
        ("الاشتراك في OSN 49 جنيه في الشهر.", "OSN بكام في مصر؟",
         _pair("الاشتراك في TOD 49 جنيه في الشهر.", "TOD بتاخد 49 جنيه كل شهر.",
               "OSN ولا TOD")),
        ("المباراة يوم 8 ديسمبر.", "المباراة امتى؟",
         _pair("امتحانك يوم 8 ديسمبر.", "امتحاناتك يوم 8 ديسمبر.", "مباراة")),
        ("الاشتراك في شاهد 49 جنيه في الشهر.", "الاشتراك في شاهد بكام؟",
         _pair("الاشتراك 49 جنيه في الشهر.", "الاشتراك 49 جنيه كل شهر.",
               "أرخص اشتراكات: شاهد")),
    ]
    for reply, question, candidates in cases:
        entries, out = _run(reply, question, candidates)
        assert entries[0].sourced is False, reply
        assert out == HONEST, reply


def test_the_official_page_keeps_its_neutral_sentence():
    official = [
        sourcing.AnswerSource(
            sentence="الاشتراك الشهري 49 جنيه في مصر",
            url="https://shahid.mbc.net/ar/subscribe",
            domain="shahid.mbc.net",
            origin="official",
        )
    ]
    entries, kept, dropped = cl.evaluate(
        "الاشتراك في شاهد 49 جنيه في الشهر.", official, "الاشتراك في شاهد بكام؟"
    )

    assert entries[0].sourced is True
    assert kept == "الاشتراك في شاهد 49 جنيه في الشهر."


def test_his_own_words_still_answer_his_own_life():
    """His exam date, his study time and his own spending are his to state."""
    cases = [
        ("تمام، 8 مساء ميعاد المذاكرة.", "فكرني بميعاد المذاكرة",
         ["أنا بذاكر الساعة 8 مساء كل يوم"]),
        ("بتدفع 49 جنيه في شاهد كل شهر.", "بدفع كام في شاهد؟",
         ["بدفع 49 جنيه في شاهد كل شهر"]),
    ]
    for reply, question, evidence in cases:
        entries, kept, dropped = cl.evaluate(reply, (), question, evidence)
        assert entries[0].sourced is True, reply


def test_his_netflix_payment_is_not_a_shahid_payment():
    entries, kept, dropped = cl.evaluate(
        "بتدفع 49 جنيه في شاهد كل شهر.",
        (),
        "بدفع كام في شاهد؟",
        ["بدفع 49 جنيه في نتفليكس كل شهر"],
    )

    assert entries[0].sourced is False


async def test_his_words_do_not_come_back_as_web_evidence(
    db_session, identities
):
    await seed_connector(db_session, identities)
    owner = identities["owner_id"]
    personal = cl.build_claim(
        "بتدفع 49 جنيه في شاهد.", cl.MONEY, "بدفع كام في شاهد؟"
    )
    await cl.record(
        db_session,
        owner_id=owner,
        turn_id="turn-r14",
        surface="whatsapp",
        entries=[
            cl.LedgerEntry(
                claim=personal,
                spans=(cl.SupportSpan("بدفع 49 جنيه في شاهد كل شهر", "context"),),
            )
        ],
    )
    await db_session.commit()

    reused = await cl.recent_spans(db_session, owner_id=owner)
    assert reused == []
    entries, kept, dropped = cl.evaluate(
        "الاشتراك في شاهد 49 جنيه في الشهر.", (), "شاهد بكام في مصر؟", reused
    )
    assert entries[0].sourced is False

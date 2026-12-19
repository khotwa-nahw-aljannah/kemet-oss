"""Batch 34: he can ask where a figure came from, and gets the stored page.

The ledger has recorded, since round nine, the page sentence behind every
checkable claim and every claim that was cut for having none. Nothing read it
back to him. These tests hold the read-back to the stored rows: the words on
the page first, then the domain, then the day it was read; nothing for a
reply that has no saved source; never another owner's rows; and an honest
line for the part that was cut.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from sqlalchemy import text

from app import unified
from app.brain import claim_ledger, provenance
from app.brain.drafting import BrainService
from app.brain.sourcing import AnswerSource

from tests.test_unified_channels import ScriptedClient, brain_settings, seed_person

pytestmark = pytest.mark.asyncio

SHAHID_PAGE = "الاشتراك الشهري 13.99 دولار في مصر"
SHAHID_PAGE_2 = "الاشتراك الشهري 9.99 دولار في مصر"
NETFLIX_PAGE = "اشتراك نتفلكس الشهري 9.99 دولار في مصر"


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session


async def make_owner(session) -> uuid.UUID:
    owner = uuid.uuid4()
    await session.execute(
        text("INSERT INTO kemet_users (id) VALUES (:id)"), {"id": owner}
    )
    await session.commit()
    return owner


async def answered_turn(
    session,
    owner,
    *,
    question,
    reply,
    page=None,
    domain="shahid.mbc.net",
    url="https://shahid.mbc.net/ar/subscribe",
    minutes_ago=10,
):
    """One finished turn, whose reply went through the claim ledger."""
    turn = await unified.open_or_new_turn(
        session,
        owner_id=owner,
        person_id=owner,
        text_body=question,
        provider="telegram",
    )
    turn_id = turn["id"]
    accepted = (
        [AnswerSource(sentence=page, url=url, domain=domain, origin="official")]
        if page
        else []
    )
    await claim_ledger.settle(
        session,
        owner_id=owner,
        turn_id=turn_id,
        surface="telegram",
        reply=reply,
        accepted=accepted,
        question=question,
    )
    await unified.finish_turn(
        session, turn_id=turn_id, status="answered", reply_text=reply
    )
    await session.execute(
        text(
            "UPDATE kemet_turns SET answered_at = :at WHERE id = :id"
        ),
        {
            "at": datetime.now(timezone.utc) - timedelta(minutes=minutes_ago),
            "id": turn_id,
        },
    )
    await session.commit()
    return turn_id


async def ask(session, owner, question, current="00000000-0000-0000-0000-000000000000"):
    return await provenance.answer(
        session, owner_id=owner, question=question, current_turn=current
    )


# ---------------------------------------------------------------------------
# Which messages are a source question at all
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "message",
    [
        "السعر ده منين؟",
        "انت جبت الرقم ده منين",
        "عرفت ده منين؟",
        "من فين عرفت الكلام ده؟",
        "مصدر الكلام ده؟",
        "ايه المصدر؟",
        "المصدر؟",
        "مصدره ايه",
        "ايه مصدر السعر ده؟",
        "where did you get that?",
    ],
)
async def test_these_are_questions_about_where_a_reply_came_from(message):
    assert provenance.asks_for_source(message)


@pytest.mark.parametrize(
    "message",
    [
        "من فين اشتري اشتراك شاهد؟",
        "ايه مصدر الدخل بتاع الشركة؟",
        "شاهد بكام في مصر؟",
        "منين اجيب كتاب الفيزياء",
        "مصدر الكهرباء في البيت ايه",
        "ازاي اعرف مصدر الميه",
        "",
    ],
)
async def test_these_are_not_and_still_go_to_the_model(message):
    assert not provenance.asks_for_source(message)


# ---------------------------------------------------------------------------
# What he is shown
# ---------------------------------------------------------------------------


async def test_the_page_sentence_comes_first_then_the_domain_then_the_day(db_session):
    owner = await make_owner(db_session)
    await answered_turn(
        db_session,
        owner,
        question="شاهد بكام في مصر؟",
        reply="الاشتراك بـ 13.99 دولار في الشهر.",
        page=SHAHID_PAGE,
    )

    shown = await ask(db_session, owner, "السعر ده منين؟")

    assert shown is not None
    assert shown.index(SHAHID_PAGE) < shown.index("shahid.mbc.net")
    assert shown.startswith("«" + SHAHID_PAGE + "»")
    today = datetime.now(provenance.TIMEZONE).strftime("%d/%m/%Y")
    assert today in shown
    assert shown.index("shahid.mbc.net") < shown.index(today)


async def test_a_reply_with_no_saved_source_says_so_and_names_none(db_session):
    owner = await make_owner(db_session)
    await answered_turn(
        db_session,
        owner,
        question="ازيك",
        reply="أهلا يا أحمد، عامل ايه؟",
    )

    shown = await ask(db_session, owner, "مصدر الكلام ده؟")

    assert shown == provenance.NO_SAVED_SOURCE
    assert "http" not in shown


async def test_with_no_replies_at_all_it_does_not_invent_a_source(db_session):
    owner = await make_owner(db_session)
    assert await ask(db_session, owner, "ايه المصدر؟") == provenance.NO_SAVED_SOURCE


async def test_another_owners_rows_never_appear(db_session):
    mine = await make_owner(db_session)
    stranger = await make_owner(db_session)
    await answered_turn(
        db_session,
        stranger,
        question="شاهد بكام في مصر؟",
        reply="الاشتراك بـ 13.99 دولار في الشهر.",
        page=SHAHID_PAGE,
    )

    shown = await ask(db_session, mine, "السعر ده منين؟")

    assert shown == provenance.NO_SAVED_SOURCE
    assert "shahid" not in shown and "13.99" not in shown


async def test_the_part_that_was_cut_for_having_no_source_is_named(db_session):
    owner = await make_owner(db_session)
    await answered_turn(
        db_session,
        owner,
        question="شاهد متاح في مصر؟",
        reply="شاهد مش متاح في مصر.",
    )

    shown = await ask(db_session, owner, "ده منين؟")
    asked = await ask(db_session, owner, "مصدر الكلام ده؟")

    for text_shown in (shown, asked):
        assert text_shown is not None
        assert "ملقيتلوش مصدر" in text_shown
        assert "شاهد مش متاح في مصر" in text_shown
        assert "المصدر:" not in text_shown


# ---------------------------------------------------------------------------
# Which reply he means
# ---------------------------------------------------------------------------


async def test_it_points_at_the_last_reply_not_an_older_one(db_session):
    owner = await make_owner(db_session)
    await answered_turn(
        db_session,
        owner,
        question="شاهد بكام في مصر؟",
        reply="الاشتراك بـ 13.99 دولار في الشهر.",
        page=SHAHID_PAGE,
        minutes_ago=30,
    )
    await answered_turn(
        db_session,
        owner,
        question="تمام شكرا",
        reply="العفو يا أحمد.",
        minutes_ago=5,
    )

    shown = await ask(db_session, owner, "مصدر الكلام ده؟")

    assert shown == provenance.NO_SAVED_SOURCE
    assert "shahid" not in shown


async def test_asking_twice_still_points_at_the_reply_with_the_claim(db_session):
    owner = await make_owner(db_session)
    await answered_turn(
        db_session,
        owner,
        question="شاهد بكام في مصر؟",
        reply="الاشتراك بـ 13.99 دولار في الشهر.",
        page=SHAHID_PAGE,
        minutes_ago=30,
    )
    first = await ask(db_session, owner, "السعر ده منين؟")
    await answered_turn(
        db_session,
        owner,
        question="السعر ده منين؟",
        reply=first,
        minutes_ago=5,
    )

    again = await ask(db_session, owner, "مصدر الكلام ده؟")

    assert again is not None and SHAHID_PAGE in again


async def test_two_recent_replies_with_different_figures_make_it_ask_which(db_session):
    owner = await make_owner(db_session)
    await answered_turn(
        db_session,
        owner,
        question="شاهد بكام في مصر؟",
        reply="الاشتراك بـ 13.99 دولار في الشهر.",
        page=SHAHID_PAGE,
        minutes_ago=30,
    )
    await answered_turn(
        db_session,
        owner,
        question="وشاهد بكام في الشهر لو الباقة الاساسية؟",
        reply="الاشتراك بـ 9.99 دولار في الشهر.",
        page=SHAHID_PAGE_2,
        minutes_ago=10,
    )

    shown = await ask(db_session, owner, "سعر شاهد ده جبته منين؟")

    assert shown is not None
    assert shown.startswith("تقصد أنهي رد")
    assert "13.99" in shown and "9.99" in shown
    assert "المصدر:" not in shown


async def test_naming_the_figure_settles_which_reply_he_means(db_session):
    owner = await make_owner(db_session)
    await answered_turn(
        db_session,
        owner,
        question="شاهد بكام في مصر؟",
        reply="الاشتراك بـ 13.99 دولار في الشهر.",
        page=SHAHID_PAGE,
        minutes_ago=30,
    )
    await answered_turn(
        db_session,
        owner,
        question="وشاهد بكام في الشهر لو الباقة الاساسية؟",
        reply="الاشتراك بـ 9.99 دولار في الشهر.",
        page=SHAHID_PAGE_2,
        minutes_ago=10,
    )

    shown = await ask(db_session, owner, "الـ 13.99 دي منين؟")

    assert shown is not None
    assert shown.startswith("«" + SHAHID_PAGE + "»")
    assert SHAHID_PAGE_2 not in shown


async def test_a_figure_no_recent_reply_carried_is_told_so_plainly(db_session):
    owner = await make_owner(db_session)
    await answered_turn(
        db_session,
        owner,
        question="شاهد بكام في مصر؟",
        reply="الاشتراك بـ 13.99 دولار في الشهر.",
        page=SHAHID_PAGE,
    )

    shown = await ask(db_session, owner, "الـ 49.99 دي منين؟")

    assert shown == "مفيش رد قريب فيه 49.99. تقصد رد تاني؟"
    assert "shahid" not in shown and "المصدر:" not in shown


async def test_the_read_keeps_the_evidence_hash_and_fetch_time_for_a_recheck(db_session):
    owner = await make_owner(db_session)
    await answered_turn(
        db_session,
        owner,
        question="شاهد بكام في مصر؟",
        reply="الاشتراك بـ 13.99 دولار في الشهر.",
        page=SHAHID_PAGE,
    )

    replies = await provenance.recent_replies(
        db_session, owner_id=owner, current_turn=None
    )

    span = replies[0].claims[0].spans[0]
    assert span.evidence_hash and span.fetched_at is not None
    assert span.url == "https://shahid.mbc.net/ar/subscribe"


# ---------------------------------------------------------------------------
# In the live path
# ---------------------------------------------------------------------------


async def test_the_question_is_answered_from_the_ledger_without_the_model(
    db_session,
):
    owner = uuid.uuid4()
    channels = await seed_person(db_session, owner)
    await answered_turn(
        db_session,
        owner,
        question="شاهد بكام في مصر؟",
        reply="الاشتراك بـ 13.99 دولار في الشهر.",
        page=SHAHID_PAGE,
    )
    client = ScriptedClient()  # a model call would raise
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await service.draft_for_inbound(
        account={"id": channels["telegram"]["account_id"], "owner_id": owner},
        recipient_id=channels["telegram"]["recipient_id"],
        inbound_text="السعر ده منين؟",
        provider_message_id="tg:prov1",
        provider="telegram",
    )

    assert result["status"] == "drafted"
    assert result["reply"].startswith("«" + SHAHID_PAGE + "»")
    assert client.calls == []


async def test_an_ordinary_question_still_goes_to_the_model(db_session):
    owner = uuid.uuid4()
    channels = await seed_person(db_session, owner)
    client = ScriptedClient("تمام يا أحمد.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await service.draft_for_inbound(
        account={"id": channels["telegram"]["account_id"], "owner_id": owner},
        recipient_id=channels["telegram"]["recipient_id"],
        inbound_text="من فين اشتري اشتراك شاهد؟",
        provider_message_id="tg:prov2",
        provider="telegram",
    )

    assert result["status"] == "drafted"
    assert len(client.calls) == 1


# ---------------------------------------------------------------------------
# Round two: nothing cut in silence, no false line, resolve before refusing
# ---------------------------------------------------------------------------


async def six_claim_turn(session, owner):
    turn = await unified.open_or_new_turn(
        session,
        owner_id=owner,
        person_id=owner,
        text_body="قارنلي الباقات كلها",
        provider="telegram",
    )
    turn_id = turn["id"]
    entries = [
        claim_ledger.LedgerEntry(
            claim=claim_ledger.Claim(
                sentence=f"الباقة رقم {n} بـ {n}0 جنيه",
                claim_type="money",
                figure=f"{n}0",
                subject_key=None,
            ),
            spans=(
                claim_ledger.SupportSpan(
                    sentence=f"باقة {n} سعرها {n}0 جنيه",
                    kind="web",
                    url=f"https://example.test/p{n}",
                    domain="example.test",
                ),
            ),
        )
        for n in range(1, 7)
    ]
    await claim_ledger.record(
        session, owner_id=owner, turn_id=turn_id, surface="telegram", entries=entries
    )
    await unified.finish_turn(
        session, turn_id=turn_id, status="answered", reply_text="..."
    )
    await session.commit()


async def test_a_cut_at_the_cap_is_said_in_the_same_answer(db_session):
    owner = await make_owner(db_session)
    await six_claim_turn(db_session, owner)

    shown = await ask(db_session, owner, "مصدر الكلام ده؟")

    assert shown is not None
    assert shown.count("المصدر:") == provenance.MAX_CLAIMS_SHOWN
    assert "وفي 2 جمل تانية" in shown
    assert "اسألني عن أي واحدة وأجيبلك مصدرها" in shown


async def test_nothing_is_said_about_a_cut_when_nothing_was_cut(db_session):
    owner = await make_owner(db_session)
    await answered_turn(
        db_session,
        owner,
        question="شاهد بكام في مصر؟",
        reply="الاشتراك بـ 13.99 دولار في الشهر.",
        page=SHAHID_PAGE,
    )

    shown = await ask(db_session, owner, "مصدر الكلام ده؟")

    assert shown is not None and "جمل تانية" not in shown


async def test_with_no_turn_to_look_up_it_claims_nothing_either_way(db_session):
    owner = await make_owner(db_session)
    await answered_turn(
        db_session,
        owner,
        question="شاهد بكام في مصر؟",
        reply="الاشتراك بـ 13.99 دولار في الشهر.",
        page=SHAHID_PAGE,
    )

    assert (
        await provenance.answer(
            db_session, owner_id=owner, question="السعر ده منين؟", current_turn=None
        )
        is None
    )


async def test_without_unified_channels_the_model_answers_not_a_false_line(
    db_session,
):
    owner = uuid.uuid4()
    channels = await seed_person(db_session, owner)
    client = ScriptedClient("مش قادر أتأكد من المصدر هنا.")
    service = BrainService(
        db_session,
        settings=brain_settings(unified_channels=False),
        client=client,
    )

    result = await service.draft_for_inbound(
        account={"id": channels["telegram"]["account_id"], "owner_id": owner},
        recipient_id=channels["telegram"]["recipient_id"],
        inbound_text="السعر ده منين؟",
        provider_message_id="tg:prov3",
        provider="telegram",
    )

    # The ordinary path ran: the model was asked, and what comes back is not
    # the ledger's line about a source it never looked for.
    assert len(client.calls) == 1
    assert result["reply"] != provenance.NO_SAVED_SOURCE


@pytest.mark.parametrize(
    "message",
    [
        "منين خدت كورس الفيزياء؟",
        "من فين جبت فلوس الاشتراك؟",
        "من فين عرفت اسم المدرس بتاع الكيمياء؟",
    ],
)
async def test_a_where_from_question_about_something_i_never_said_goes_on(
    db_session, message
):
    owner = await make_owner(db_session)
    await answered_turn(
        db_session,
        owner,
        question="شاهد بكام في مصر؟",
        reply="الاشتراك بـ 13.99 دولار في الشهر.",
        page=SHAHID_PAGE,
    )

    assert provenance.asks_for_source(message)  # the shape alone would match
    assert await ask(db_session, owner, message) is None


async def test_the_same_shape_about_what_i_did_say_is_still_answered(db_session):
    owner = await make_owner(db_session)
    await answered_turn(
        db_session,
        owner,
        question="شاهد بكام في مصر؟",
        reply="الاشتراك بـ 13.99 دولار في الشهر.",
        page=SHAHID_PAGE,
    )

    for message in ("من فين جبت سعر الاشتراك؟", "سعر شاهد جبته منين؟"):
        shown = await ask(db_session, owner, message)
        assert shown is not None and shown.startswith("«" + SHAHID_PAGE + "»")


async def test_a_nearby_question_reaches_the_model_in_the_live_path(db_session):
    owner = uuid.uuid4()
    channels = await seed_person(db_session, owner)
    await answered_turn(
        db_session,
        owner,
        question="شاهد بكام في مصر؟",
        reply="الاشتراك بـ 13.99 دولار في الشهر.",
        page=SHAHID_PAGE,
    )
    client = ScriptedClient("ملقتش حاجة عن الكورس ده.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await service.draft_for_inbound(
        account={"id": channels["telegram"]["account_id"], "owner_id": owner},
        recipient_id=channels["telegram"]["recipient_id"],
        inbound_text="منين خدت كورس الفيزياء؟",
        provider_message_id="tg:prov4",
        provider="telegram",
    )

    assert len(client.calls) == 1
    assert result["reply"] != provenance.NO_SAVED_SOURCE
    assert "المصدر:" not in result["reply"]


async def test_a_figure_with_something_else_unresolved_still_goes_to_the_model(
    db_session,
):
    owner = await make_owner(db_session)
    await answered_turn(
        db_session,
        owner,
        question="شاهد بكام في مصر؟",
        reply="الاشتراك بـ 13.99 دولار في الشهر.",
        page=SHAHID_PAGE,
    )

    assert provenance.asks_for_source("منين خدت كورس الفيزياء بـ 300 جنيه؟")
    assert (
        await ask(db_session, owner, "منين خدت كورس الفيزياء بـ 300 جنيه؟") is None
    )


async def test_a_figure_he_names_that_i_did_say_is_still_sourced(db_session):
    owner = await make_owner(db_session)
    await answered_turn(
        db_session,
        owner,
        question="شاهد بكام في مصر؟",
        reply="الاشتراك بـ 13.99 دولار في الشهر.",
        page=SHAHID_PAGE,
    )

    shown = await ask(db_session, owner, "الـ 13.99 دي منين؟")

    assert shown is not None and shown.startswith("«" + SHAHID_PAGE + "»")


async def test_the_no_such_figure_line_reaches_him_in_the_live_path(db_session):
    owner = uuid.uuid4()
    channels = await seed_person(db_session, owner)
    await answered_turn(
        db_session,
        owner,
        question="شاهد بكام في مصر؟",
        reply="الاشتراك بـ 13.99 دولار في الشهر.",
        page=SHAHID_PAGE,
    )
    client = ScriptedClient()
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await service.draft_for_inbound(
        account={"id": channels["telegram"]["account_id"], "owner_id": owner},
        recipient_id=channels["telegram"]["recipient_id"],
        inbound_text="الـ 49.99 دي منين؟",
        provider_message_id="tg:prov5",
        provider="telegram",
    )

    assert result["reply"] == "مفيش رد قريب فيه 49.99. تقصد رد تاني؟"
    assert client.calls == []


# ---------------------------------------------------------------------------
# Batch 35: a figure he put in the question a reply answered is carried by it
# ---------------------------------------------------------------------------


async def test_a_figure_only_his_own_question_carried_is_not_called_missing(
    db_session,
):
    owner = await make_owner(db_session)
    await answered_turn(
        db_session,
        owner,
        question="شاهد بـ 49 جنيه؟",
        reply="أيوه، ده السعر الرسمي.",
    )

    shown = await ask(db_session, owner, "من فين جبت 49؟")

    assert shown is not None
    assert "مفيش رد قريب" not in shown
    assert shown == provenance.no_source_for_figure(["49"])


async def test_a_figure_nobody_carried_in_a_reply_or_a_question_is_still_missing(
    db_session,
):
    owner = await make_owner(db_session)
    await answered_turn(
        db_session,
        owner,
        question="شاهد بـ 49 جنيه؟",
        reply="أيوه، ده السعر الرسمي.",
    )

    shown = await ask(db_session, owner, "من فين جبت 77؟")

    assert shown == "مفيش رد قريب فيه 77. تقصد رد تاني؟"


async def test_two_turns_one_with_the_figure_in_a_span_answers_from_that_span(
    db_session,
):
    owner = await make_owner(db_session)
    await answered_turn(
        db_session,
        owner,
        question="أنغامي بكام؟",
        reply="الاشتراك بـ 49 جنيه.",
        page="اشتراك أنغامي بلس 49 جنيه في الشهر",
        domain="anghami.com",
        url="https://anghami.com/plus",
        minutes_ago=30,
    )
    await answered_turn(
        db_session,
        owner,
        question="شاهد بـ 49 جنيه؟",
        reply="أيوه، ده السعر الرسمي.",
        minutes_ago=5,
    )

    shown = await ask(db_session, owner, "من فين جبت 49؟")

    assert shown is not None
    assert "تقصد أنهي رد" not in shown
    assert "anghami.com" in shown


async def test_a_span_with_another_figure_is_not_shown_for_the_question_figure(
    db_session,
):
    owner = await make_owner(db_session)
    await answered_turn(
        db_session,
        owner,
        question="شاهد بـ 49 جنيه؟",
        reply="الاشتراك بـ 13.99 دولار في الشهر",
        page=SHAHID_PAGE,
    )

    shown = await ask(db_session, owner, "من فين جبت 49؟")

    assert shown == provenance.no_source_for_figure(["49"])
    assert "shahid.mbc.net" not in shown


async def test_compose_cannot_index_an_empty_claim_list():
    empty = provenance.StoredReply(turn_id="t", question="q", claims=())
    other = provenance.StoredReply(turn_id="u", question="q", claims=())
    shown = provenance.compose(
        provenance.Pick(choices=(empty, other)), "من فين جبت 49؟"
    )
    assert shown == provenance.NO_SAVED_SOURCE

"""Train times and off-context offers, the two the report called out."""

from datetime import date

from app import timetable
from app.brain import off_context
from app.brain import drafting as drafting_module
from app.brain.drafting import BrainService

from tests.test_brain_drafting import (
    ScriptedClient,
    account_for,
    brain_settings,
    db_session,
    identities,
)
from tests.test_integration_outbox_flow import seed_connector


def test_a_train_time_question_is_recognised():
    assert timetable.looks_like_train_time_question(
        "إمتى ميعاد قطار القاهرة أسوان بكرة؟"
    )
    assert not timetable.looks_like_train_time_question("السلام عليكم")
    assert not timetable.looks_like_train_time_question("عايز أذاكر فيزياء")


def test_only_times_printed_in_the_results_are_used():
    results = [
        {"title": "مواعيد القطارات", "snippet": "أول قطار 12:05 وآخر قطار 23:25"},
        {"title": "حجز", "snippet": "من غير توقيت"},
    ]
    assert timetable.times_in(results) == ["12:05", "23:25"]


def test_no_time_in_the_results_means_no_answer():
    results = [{"title": "قطارات مصر", "snippet": "احجز تذكرتك من الموقع"}]
    assert timetable.build_answer(results, today=date(2026, 12, 7)) is None


def test_the_answer_states_the_date_and_says_the_table_is_not_live():
    results = [{"title": "مواعيد", "snippet": "أول قطار 12:05"}]
    answer = timetable.build_answer(results, today=date(2026, 12, 7))

    assert "12:05" in answer
    assert "2026-12-07" in answer
    assert "مش لحظي" in answer


def test_an_offered_song_nobody_mentioned_is_dropped():
    sources = ["السلام عليكم", "تمام، إيه الأخبار؟"]
    reply = "تمام يا أحمد. لو الأغنية دي عايز تسمعها قوللي هبعتها لك."

    cleaned, removed = off_context.strip_invented_artifacts(reply, sources)

    assert removed == ["أغنية"]
    assert "هبعتها" not in cleaned
    assert "تمام يا أحمد" in cleaned


def test_an_offered_file_he_asked_for_is_kept():
    sources = ["ابعتلي الملف بتاع المذاكرة"]
    reply = "تمام، هبعتلك الملف حالًا."

    cleaned, removed = off_context.strip_invented_artifacts(reply, sources)

    assert removed == []
    assert cleaned == reply


async def test_a_train_question_is_answered_from_search_without_the_model(
    db_session, identities, monkeypatch
):
    await seed_connector(db_session, identities)

    async def results_for(text):
        return [
            {
                "title": "مواعيد قطارات القاهرة أسوان",
                "snippet": "أول قطار 12:05 وآخر قطار 23:25",
                "url": "https://example.com/trains",
            }
        ]

    monkeypatch.setattr(
        drafting_module.web_search, "looks_like_question", lambda text: True
    )
    async def outcome_for(text, **_kwargs):
        return drafting_module.web_search.SearchOutcome("ok", await results_for(text))

    monkeypatch.setattr(drafting_module.web_search, "search_outcome", outcome_for)

    client = ScriptedClient()  # the model must not be called
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="إمتى ميعاد قطار القاهرة أسوان بكرة؟",
        provider_message_id="wamid.TRAIN1",
    )

    assert client.calls == []
    assert "12:05" in result["reply"]
    assert "مش لحظي" in result["reply"]

"""Batch 47: the second model call is spent only when there is something to remember.

Measured on 42h: every inbound of 40 characters or more cost two model calls,
the reply and the memory extraction, a plain question included. Batch 49
narrowed where the call is skipped: only a question about the service itself.
These tests keep the counts for the turn shapes that must not change.
"""

import pytest

from app import web_search
from app.brain import drafting as drafting_module
from app.brain.drafting import BrainService

from tests.test_brain_drafting import (
    ScriptedClient,
    brain_settings,
    db_session,
    identities,
)
from tests.test_integration_outbox_flow import seed_connector
from tests.test_round_thirty_evidence import _reply


GREETING = "السلام عليكم"
PHOTO = "[بعت صورة]"
SHORT_QUESTION = "ايه الفرق بين السرعة والتسارع؟"
PURE_QUESTION = "ممكن تقولي ازاي اذاكر فيزياء بشكل منظم قبل الامتحان؟"
FACT_AND_QUESTION = "أنا طالب في ثانوي وبذاكر فيزياء، أعمل إيه؟"

DRAFT = "ابدأ بالقوانين الأساسية وحل مسائل قصيرة."


async def _calls(db_session, identities, monkeypatch, text, tag):
    await seed_connector(db_session, identities)

    async def fake_search(query, **kw):
        return web_search.SearchOutcome("ok", [], providers=["stubbed"])

    monkeypatch.setattr(web_search, "search_outcome", fake_search)
    client = ScriptedClient(*([DRAFT] + ["[]"] * 7))
    service = BrainService(
        db_session, settings=brain_settings(llm_extract_memory=True), client=client
    )
    await _reply(service, identities, text, tag)
    return client.calls


def _purposes(calls):
    """What each model call was for, so a wasteful one is visible."""
    out = []
    for call in calls:
        head = getattr(call[0], "content", "") or ""
        out.append("extract" if "استخرج الحقائق" in head else "draft")
    return out


def test_the_boundary_between_a_service_question_and_an_ordinary_one():
    assert drafting_module._asks_about_the_service("الاشتراك بكام؟") is True
    assert drafting_module._asks_about_the_service("الباقة فيها إيه؟") is True
    assert drafting_module._asks_about_the_service(PURE_QUESTION) is False
    assert drafting_module._asks_about_the_service(FACT_AND_QUESTION) is False
    assert drafting_module._asks_about_the_service("بذاكر فيزياء كل يوم الصبح") is False
    assert drafting_module._asks_about_the_service("") is False
    # Not a question: keep the extraction call.
    assert drafting_module._asks_about_the_service("ممكن تقولي ازاي اذاكر") is False
    # A fact behind a و, and a request with a tag question.
    assert drafting_module._asks_about_the_service("وعندي سؤال كدا مفيش ارباح ؟") is False
    assert (
        drafting_module._asks_about_the_service(
            "بس وقت المذاكرة لو سالتك على حاجة في المذاكرة تجاوبني عادي، تمام؟"
        )
        is False
    )


@pytest.mark.asyncio
async def test_an_ordinary_question_keeps_its_extraction_call(
    db_session, identities, monkeypatch
):
    calls = await _calls(db_session, identities, monkeypatch, PURE_QUESTION, "C1")
    assert _purposes(calls) == ["draft", "extract"]


@pytest.mark.asyncio
async def test_a_fact_with_a_question_still_costs_two_model_calls(
    db_session, identities, monkeypatch
):
    calls = await _calls(db_session, identities, monkeypatch, FACT_AND_QUESTION, "C2")
    assert _purposes(calls) == ["draft", "extract"]


@pytest.mark.asyncio
async def test_a_statement_about_him_costs_two_model_calls(
    db_session, identities, monkeypatch
):
    calls = await _calls(
        db_session,
        identities,
        monkeypatch,
        "أنا طالب في ثانوي وبذاكر فيزياء كل يوم الصبح قبل المدرسة",
        "C3",
    )
    assert _purposes(calls) == ["draft", "extract"]


@pytest.mark.asyncio
async def test_a_greeting_costs_no_model_call(db_session, identities, monkeypatch):
    calls = await _calls(db_session, identities, monkeypatch, GREETING, "C4")
    assert calls == []


@pytest.mark.asyncio
async def test_a_photo_costs_no_model_call(db_session, identities, monkeypatch):
    calls = await _calls(db_session, identities, monkeypatch, PHOTO, "C5")
    assert calls == []


@pytest.mark.asyncio
async def test_a_short_question_costs_one_model_call(
    db_session, identities, monkeypatch
):
    calls = await _calls(db_session, identities, monkeypatch, SHORT_QUESTION, "C6")
    assert _purposes(calls) == ["draft"]

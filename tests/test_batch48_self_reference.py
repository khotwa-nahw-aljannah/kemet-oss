"""Batch 48: a question that carries a fact about him keeps its extraction call.

A fact carried by a possessive, a prepositional pronoun, a feeling verb, a
family member or his own exams must never read as a question about the app,
or the fact is never extracted. Batch 49 narrowed where the extraction call
is skipped to questions about the service itself, and these four sentences
stay on the extracting side.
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


DRAFT = "ابدأ بالقواعد الأساسية وحل مسائل قصيرة."

# Each one asks something and carries a fact about him.
CARRIES_A_FACT = (
    "ممكن تقولي امتحاناتي في الفيزياء والكيمياء هتكون امتى؟",
    "الفيزياء صعبة عليّ قوي، أذاكرها إزاي قبل الامتحان؟",
    "بحس إني مش فاهم الكيمياء خالص، أعمل إيه؟",
    "مراتي بتشتكي من صوابع رجليها، أعملها إيه؟",
)

PURE_QUESTION = "ممكن تقولي ازاي اذاكر فيزياء بشكل منظم قبل الامتحان؟"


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
    purposes = []
    for call in client.calls:
        head = getattr(call[0], "content", "") or ""
        purposes.append("extract" if "استخرج الحقائق" in head else "draft")
    return purposes


@pytest.mark.parametrize("text", CARRIES_A_FACT)
def test_a_fact_behind_a_pronoun_is_not_a_pure_question(text):
    assert drafting_module._asks_about_the_service(text) is False, text


@pytest.mark.parametrize("text", CARRIES_A_FACT)
@pytest.mark.asyncio
async def test_a_question_that_carries_a_fact_keeps_the_extraction_call(
    db_session, identities, monkeypatch, text
):
    purposes = await _calls(db_session, identities, monkeypatch, text, "S")
    assert purposes == ["draft", "extract"], text


SERVICE_QUESTION = (
    "ممكن تقولي الاشتراك في الباقة الشهرية بيتجدد لوحده ولا لازم أدفع كل شهر؟"
)


@pytest.mark.asyncio
async def test_a_service_question_costs_one_call(
    db_session, identities, monkeypatch
):
    purposes = await _calls(
        db_session, identities, monkeypatch, SERVICE_QUESTION, "P"
    )
    assert purposes == ["draft"]


@pytest.mark.asyncio
async def test_an_ordinary_question_keeps_its_extraction_call(
    db_session, identities, monkeypatch
):
    purposes = await _calls(db_session, identities, monkeypatch, PURE_QUESTION, "Q")
    assert purposes == ["draft", "extract"]

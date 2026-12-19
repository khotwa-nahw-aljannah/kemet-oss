"""Batch 50: the self-reference list is what keeps a question about the app
that also talks about him on the extracting side.

«التطبيق بيفصل عندي كتير» and «الاشتراك بكام وأنا طالب في ثانوي» both name the
service, so by vocabulary alone they are service questions. The only thing
that keeps their extraction call is the self-reference list. The last test
empties that list and shows both would slip through.
"""

import re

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


DRAFT = "جرّب تقفل التطبيق وتفتحه تاني، ولو فضل بيفصل قولي."

# They ask about the app and carry something about him.
SAFETY_NET = (
    "ممكن تقولي الاشتراك بكام وأنا طالب في ثانوي؟",
)

# This one is 34 characters, under MIN_TEXT_FOR_EXTRACTION, so the length gate
# already keeps its call whatever the self-reference list says. It is here as
# a boundary check only.
SHORT_NET = "التطبيق بيفصل عندي كتير، أعمل إيه؟"

# The same shape, carried by a parent instead of a pronoun.
FAMILY = (
    "والدي بيسأل الاشتراك بكام، أرد عليه إيه؟",
    "والدتي بتسأل الاشتراك بكام، أرد عليها إيه؟",
    "والدها بيسأل الاشتراك بكام، أرد عليه إيه؟",
    "والده بيسأل الاشتراك بكام، أرد عليه إيه؟",
)


async def _purposes(db_session, identities, monkeypatch, text, tag):
    await seed_connector(db_session, identities)

    async def fake_search(query, **kw):
        return web_search.SearchOutcome("ok", [], providers=["stubbed"])

    monkeypatch.setattr(web_search, "search_outcome", fake_search)
    client = ScriptedClient(*([DRAFT] + ["[]"] * 7))
    service = BrainService(
        db_session, settings=brain_settings(llm_extract_memory=True), client=client
    )
    await _reply(service, identities, text, tag)
    out = []
    for call in client.calls:
        head = getattr(call[0], "content", "") or ""
        out.append("extract" if "استخرج الحقائق" in head else "draft")
    return out


@pytest.mark.parametrize("text", SAFETY_NET + (SHORT_NET,) + FAMILY)
def test_the_self_reference_keeps_it_off_the_service_side(text):
    assert drafting_module._asks_about_the_service(text) is False, text


@pytest.mark.parametrize("text", SAFETY_NET + FAMILY)
@pytest.mark.asyncio
async def test_it_still_costs_two_model_calls(
    db_session, identities, monkeypatch, text
):
    purposes = await _purposes(db_session, identities, monkeypatch, text, "N")
    assert purposes == ["draft", "extract"], text


@pytest.mark.asyncio
async def test_the_short_one_is_already_covered_by_the_length_gate(
    db_session, identities, monkeypatch
):
    assert len(SHORT_NET) < drafting_module.MIN_TEXT_FOR_EXTRACTION
    purposes = await _purposes(db_session, identities, monkeypatch, SHORT_NET, "S")
    assert purposes == ["draft"]


@pytest.mark.parametrize("text", SAFETY_NET + (SHORT_NET,) + FAMILY)
def test_without_the_self_reference_list_these_would_slip_through(
    monkeypatch, text
):
    monkeypatch.setattr(drafting_module, "_SELF_REFERENCE", re.compile(r"(?!)"))
    assert drafting_module._asks_about_the_service(text) is True, text

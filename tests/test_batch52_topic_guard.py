"""Batch 52: a question about health, religion, money or the law still searches.

Batch 51 skips the search for a question that is only advice or only a
definition. The reviewer found the hole in that: «إيه أحسن طريقة لعلاج
الصداع؟» has the shape of advice, and answering it from memory is the one place
where being wrong costs him something he cannot check. So a message that names
a topic on the health, religion or money-and-law list keeps its search, and the
last test here empties the list to show those eight sentences would otherwise
slip through.
"""

import pytest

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


DRAFT = "جرب تحدد أولوية واحدة للنهارده وتخلصها قبل أي حاجة تانية."

# The reviewer's eight: all advice or definition shapes, all about something a
# wrong answer could cost him.
COSTLY_TOPICS = (
    "إيه أحسن طريقة لعلاج الصداع؟",
    "تنصحني أعمل إيه مع ألم ضهري؟",
    "إيه أحسن طريقة أخس بيها وزن؟",
    "يعني إيه فيتامين د؟",
    "إيه معنى الأنيميا؟",
    "إيه معنى الزكاة في الإسلام؟",
    "يعني إيه الإيجار المنتهي بالتمليك؟",
    "إيه أحسن طريقة أشتري بيها موبايل؟",
)


def _has_a_skippable_shape(text):
    folded = drafting_module.sourcing.normalise(text)
    shapes = drafting_module._ADVICE_SHAPES + drafting_module._DEFINITION_SHAPES
    return any(shape in folded for shape in shapes)


async def _searches(db_session, identities, monkeypatch, text, tag):
    await seed_connector(db_session, identities)
    calls = []

    async def spy(self, inbound_text, *, number_question):
        calls.append((inbound_text, number_question))
        return {"status": "ok", "results": [], "accepted": [], "cursor": None}

    monkeypatch.setattr(BrainService, "_search_for", spy)
    client = ScriptedClient(*([DRAFT] + ["[]"] * 7))
    service = BrainService(
        db_session, settings=brain_settings(llm_extract_memory=True), client=client
    )
    await _reply(service, identities, text, tag)
    return calls


@pytest.mark.parametrize("text", COSTLY_TOPICS)
def test_the_shape_alone_would_have_skipped_it(text):
    # Without the topic list these are exactly the questions batch 51 skips.
    assert _has_a_skippable_shape(text), text


@pytest.mark.parametrize("text", COSTLY_TOPICS)
def test_a_costly_topic_is_not_pure_advice(text):
    from app.brain.drafting import _purely_advice_or_definition

    assert _purely_advice_or_definition(text) is False, text


@pytest.mark.parametrize("text", COSTLY_TOPICS)
@pytest.mark.asyncio
async def test_a_costly_topic_still_searches(
    db_session, identities, monkeypatch, text
):
    calls = await _searches(db_session, identities, monkeypatch, text, "T")
    assert len(calls) == 1, text


@pytest.mark.parametrize("text", COSTLY_TOPICS)
def test_without_the_topic_list_these_would_skip(monkeypatch, text):
    from app.brain.drafting import _purely_advice_or_definition

    monkeypatch.setattr(drafting_module, "_TOPIC_MARKERS", ())
    assert _purely_advice_or_definition(text) is True, text

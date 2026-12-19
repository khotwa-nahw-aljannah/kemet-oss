"""Batch 53: the rest of the words the reviewer found slipping through.

Batch 52's list covered the sentences in the reviewer's first pass. The second
pass found the same hole in words the list did not have: صحتي, الدكتور, طبيب,
مستشفى, اكتئاب, قلق, نفسي, حمل, الربا, فلوس, راتب, مرتب, ميزانية, and السنة
النبوية. All of them keep the search now, and «الم» stays out on purpose
because it sits inside المذاكرة.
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


DRAFT = "جرب تبدأ بأصغر خطوة النهارده وتشوف النتيجة بكره."

NEW_TOPICS = (
    "إيه أحسن طريقة أحافظ بيها على صحتي؟",
    "تنصحني أعمل إيه قبل ما أروح للدكتور؟",
    "إيه أحسن طريقة أختار بيها طبيب أسنان؟",
    "يعني إيه مستشفى خاص؟",
    "إيه معنى الاكتئاب؟",
    "تنصحني أعمل إيه لما أحس بقلق؟",
    "إيه أحسن طريقة أهتم بصحتي النفسية؟",
    "يعني إيه حمل خارج الرحم؟",
    "إيه معنى الربا في الإسلام؟",
    "إيه أحسن طريقة أوفر بيها فلوس؟",
    "يعني إيه راتب ثابت؟",
    "إيه أحسن طريقة أرتب بيها مرتبي؟",
    "يعني إيه ميزانية شهرية؟",
    "إيه معنى السنة النبوية؟",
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


@pytest.mark.parametrize("text", NEW_TOPICS)
def test_the_shape_alone_would_have_skipped_it(text):
    assert _has_a_skippable_shape(text), text


@pytest.mark.parametrize("text", NEW_TOPICS)
def test_a_costly_topic_is_not_pure_advice(text):
    from app.brain.drafting import _purely_advice_or_definition

    assert _purely_advice_or_definition(text) is False, text


@pytest.mark.parametrize("text", NEW_TOPICS)
@pytest.mark.asyncio
async def test_a_costly_topic_still_searches(
    db_session, identities, monkeypatch, text
):
    calls = await _searches(db_session, identities, monkeypatch, text, "N")
    assert len(calls) == 1, text


@pytest.mark.parametrize("text", NEW_TOPICS)
def test_without_the_topic_list_these_would_skip(monkeypatch, text):
    from app.brain.drafting import _purely_advice_or_definition

    monkeypatch.setattr(drafting_module, "_TOPIC_MARKERS", ())
    assert _purely_advice_or_definition(text) is True, text


def test_the_word_that_stays_out():
    from app.brain.drafting import _purely_advice_or_definition

    # «الم» is inside المذاكرة, so it is not a marker and plain study advice
    # still skips its search.
    assert "الم" not in drafting_module._TOPIC_MARKERS
    assert _purely_advice_or_definition("إيه أحسن طريقة للمذاكرة؟") is True

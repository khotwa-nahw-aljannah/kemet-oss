"""Batch 55: the fourth pass of words, and the pilgrimage word on its own.

Added: مغص، دوخه، اسهال، فيروس، عدوى، مناعه، ضرس، اسنان، مرهق، تعبان
(health), وضوء، العمره، توبه، تفسير، الحج (religion), اسهم، توكيل، ادخار، دخر
(money and law).

«حج» is deliberately not a marker: he says «حجة» for a reason or an argument all
the time, and «حج» sits inside it. Only «الحج» is in, and it still has to be
measured against «الحجة» — see the test at the bottom.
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


DRAFT = "جرب تقسم المذاكرة لفترات قصيرة وتشوف الفرق."

NEW_TOPICS = (
    "إيه أحسن طريقة أعالج بيها المغص؟",
    "تنصحني أعمل إيه لو جالي دوخة؟",
    "إيه أحسن طريقة أوقف بيها الإسهال؟",
    "يعني إيه فيروس موسمي؟",
    "إيه معنى عدوى بكتيرية؟",
    "إيه أحسن طريقة أقوي بيها مناعتي؟",
    "إيه أحسن طريقة أنضف بيها ضرسي؟",
    "إيه أحسن طريقة أنضف بيها أسناني؟",
    "إيه أحسن طريقة أرتاح بيها لما أكون مرهق؟",
    "تنصحني أعمل إيه وأنا تعبان ومش قادر أذاكر؟",
    "يعني إيه الوضوء؟",
    "إيه أحسن طريقة أستعد بيها للعمرة؟",
    "يعني إيه التوبة؟",
    "إيه معنى التفسير في الأحلام؟",
    "إيه أحسن طريقة أستعد بيها للحج؟",
    "إيه معنى الأسهم؟",
    "يعني إيه توكيل رسمي؟",
    "إيه معنى الادخار؟",
    "إيه أحسن طريقة أبدأ بيها الدخر؟",
)

SABOTAGE = NEW_TOPICS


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
    calls = await _searches(db_session, identities, monkeypatch, text, "M")
    assert len(calls) == 1, text


@pytest.mark.parametrize("text", SABOTAGE)
def test_without_the_topic_list_these_would_skip(monkeypatch, text):
    from app.brain.drafting import _purely_advice_or_definition

    monkeypatch.setattr(drafting_module, "_TOPIC_MARKERS", ())
    assert _purely_advice_or_definition(text) is True, text


def test_the_short_word_حج_counts_only_as_a_whole_word():
    # batch 56 made «حج» a marker, but only as a whole word: «حجة» and «حجز» stay
    # out, which is why the word is listed as whole-word rather than plain.
    from app.brain.drafting import _WHOLE_WORD_MARKERS, _names_a_costly_topic

    assert "حج" in _WHOLE_WORD_MARKERS
    assert "الحج" in drafting_module._TOPIC_MARKERS
    assert _names_a_costly_topic("يعني إيه حجة؟") is False
    assert _names_a_costly_topic("عندي حجز بكرة") is False


def test_the_reason_word_is_not_treated_as_the_pilgrimage_word():
    from app.brain.drafting import _names_a_costly_topic, _purely_advice_or_definition

    # «الحجة» and «الحجج» mean a reason or an argument, and he says them often.
    assert _names_a_costly_topic("الحجة بتاعتي قوية في الموضوع ده") is False
    assert _names_a_costly_topic("وريني الحجج بتاعتك") is False
    assert _purely_advice_or_definition("يعني إيه الحجة؟") is True
    # the pilgrimage word itself is still a costly topic, in any position
    assert _names_a_costly_topic("رايح الحج السنة دي") is True
    assert _names_a_costly_topic("رايح للحج السنة دي") is True
    assert _names_a_costly_topic("إيه أحسن طريقة أستعد بيها للحج؟") is True

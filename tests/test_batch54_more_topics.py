"""Batch 54: the third pass of words, and the two that stay out.

Added: كحه، زكام، سخونيه، حراره، نوم، توتر، وسواس، ارهاق، تطعيم، التهاب،
حساسيه، سرطان، تحليل، فحص (health), صيام، صوم، صايم، طلاق، قران، ميراث، ورث
(religion), مصروف، محامي، مخالفه، سجن (money and law).

Two words are deliberately not markers: «برد», because the markers match inside
the word and «برده» و«بردو» are ordinary speech he uses constantly, and «الم»,
which sits inside المذاكرة. «صايم» is in beside «صوم» because the adjective is
what he would actually write, and it does not contain either noun.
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
    "إيه أحسن طريقة أعالج بيها الكحة؟",
    "تنصحني أعمل إيه لو جالي زكام؟",
    "يعني إيه سخونية داخلية؟",
    "إيه معنى الحرارة العالية؟",
    "إيه أحسن طريقة أنظم بيها نومي؟",
    "تنصحني أعمل إيه مع التوتر؟",
    "إيه معنى الوسواس القهري؟",
    "إيه أحسن طريقة أتخلص بيها من الإرهاق؟",
    "يعني إيه تطعيم إجباري؟",
    "إيه معنى التهاب الحلق؟",
    "تنصحني أعمل إيه مع الحساسية؟",
    "يعني إيه سرطان الجلد؟",
    "إيه أحسن طريقة أعمل بيها تحليل دم؟",
    "يعني إيه فحص طبي؟",
    "إيه أحسن طريقة أصوم بيها صح؟",
    "إيه أحسن طريقة أذاكر وأنا صايم؟",
    "إيه معنى الطلاق في الإسلام؟",
    "إيه أحسن طريقة أقرا بيها القرآن؟",
    "يعني إيه ميراث شرعي؟",
    "إيه معنى ورث الأب؟",
    "إيه أحسن طريقة أوفر بيها المصروف؟",
    "تنصحني أعمل إيه قبل ما أروح لمحامي؟",
    "يعني إيه مخالفة مرورية؟",
    "إيه معنى سجن مؤبد؟",
)


# «زكام» carries «كام», so the count guard already keeps its search whatever the
# topic list says: the marker is belt and braces, and it cannot prove the list.
SABOTAGE = tuple(t for t in NEW_TOPICS if "زكام" not in t)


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


def test_the_zakaam_sentence_is_already_held_by_the_count_guard():
    from app.brain import sourcing

    assert sourcing.question_profile("تنصحني أعمل إيه لو جالي زكام؟").intent == "count"


def test_the_two_words_that_stay_out():
    from app.brain.drafting import _purely_advice_or_definition

    # «برد» would catch «برده» و«بردو», which he says constantly.
    assert "برد" not in drafting_module._TOPIC_MARKERS
    assert _purely_advice_or_definition("تنصحني أعمل إيه برده في المذاكرة؟") is True
    # «الم» is inside المذاكرة.
    assert "الم" not in drafting_module._TOPIC_MARKERS
    assert _purely_advice_or_definition("إيه أحسن طريقة للمذاكرة؟") is True

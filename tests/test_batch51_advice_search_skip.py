"""Batch 51: a question that is only advice or only a definition skips the search.

«أذاكر إزاي؟» and «يعني إيه الفلترة؟» have nothing a search engine answers
better than the model, and every such question spends a round trip on pages
that cannot answer it. The skip is deliberately narrow: a digit, a figure in
words, a price, a date, a count, a named product, an app or the service itself
keeps the search exactly as it is today.
"""

import pytest

from app.brain.drafting import BrainService

from tests.test_brain_drafting import (
    ScriptedClient,
    brain_settings,
    db_session,
    identities,
)
from tests.test_integration_outbox_flow import seed_connector
from tests.test_round_thirty_evidence import _reply


DRAFT = "جرب تذاكر نص ساعة وتاخد راحة عشر دقايق."

# Advice and definitions: these must not search.
ADVICE_OR_DEFINITION = (
    "أذاكر إزاي عشان أنظم وقتي؟",
    "تنصحني أبدأ منين في المذاكرة؟",
    "أعمل إيه عشان أركز أكتر؟",
    "إيه أحسن طريقة للمذاكرة؟",
    "يعني إيه الفلترة؟",
    "إيه معنى التنمر؟",
)

# Everything a source could answer differently keeps its search.
STILL_SEARCHES = (
    "الاشتراك بكام؟",
    "بكام نتفليكس؟",
    "يعني إيه نتفليكس؟",
    "كيميت يعني إيه؟",
    "امتحاناتي هتكون امتى؟",
    "يعني إيه تطبيق تيك توك؟",
    "أذاكر كام ساعة في اليوم؟",
    "يعني إيه باكدج مية وعشرين؟",
)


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


@pytest.mark.parametrize("text", ADVICE_OR_DEFINITION)
@pytest.mark.asyncio
async def test_advice_and_a_definition_do_not_search(
    db_session, identities, monkeypatch, text
):
    calls = await _searches(db_session, identities, monkeypatch, text, "A")
    assert calls == [], text


@pytest.mark.parametrize("text", STILL_SEARCHES)
@pytest.mark.asyncio
async def test_a_question_a_source_can_answer_still_searches(
    db_session, identities, monkeypatch, text
):
    calls = await _searches(db_session, identities, monkeypatch, text, "B")
    assert len(calls) == 1, text


def test_the_classifier_is_narrow():
    from app.brain.drafting import _purely_advice_or_definition

    for text in ADVICE_OR_DEFINITION:
        assert _purely_advice_or_definition(text) is True, text
    for text in STILL_SEARCHES:
        assert _purely_advice_or_definition(text) is False, text
    # One word in the wrong place keeps the strict treatment.
    assert _purely_advice_or_definition("أذاكر إزاي في تطبيق زي كيميت؟") is False
    assert _purely_advice_or_definition("") is False
    assert _purely_advice_or_definition("أذاكر إزاي؟ ٣ مرات") is False

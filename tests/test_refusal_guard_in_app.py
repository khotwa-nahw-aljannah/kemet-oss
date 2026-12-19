"""A question that needs no source is answered, not refused."""

import asyncio

from app.brain import grounding
from app.brain.drafting import DIRECT_ANSWER_INSTRUCTION, BrainService


def _guard(question, first, second):
    calls = []

    async def ask_again():
        calls.append(DIRECT_ANSWER_INSTRUCTION)
        if isinstance(second, Exception):
            raise second
        return second

    service = BrainService.__new__(BrainService)
    reply = asyncio.run(service._no_refusal_on_ordinary_questions(
        first, inbound_text=question, ask_again=ask_again,
    ))
    return reply, calls


def test_an_ordinary_question_refused_is_asked_once_more():
    reply, calls = _guard(
        "ايه الفرق بين who و whom؟", grounding.HONEST_UNCERTAIN,
        "who للفاعل و whom للمفعول به.",
    )
    assert len(calls) == 1
    assert "whom" in reply


def test_a_live_fact_that_found_nothing_keeps_its_refusal():
    reply, calls = _guard(
        "سعر الدولار النهاردة كام؟", grounding.HONEST_UNCERTAIN, "غير مستخدم",
    )
    assert calls == []
    assert reply == grounding.HONEST_UNCERTAIN


def test_a_good_answer_is_left_alone():
    reply, calls = _guard("قولي نكتة", "واحد صاحي دخل مطعم...", "غير مستخدم")
    assert calls == []
    assert reply.startswith("واحد")


def test_a_second_refusal_does_not_replace_the_first():
    reply, calls = _guard("قولي نكتة", grounding.HONEST_UNCERTAIN, grounding.HONEST_UNCERTAIN)
    assert len(calls) == 1
    assert reply == grounding.HONEST_UNCERTAIN


def test_a_failed_retry_keeps_the_first_reply():
    reply, calls = _guard("قولي نكتة", grounding.HONEST_UNCERTAIN, RuntimeError("boom"))
    assert len(calls) == 1
    assert reply == grounding.HONEST_UNCERTAIN

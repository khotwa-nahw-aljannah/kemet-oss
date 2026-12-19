"""A reply may only claim what a tool actually did."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import agent_loop  # noqa: E402


def test_a_completion_claim_is_recognised():
    assert agent_loop.claims_action("حجزتلك التذكرة")
    assert agent_loop.claims_action("بعتت الرسالة لأصحابك")
    assert agent_loop.claims_action("جهزتلك المراجعة على الفقه")


def test_an_offer_is_not_a_claim():
    assert not agent_loop.claims_action("أقدر أجهزلك مراجعة على الفقه، تحب؟")
    assert not agent_loop.claims_action("إيه حد السرقة؟")


def test_the_search_words_are_not_claims():
    """KEMET's own honest line and its search answers use these."""
    assert not agent_loop.claims_action("دورت وملقيتش مصدر موثوق")
    assert not agent_loop.claims_action("لقيت الإجابة في الكتاب")


def test_a_claim_with_no_tool_is_replaced_by_the_honest_line():
    reply, ok = agent_loop.verify("حجزتلك التذكرة", [])
    assert ok is False
    assert reply == agent_loop.HONEST_NOT_DONE


def test_a_claim_with_a_failed_tool_is_also_replaced():
    turn = agent_loop.Turn()
    turn.add("banks", ok=False, detail="no hit")
    reply, ok = agent_loop.verify("بعتتلك الملف", turn)
    assert ok is False
    assert reply == agent_loop.HONEST_NOT_DONE


def test_a_claim_backed_by_a_tool_is_left_alone():
    turn = agent_loop.Turn()
    turn.add("banks", ok=True, detail="leaf=fiqh_ruling")
    reply, ok = agent_loop.verify("بعتتلك الملف", turn)
    assert ok is True
    assert reply == "بعتتلك الملف"


def test_an_ordinary_answer_is_never_rewritten():
    turn = agent_loop.Turn()
    text = "حد السرقة ربع دينار، والدليل حديث مسلم."
    reply, ok = agent_loop.verify(text, turn)
    assert ok is True
    assert reply == text

"""تنظيف الرد — خلاصة · تكرار · طول."""
from __future__ import annotations

from app.brain import answer_polish


def test_a_long_reply_without_a_closing_is_flagged():
    reply = " ".join(["شرح"] * 60)
    assert answer_polish.needs_closing(reply) is True
    assert any(note["kind"] == "closing" for note in answer_polish.notes("س", reply))


def test_a_short_reply_needs_no_closing():
    assert answer_polish.needs_closing("الوصال مكروه") is False


def test_repeating_the_question_is_flagged():
    question = "ما حكم الوصال في الصوم عند الشافعية"
    reply = "ما حكم الوصال في الصوم عند الشافعية؟ الوصال مكروه."
    assert answer_polish.repeated_question(question, reply) is True


def test_answering_directly_is_not_a_repeat():
    question = "ما حكم الوصال في الصوم عند الشافعية"
    assert answer_polish.repeated_question(question, "الوصال مكروه عند الشافعية.") is False


def test_a_very_long_reply_is_flagged_by_ratio():
    reply = " ".join(["كلمة"] * 80)
    assert answer_polish.length_ratio("سؤال قصير", reply) > answer_polish.MAX_RATIO
    assert any(note["kind"] == "length" for note in answer_polish.notes("سؤال قصير", reply))


def test_a_clean_reply_has_no_notes():
    assert answer_polish.notes("حكم الوصال؟", "الوصال مكروه عند الشافعية.") == []

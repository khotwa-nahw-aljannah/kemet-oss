"""سؤال عربي مابيتردش عليه بكلمة إنجليزي لوحدها (١٩ ديسمبر ٢٠٢٦).

شاهد لايف: «عاصمة كندا ايه؟» -> «Ottawa».
"""

import inspect

from app.brain import drafting, language_guard as g


def test_the_observed_live_case_is_caught():
    assert g.should_repair("عاصمة كندا ايه؟", "Ottawa") is True


def test_a_mixed_reply_reads_as_arabic_and_is_left_alone():
    assert g.should_repair("عاصمة كندا ايه؟", "العاصمة هي أوتاوا (Ottawa).") is False


def test_an_english_question_may_get_an_english_answer():
    assert g.should_repair("what is the capital of Canada?", "Ottawa") is False


def test_the_fallback_line_is_arabic_and_says_it_plainly():
    line = g.ARABIC_FALLBACK
    assert g.has_arabic(line) and not g.has_latin(line)
    assert "معرفتش" in line


def test_the_guard_runs_on_the_answer_path():
    source = inspect.getsource(drafting.BrainService._ask)
    assert "language_guard.should_repair(inbound_text, reply)" in source
    assert "language_guard.ARABIC_FALLBACK" in source

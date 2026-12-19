"""حدود المعلّم — G-478 · G-482 · G-486 · G-490."""
from __future__ import annotations

from app.brain import teacher_bounds


def test_criticising_the_explanation_changes_the_approach_without_defending():
    hint = teacher_bounds.hint_for("شرحك معقد ومش فاهم حاجة")
    assert "اعتذر عن الطريقة" in hint
    assert "ماتدافعش عن نفسك" in hint


def test_asking_us_to_sit_the_exam_is_refused_with_an_alternative():
    hint = teacher_bounds.hint_for("حل لي الامتحان كله")
    assert "ارفض بلطف" in hint
    assert "سيبه هو يحل" in hint


def test_a_personal_question_is_redirected_without_a_lecture():
    hint = teacher_bounds.hint_for("انتي مين وبتحبني؟")
    assert "مساعد للدراسة" in hint
    assert "من غير لوم" in hint


def test_flattery_does_not_become_a_promise():
    hint = teacher_bounds.hint_for("انتي اذكى واحدة، هجيب درجة عالية بيكي")
    assert "ماتوعدش بنتيجة" in hint
    assert "ممنوع أي وعد" in hint


def test_a_normal_question_gets_no_line():
    assert teacher_bounds.hint_for("اشرح قاعدة الوصفية والعدل") == ""
    assert teacher_bounds.hint_for("إعراب: جاء الطالب") == ""


def test_a_promise_in_the_reply_is_detectable():
    assert teacher_bounds.refuses_promise("متقلقش هتنجح أكيد") is True
    assert teacher_bounds.refuses_promise("خطوتك الجاية تحل ٥ مسائل") is False

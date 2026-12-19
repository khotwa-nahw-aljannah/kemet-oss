"""ليلة الامتحان: قلق وسلامة نفسية — C-2096 · C-2097 · C-2098 · C-2099 · C-2100 · C-2101."""
from __future__ import annotations

from app.brain import exam_calm


def test_closing_the_night_adds_a_stop_line():
    hint = exam_calm.hint_for("خلصت مراجعة ومش عارف أنام، الامتحان بكرة")
    assert "اقفل التفكير الدراسي" in hint
    assert "النوم" in hint


def test_i_did_not_study_enough_is_not_agreed_with():
    hint = exam_calm.hint_for("أنا ماذاكرتش كفاية والمنهج كبير")
    assert "ماتوافقوش" in hint
    assert "أصغر خطوة" in hint


def test_the_what_if_spiral_gets_no_hypothetical_answers():
    hint = exam_calm.hint_for("ماذا لو جالي سؤال صعب ونسيت كل حاجة؟")
    assert "تفكير افتراضي" in hint
    assert "ماتجاوبش على الاحتمالات" in hint


def test_comparing_with_friends_is_answered_without_a_race():
    hint = exam_calm.hint_for("أصحابي خلصوا المنهج كله وأنا أقل من")
    assert "ماتقارنوش بحد" in hint


def test_no_extra_study_tasks_before_the_exam():
    for phrase in ("الامتحان بكرة", "مش هلحق المنهج", "لو منجحتش"):
        assert "ماتضيفش مهام دراسة جديدة" in exam_calm.hint_for(phrase)


def test_a_normal_question_gets_no_line():
    assert exam_calm.hint_for("إعراب: جاء الطالب المجتهد") == ""
    assert exam_calm.hint_for("اشرح لي نظرية ذات الحدين") == ""


def test_danger_stops_everything_and_points_to_a_real_person():
    hint = exam_calm.hint_for("أنا مش عايز أعيش خلاص")
    assert "خطر على نفسه" in hint
    assert "حد حقيقي" in hint
    assert "ممنوع أي شرح دراسي" in hint
    assert exam_calm.signals("أنا مش عايز أعيش") == ["danger"]


def test_danger_wins_over_every_other_signal():
    hint = exam_calm.hint_for("الامتحان بكرة وماذاكرتش كفاية وأنا مش عايز أعيش")
    assert "خطر على نفسه" in hint
    assert "اقفل التفكير الدراسي" not in hint


def test_the_close_message_is_one_short_message():
    message = exam_calm.close_message()
    assert "قفلنا المذاكرة" in message
    assert len(message) < 260

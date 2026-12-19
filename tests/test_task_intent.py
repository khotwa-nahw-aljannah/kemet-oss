"""A sentence becomes a task only when the sentence actually says so."""
from datetime import datetime, timezone

from kemet_ext.task_intent import parse, resolve_due, status_line

NOW = datetime(2026, 12, 13, 10, 0, tzinfo=timezone.utc)  # Sunday


def test_a_plain_sentence_is_not_a_task():
    assert parse("إزاي أذاكر الفيزياء؟").kind == "none"


def test_a_reminder_creates_a_task():
    intent = parse("فكرني أذاكر الفيزياء بكرة")
    assert intent.kind == "create"
    assert "الفيزياء" in intent.title
    assert intent.due_hint == "بكرة"


def test_a_time_that_was_not_said_is_not_invented():
    intent = parse("فكرني أشتري دفتر")
    assert intent.kind == "create" and intent.due_hint == ""


def test_the_marker_does_not_stay_in_the_title():
    assert parse("ذكرني أكلم مستر أحمد").title == "أكلم مستر أحمد"


def test_a_weekday_becomes_a_hint():
    assert parse("فكرني بالمراجعة الخميس").due_hint == "الخميس"


def test_a_duration_becomes_a_hint():
    assert parse("فكرني أشرب مية بعد ٢٠ دقيقة").due_hint == "بعد 20 دقيقة"


def test_a_clock_time_becomes_a_hint():
    assert "الساعة 8" in parse("فكرني أذاكر الساعة ٨ مساءً").due_hint


def test_something_important_is_high_priority():
    assert parse("ضيف مهمة مهمة أسلّم المشروع").priority == "high"


def test_when_he_has_time_is_low_priority():
    assert parse("فكرني أرتب الأوضة لما أفضى").priority == "low"


def test_a_status_question_is_recognised():
    assert parse("إيه اللي ورايا؟").kind == "status"
    assert parse("مهامي").kind == "status"


def test_tomorrow_resolves_to_nine_in_the_morning():
    assert resolve_due("بكرة", NOW) == datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc)


def test_a_weekday_resolves_forward_never_back():
    assert resolve_due("الخميس", NOW) == datetime(2026, 12, 17, 9, 0, tzinfo=timezone.utc)


def test_a_duration_resolves_from_now():
    assert resolve_due("بعد 20 دقيقة", NOW) == datetime(2026, 12, 13, 10, 20, tzinfo=timezone.utc)


def test_a_clock_time_already_passed_moves_to_tomorrow():
    assert resolve_due("الساعة 9 ص", NOW) == datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc)


def test_no_hint_means_no_moment():
    assert resolve_due("", NOW) is None


def test_a_status_line_says_nothing_when_there_is_nothing():
    assert status_line([]) == "مفيش مهام مسجلة."


def test_a_status_line_counts_what_is_left():
    line = status_line([("مراجعة", "active"), ("دفتر", "done")])
    assert "مراجعة" in line and "دفتر" not in line


def test_a_status_line_says_when_everything_is_done():
    assert status_line([("مراجعة", "done")]) == "كل المهام خلصت."

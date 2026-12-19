"""The plan covers the topics, fits the minutes, and brings things back."""
from datetime import date, timedelta

from kemet_ext.study_plan import build, summary

START = date(2026, 12, 13)
EXAM = date(2026, 12, 20)


def test_every_topic_appears_at_least_once():
    topics = ["كيميا ١", "كيميا ٢", "فيزيا ١", "فيزيا ٢"]
    sessions = build(topics, start=START, exam=EXAM)
    covered = {t for s in sessions for t in s.items}
    assert covered == set(topics)


def test_the_daily_cap_is_respected():
    sessions = build([f"درس {i}" for i in range(10)], start=START, exam=EXAM,
                     daily_minutes=40, per_topic_minutes=20)
    for s in sessions:
        if s.kind == "new":
            assert len(s.items) <= 2


def test_a_topic_comes_back_a_day_later():
    sessions = build(["نحو"], start=START, exam=EXAM)
    days = [s.day for s in sessions if "نحو" in s.items]
    assert START + timedelta(days=1) in days


def test_reviews_never_land_on_or_after_the_exam():
    sessions = build(["بلاغة"], start=START, exam=date(2026, 12, 15))
    assert all(s.day < date(2026, 12, 15) for s in sessions)


def test_nothing_is_scheduled_after_the_exam():
    sessions = build([f"موضوع {i}" for i in range(20)], start=START, exam=EXAM)
    assert all(s.day < EXAM for s in sessions)


def test_an_exam_in_the_past_gives_no_plan():
    assert build(["كيميا"], start=START, exam=START) == []


def test_no_topics_gives_no_plan():
    assert build([], start=START, exam=EXAM) == []


def test_the_same_input_gives_the_same_plan():
    topics = ["أ", "ب", "ج"]
    assert build(topics, start=START, exam=EXAM) == build(topics, start=START, exam=EXAM)


def test_the_summary_says_the_first_day():
    line = summary(build(["كيميا"], start=START, exam=EXAM))
    assert "2026-12-13" in line and "كيميا" in line


def test_an_empty_plan_says_what_is_missing():
    assert "محتاج مواضيع" in summary([])

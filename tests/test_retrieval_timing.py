from kemet_ext import review_planner as r


def test_a_faster_second_attempt_is_reported():
    out = r.retrieval_speed(120, 90)
    assert out["delta"] == -30.0 and "أسرع" in out["verdict"]


def test_a_slower_second_attempt_says_the_repetition_is_not_working_yet():
    out = r.retrieval_speed(90, 120)
    assert out["delta"] == 30.0 and "مش بينفع لسه" in out["verdict"]


def test_equal_times_report_no_change():
    assert "نفس الزمن" in r.retrieval_speed(100, 100)["verdict"]


def test_invalid_times_are_declared():
    assert r.retrieval_speed(0, 90)["known"] is False


def test_a_mastered_lesson_gets_short_reviews_before_a_distant_exam():
    out = r.long_term_plan({"title": "الباب الأول"}, exam_date="2027-01-12", today="2026-12-13")
    assert out["gap_days"] == 30 and len(out["plan"]) >= 3
    assert out["plan"][-1]["date"] == "2027-01-12"


def test_an_exam_today_means_an_immediate_review():
    out = r.long_term_plan({"title": "أ"}, exam_date="2026-12-13", today="2026-12-13")
    assert out["plan"] == [] and "فورية" in out["verdict"]


def test_the_evening_review_picks_the_most_repeated_errors():
    out = r.pre_sleep_review([{"lesson": "أ"}, {"lesson": "أ"}, {"lesson": "ب"}], now_hour=21)
    assert out["due"] is True and out["items"][0] == {"lesson": "أ", "times": 2}


def test_morning_is_not_the_time_for_the_bedtime_review():
    assert r.pre_sleep_review([{"lesson": "أ"}], now_hour=9)["due"] is False


def test_no_errors_means_no_bedtime_review():
    assert r.pre_sleep_review([], now_hour=21)["due"] is False

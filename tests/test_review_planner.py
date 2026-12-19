from kemet_ext import review_planner as R


def test_ten_minutes_filters_the_lessons_that_fit():
    out = R.filter_by_time(10, [{"lesson": "نحو", "minutes": 8}, {"lesson": "فقه", "minutes": 25}])
    assert out["fits"] == ["نحو"] and out["uses_preset"] is True


def test_a_non_preset_duration_still_filters():
    out = R.filter_by_time(20, [{"lesson": "نحو", "minutes": 8}])
    assert out["uses_preset"] is False and out["fits"] == ["نحو"]


def test_filtering_needs_lessons():
    assert R.filter_by_time(10, [])["ok"] is False


def test_lessons_neglected_longer_than_the_safe_gap_are_flagged():
    out = R.neglected_lessons([{"lesson": "نحو", "days_since": 20}])
    assert out["neglected"] == ["نحو"] and out["alert"] is True


def test_a_recently_reviewed_lesson_is_not_flagged():
    out = R.neglected_lessons([{"lesson": "نحو", "days_since": 3}])
    assert out["alert"] is False


def test_neglect_calculation_needs_lessons():
    assert R.neglected_lessons([])["ok"] is False


def test_a_long_lesson_splits_into_independent_stations():
    out = R.lesson_stations("الفقه", ["الطهارة", "الصلاة"])
    assert len(out["stations"]) == 2 and out["mastery_map_per_station"] is True


def test_stations_need_two_headings():
    assert R.lesson_stations("الفقه", ["الطهارة"])["ok"] is False


def test_the_schedule_is_ordered_by_the_nearest_date():
    out = R.sync_schedule([{"lesson": "نحو", "days_ahead": 10},
                           {"lesson": "فقه", "days_ahead": 2}], ["امتحان الفقه"])
    assert out["order"] == ["فقه", "نحو"] and out["raise_priority"] is True


def test_syncing_needs_lessons():
    assert R.sync_schedule([], [])["ok"] is False


def test_a_mixed_session_needs_exactly_three_points():
    out = R.mixed_session([{"lesson": "نحو", "point": "الفاعل"},
                           {"lesson": "فقه", "point": "الوضوء"},
                           {"lesson": "بلاغة", "point": "التشبيه"}])
    assert out["varied"] is True and out["clear_transition"] is True


def test_two_points_are_not_a_mixed_session():
    out = R.mixed_session([{"lesson": "نحو", "point": "أ"}, {"lesson": "فقه", "point": "ب"}])
    assert out["ok"] is False and out["count"] == 2


def test_three_stable_rounds_make_a_lesson_advanced_ready():
    out = R.advanced_ready("نحو", 3)
    assert out["ready"] is True and out["long_spaced_review"] is True


def test_two_rounds_are_not_enough():
    out = R.advanced_ready("نحو", 2)
    assert out["ready"] is False


def test_an_instant_review_is_scheduled_the_same_day():
    out = R.instant_review("درس صعب", True)
    assert out["first_review"] == "نفس اليوم" and out["added_to_cycle"] is True


def test_an_instant_review_can_be_deferred_to_tomorrow():
    out = R.instant_review("درس", False)
    assert out["first_review"] == "غدًا"


def test_the_weekend_list_is_ordered_by_frequency():
    out = R.weekend_list(["النحو", "الفقه", "النحو"])
    assert out["list"] == ["النحو", "الفقه"] and out["by_frequency"] is True


def test_the_weekend_list_needs_errors():
    assert R.weekend_list([])["ok"] is False


def test_resilience_days_estimate_the_next_review():
    out = R.resilience_days("نحو", [1, 5, 9])
    assert out["next_due_after_days"] == 17 and out["estimated"] is True


def test_resilience_needs_a_recall_history():
    assert R.resilience_days("نحو", [])["ok"] is False


def test_lessons_sharing_a_rule_are_grouped():
    out = R.shared_rule_group("الضرورة تبيح المحظور", ["الصلاة", "الصيام"])
    assert out["grouped_review"] is True


def test_grouping_needs_two_lessons():
    assert R.shared_rule_group("قاعدة", ["درس"])["ok"] is False


def test_the_daily_summary_names_lessons_without_a_next_date():
    out = R.daily_summary([{"lesson": "نحو", "state": "متقن"}])
    assert out["missing_next"] == ["نحو"]


def test_the_daily_summary_counts_reviewed_lessons():
    out = R.daily_summary([{"lesson": "نحو", "next": "غدًا"}])
    assert out["count"] == 1 and out["missing_next"] == []


def test_the_fastest_forgotten_lessons_get_shorter_gaps():
    out = R.gap_affected([{"lesson": "نحو", "drop": 10}, {"lesson": "فقه", "drop": 40}])
    assert out["shorten_gap"] == ["فقه", "نحو"]


def test_the_interval_cap_flags_a_due_lesson():
    out = R.max_interval_cap(25, 21)
    assert out["due"] is True and out["remind_before"] is True


def test_a_recent_lesson_is_not_due():
    out = R.max_interval_cap(5, 21)
    assert out["due"] is False


def test_similar_verses_need_their_contexts():
    out = R.similar_verses([{"text": "آية ١", "context": "سياق ١"}, {"text": "آية ٢"}])
    assert out["missing_context"] == ["آية ٢"] and out["test_linking"] is True


def test_one_verse_is_not_a_similarity_pair():
    assert R.similar_verses([{"text": "آية"}])["ok"] is False

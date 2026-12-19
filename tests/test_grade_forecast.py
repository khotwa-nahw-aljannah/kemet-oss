from kemet_ext import grade_forecast as G


def test_a_weakness_report_lists_points_with_examples():
    out = G.weekly_weakness_report([{"title": "الاستثناءات", "example": "أخطأت في مسألة التيمم"}],
                                   "الأسبوع ٣")
    assert out["week"] == "الأسبوع ٣" and out["points"][0]["title"] == "الاستثناءات"


def test_the_report_focuses_on_two_points_only():
    out = G.weekly_weakness_report([{"title": "أ", "example": "١"},
                                    {"title": "ب", "example": "٢"},
                                    {"title": "ج", "example": "٣"}])
    assert len(out["focus"]) == 2


def test_a_weakness_point_needs_an_example():
    assert G.weekly_weakness_report([{"title": "أ"}])["ok"] is False


def test_the_forecast_is_a_range_not_a_single_number():
    out = G.grade_range({"الطهارة": 80, "الصلاة": 60}, 20)
    assert out["low"] < out["high"] and out["single_number"] is False


def test_an_invalid_error_rate_is_refused():
    assert G.grade_range({"الطهارة": 80}, 140)["ok"] is False


def test_mastery_rates_are_needed():
    assert G.grade_range({}, 10)["ok"] is False


def test_low_coverage_makes_the_forecast_provisional():
    out = G.forecast_confidence(30)
    assert out["provisional"] is True and out["level"] == "منخفضة"


def test_full_coverage_gives_high_confidence():
    assert G.forecast_confidence(85)["level"] == "عالية"


def test_an_invalid_coverage_is_refused():
    assert G.forecast_confidence(-5)["ok"] is False


def test_the_wording_is_calm_and_gives_a_next_step():
    out = G.balanced_wording({"low": 60, "high": 75})
    assert "الخطوة العملية" in out["text"] and out["harsh"] is False


def test_the_wording_needs_a_range():
    assert G.balanced_wording({"low": 60})["ok"] is False


def test_the_limits_are_stated_and_it_is_no_guarantee():
    out = G.forecast_limits()
    assert out["is_guarantee"] is False and len(out["limits"]) == 4


def test_the_biggest_blockers_come_first():
    out = G.forecast_blockers([{"lesson": "أ", "impact": 5}, {"lesson": "ب", "impact": 12}])
    assert out["blockers"][0]["lesson"] == "ب"


def test_a_blocker_needs_a_valid_impact():
    assert G.forecast_blockers([{"lesson": "أ", "impact": "كبير"}])["ok"] is False


def test_updating_the_forecast_shows_the_change():
    out = G.update_forecast({"score": 60}, {"score": 72, "topic": "الطهارة"})
    assert out["change"] == 12 and out["reason"] == "الطهارة"


def test_an_update_needs_both_scores():
    assert G.update_forecast({"score": 60}, {})["ok"] is False


def test_training_score_is_not_the_exam_score():
    out = G.training_vs_exam(80)
    assert out["expected_exam"] < 80 and out["training_is_guarantee"] is False


def test_an_invalid_training_score_is_refused():
    assert G.training_vs_exam(150)["ok"] is False


def test_encouragement_picks_one_step_for_today():
    out = G.encouragement(["مراجعة الاستثناءات", "حل ٥ أسئلة"])
    assert out["today_step"] == "مراجعة الاستثناءات"
    assert out["whole_curriculum_pressure"] is False


def test_encouragement_needs_improvable_points():
    assert G.encouragement([])["ok"] is False


def test_the_gap_between_self_estimate_and_data_is_shown():
    out = G.self_estimate_gap(90, 70)
    assert out["gap"] == 20 and out["direction"] == "أعلى"


def test_an_invalid_estimate_is_refused():
    assert G.self_estimate_gap(90, 130)["ok"] is False


def test_small_samples_say_it_is_not_enough_to_judge():
    out = G.data_sufficiency(5)
    assert out["enough"] is False and out["statement"] == "مش كفاية أحكم"


def test_enough_attempts_need_no_such_statement():
    out = G.data_sufficiency(30)
    assert out["enough"] is True and out["statement"] is None


def test_an_invalid_attempt_count_is_refused():
    assert G.data_sufficiency("كتير")["ok"] is False


def test_a_wide_spread_makes_the_average_misleading():
    out = G.score_variance([90, 40, 85, 45])
    assert out["unstable"] is True and out["average_misleading"] is True


def test_stable_scores_are_not_flagged():
    out = G.score_variance([80, 82, 79])
    assert out["unstable"] is False


def test_variance_needs_three_results():
    assert G.score_variance([80, 82])["ok"] is False


def test_the_weekly_comparison_shows_the_change():
    out = G.weekly_compare({"subject": "فقه", "accuracy": 70, "count": 20},
                           {"subject": "فقه", "accuracy": 60, "count": 10})
    assert out["change"] == 10 and out["more_questions"] is True


def test_comparing_different_subjects_is_refused():
    out = G.weekly_compare({"subject": "فقه", "accuracy": 70},
                           {"subject": "نحو", "accuracy": 60})
    assert out["ok"] is False


def test_vanished_errors_are_a_progress_signal():
    out = G.vanished_errors(["استثناء", "مصطلح"], ["مصطلح"])
    assert out["vanished"] == ["استثناء"] and out["progress_signal"] is True


def test_vanished_errors_need_a_previous_pattern():
    assert G.vanished_errors([], ["أ"])["ok"] is False


def test_the_review_effect_is_measured_on_the_same_topic():
    out = G.before_after_review("الطهارة", 50, 70)
    assert out["change"] == 20 and out["no_effect"] is False


def test_a_review_without_effect_is_flagged():
    assert G.before_after_review("الطهارة", 60, 61)["no_effect"] is True


def test_a_review_comparison_needs_the_topic():
    assert G.before_after_review("", 50, 70)["ok"] is False


def test_retention_is_measured_after_a_gap():
    out = G.retention([{"lesson": "الطهارة", "gap_days": 14, "score": 80},
                       {"lesson": "الصلاة", "gap_days": 2, "score": 90}])
    assert out["stable"] == ["الطهارة"] and out["is_long_term"] is True


def test_retention_needs_a_history():
    assert G.retention([])["ok"] is False


def test_more_questions_without_better_accuracy_means_change_the_method():
    out = G.quantity_vs_quality([{"count": 20, "accuracy": 60}, {"count": 60, "accuracy": 62}])
    assert out["more_questions"] is True and out["change_method"] is True


def test_quantity_and_quality_together_need_no_change():
    out = G.quantity_vs_quality([{"count": 20, "accuracy": 60}, {"count": 60, "accuracy": 75}])
    assert out["accuracy_improved"] is True and out["change_method"] is False


def test_the_monthly_summary_names_what_improved():
    out = G.monthly_summary({"الدقة": [60, 75]}, {"السرعة": [50, 52]}, 80)
    assert "الدقة" in out["improved"] and "الثبات" in out["improved"]
    assert out["next_month_priority"] == "الدقة"


def test_an_invalid_retention_rate_is_refused():
    assert G.monthly_summary({"الدقة": [60, 75]}, {}, 120)["ok"] is False


# --- السلوك المدمج من readiness_forecast.enough_data (قرار المالك ٢:٠٩) ---
def test_merged_spread_wide_blocks_verdict():
    r = G.data_sufficiency(40, spread=31)
    assert r["enough"] is False
    assert r["statement"] == "مش كفاية أحكم"
    assert r["reason"] == "تشتت واسع"

def test_merged_spread_ok_allows_verdict():
    r = G.data_sufficiency(40, spread=12)
    assert r["enough"] is True and r["statement"] is None

def test_merged_spread_boundary_20():
    assert G.data_sufficiency(40, spread=20)["enough"] is True
    assert G.data_sufficiency(40, spread=20.5)["enough"] is False

def test_merged_bad_spread_rejected():
    assert G.data_sufficiency(40, spread="كبير")["ok"] is False
    assert G.data_sufficiency(40, spread=-3)["ok"] is False

def test_merged_few_attempts_phrase():
    r = G.data_sufficiency(3)
    assert r["enough"] is False and r["statement"] == "مش كفاية أحكم"

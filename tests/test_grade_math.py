from kemet_ext import grade_math as G

MARKS = [{"subject": "فقه", "mark": 40, "out_of": 50},
         {"subject": "نحو", "mark": 30, "out_of": 50},
         {"subject": "توحيد", "mark": 45, "out_of": 50}]


def test_the_total_and_percent_are_exact():
    out = G.total_and_percent(MARKS)
    assert out["total"] == 115 and out["out_of"] == 150 and out["percent"] == 76.67


def test_each_subject_gets_its_own_percent():
    rows = G.total_and_percent(MARKS)["rows"]
    assert rows[1] == {"subject": "نحو", "mark": 30.0, "out_of": 50.0, "percent": 60.0}


def test_a_mark_above_the_maximum_is_refused():
    out = G.total_and_percent([{"subject": "فقه", "mark": 60, "out_of": 50}])
    assert out["ok"] is False and "خارج المدى" in out["verdict"]


def test_a_missing_out_of_is_refused():
    assert G.total_and_percent([{"subject": "فقه", "mark": 40}])["ok"] is False


def test_no_marks_is_a_clear_failure():
    assert G.total_and_percent([])["ok"] is False


def test_the_heaviest_subject_is_named():
    out = G.subject_weights(MARKS)
    assert out["rows"][0]["weight"] == 33.3 and "أثقل مادة" in out["verdict"]


def test_weights_add_up_to_a_hundred():
    total = sum(r["weight"] for r in G.subject_weights(MARKS)["rows"])
    assert abs(total - 100.0) < 0.5


def test_weights_need_valid_marks():
    assert G.subject_weights([])["ok"] is False


def test_the_gap_to_the_target_is_computed():
    out = G.gap_to_target(115, 85, MARKS)
    assert out["ok"] is True and out["needed_marks"] == 127.5 and out["gap"] == 12.5


def test_the_gap_is_spread_over_the_weakest_subjects():
    out = G.gap_to_target(115, 85, MARKS)
    assert out["plan"][0]["subject"] == "نحو"


def test_a_met_target_leaves_no_gap():
    out = G.gap_to_target(140, 80, MARKS)
    assert out["ok"] is True and out["gap"] == 0.0 and "متحقق" in out["verdict"]


def test_an_impossible_target_is_refused():
    assert G.gap_to_target(100, 120, MARKS)["ok"] is False


def test_branch_impact_shows_the_lost_share():
    out = G.branch_impact("فقه", [{"name": "العبادات", "mark": 20, "lost": 6},
                                  {"name": "المعاملات", "mark": 30, "lost": 0}])
    assert out["ok"] is True and out["branches"][0]["of_subject"] == 12.0


def test_the_worst_branch_is_named():
    out = G.branch_impact("فقه", [{"name": "العبادات", "mark": 20, "lost": 6},
                                  {"name": "المعاملات", "mark": 30, "lost": 1}])
    assert "العبادات" in out["verdict"]


def test_branches_without_marks_are_refused():
    assert G.branch_impact("فقه", [{"name": "العبادات", "mark": 0}])["ok"] is False


def test_no_branches_is_a_clear_failure():
    assert G.branch_impact("فقه", [])["ok"] is False


def test_small_losses_add_up():
    out = G.cumulative_loss([{"lost": 0.5, "reason": "سهو"},
                             {"lost": 1, "reason": "سهو"},
                             {"lost": 2, "reason": "نقص تعليل"}])
    assert out["total_lost"] == 3.5 and out["by_reason"]["سهو"] == 1.5


def test_the_biggest_reason_is_named():
    out = G.cumulative_loss([{"lost": 1, "reason": "سهو"}, {"lost": 2, "reason": "نقص تعليل"}])
    assert "نقص تعليل" in out["verdict"]


def test_no_losses_is_a_clear_failure():
    assert G.cumulative_loss([])["ok"] is False


def test_a_real_drop_raises_the_alert():
    out = G.detect_drop([{"percent": 80}, {"percent": 82}, {"percent": 60,
                                                          "lessons": ["الباب الثالث"]}])
    assert out["alert"] is True and out["drop"] == 21.0 and out["lessons"] == ["الباب الثالث"]


def test_a_small_difference_is_not_an_alert():
    out = G.detect_drop([{"percent": 80}, {"percent": 81}, {"percent": 78}])
    assert out["alert"] is False


def test_two_results_are_not_enough_for_a_trend():
    assert G.detect_drop([{"percent": 80}, {"percent": 60}])["ok"] is False


def test_review_order_starts_with_the_weakest():
    out = G.review_order([{"subject": "فقه", "percent": 80}, {"subject": "نحو", "percent": 55}])
    assert out["plan"][0]["subject"] == "نحو" and out["plan"][1]["order"] == 2


def test_review_order_without_subjects_fails():
    assert G.review_order([])["ok"] is False


def test_choice_errors_are_compared_with_essay_errors():
    out = G.choice_vs_essay({"items": 20, "wrong": 6}, {"items": 5, "wrong": 1})
    assert out["choice_rate"] == 30.0 and out["essay_rate"] == 20.0 and out["worse"] == "الاختياري"


def test_the_drill_matches_the_weaker_type():
    out = G.choice_vs_essay({"items": 20, "wrong": 1}, {"items": 4, "wrong": 3})
    assert out["worse"] == "المقالي" and "مقالي" in out["drill"]


def test_missing_counts_are_refused():
    assert G.choice_vs_essay({"items": 0}, {"items": 5, "wrong": 1})["ok"] is False


def test_subjects_are_split_between_fixing_and_building():
    out = G.fix_vs_build([{"subject": "فقه", "percent": 85}, {"subject": "نحو", "percent": 50}])
    assert out["fix"] == ["فقه"] and out["build"] == ["نحو"]


def test_more_time_goes_to_building():
    out = G.fix_vs_build([{"subject": "فقه", "percent": 85}, {"subject": "نحو", "percent": 50}])
    assert out["time_split"]["بناء"] > out["time_split"]["تثبيت"]


def test_an_empty_subject_list_fails():
    assert G.fix_vs_build([])["ok"] is False


def test_reasoning_losses_are_summed():
    out = G.reasoning_losses([{"reason": "نقص التعليل", "lost": 2, "full_mark": 5},
                              {"reason": "نقص الدليل", "lost": 1, "full_mark": 4},
                              {"reason": "خطأ", "lost": 3, "full_mark": 3}])
    assert out["lost"] == 3 and out["count"] == 2


def test_reasoning_losses_are_split_by_reason():
    out = G.reasoning_losses([{"reason": "نقص التعليل", "lost": 2},
                              {"reason": "نقص الدليل", "lost": 1}])
    assert out["by_reason"] == {"نقص التعليل": 2.0, "نقص الدليل": 1.0}


def test_no_reasoning_losses_is_a_clear_failure():
    assert G.reasoning_losses([{"reason": "خطأ", "lost": 2}])["ok"] is False


def test_a_volatile_subject_is_flagged():
    out = G.volatility([{"subject": "نحو", "percent": 90}, {"subject": "نحو", "percent": 55},
                        {"subject": "فقه", "percent": 80}, {"subject": "فقه", "percent": 81}])
    assert out["high"] and out["high"][0]["subject"] == "نحو"


def test_a_stable_subject_is_not_flagged():
    out = G.volatility([{"subject": "فقه", "percent": 80}, {"subject": "فقه", "percent": 81}])
    assert out["high"] == [] and "ثابت" in out["verdict"]


def test_one_result_per_subject_is_not_enough():
    assert G.volatility([{"subject": "فقه", "percent": 80}])["ok"] is False


def test_no_history_is_a_clear_failure():
    assert G.volatility([])["ok"] is False


def test_a_skipped_question_share_is_computed():
    out = G.skipped_impact(10, 40)
    assert out["share"] == 25.0


def test_partial_writing_recovers_marks():
    out = G.skipped_impact(10, 40, written_mark=4)
    assert out["written_back"] == 4 and out["max_recoverable"] == 10 and "هترجع" in out["verdict"]


def test_a_zero_subject_total_is_refused():
    assert G.skipped_impact(10, 0)["ok"] is False


def test_a_question_bigger_than_the_subject_is_refused():
    assert G.skipped_impact(50, 40)["ok"] is False


def test_a_zero_skipped_mark_is_refused():
    assert G.skipped_impact(0, 40)["ok"] is False

from kemet_ext import forgetting_curve as F


def test_each_scope_has_its_own_curve():
    out = F.decay_curve("الطهارة", "درس", [{"gap_days": 1, "score": 90},
                                           {"gap_days": 10, "score": 60}])
    assert out["kind"] == "درس" and out["mixed_with_others"] is False


def test_the_loss_per_day_is_computed():
    out = F.decay_curve("فقه", "مادة", [{"gap_days": 2, "score": 90},
                                        {"gap_days": 12, "score": 50}])
    assert out["loss_per_day"] == 4.0


def test_an_unknown_scope_kind_is_refused():
    assert F.decay_curve("فقه", "فصل", [])["ok"] is False


def test_a_negative_gap_is_refused():
    assert F.decay_curve("فقه", "مادة", [{"gap_days": -1, "score": 80}])["ok"] is False


def test_a_curve_needs_attempts():
    assert F.decay_curve("فقه", "مادة", [])["ok"] is False


def test_few_attempts_make_the_estimate_provisional():
    out = F.curve_confidence(2)
    assert out["reliable"] is False and out["strong_customisation"] is False


def test_enough_attempts_make_the_estimate_reliable():
    assert F.curve_confidence(6)["level"] == "موثوق"


def test_an_invalid_attempt_count_is_refused():
    assert F.curve_confidence("كتير")["ok"] is False


def test_the_actual_interval_is_used_not_the_planned_one():
    out = F.actual_interval(3, 6)
    assert out["uses_actual"] is True and out["drift"] == 3.0


def test_a_negative_interval_is_refused():
    assert F.actual_interval(3, -1)["ok"] is False


def test_a_sudden_drop_triggers_a_diagnostic_review():
    out = F.sudden_drop(50, 85)
    assert out["diagnostic_review"] is True and out["change_whole_schedule"] is False


def test_a_small_drop_does_not_trigger():
    assert F.sudden_drop(80, 85)["diagnostic_review"] is False


def test_an_out_of_range_score_is_refused():
    assert F.sudden_drop(120, 85)["ok"] is False


def test_a_single_dip_is_wobble_not_decay():
    out = F.wobble_vs_decay([85, 40, 88])
    assert out["wobble"] is True and out["lower_mastery"] is False


def test_a_consistent_decline_lowers_mastery():
    out = F.wobble_vs_decay([90, 70, 50])
    assert out["lower_mastery"] is True


def test_wobble_detection_needs_three_attempts():
    assert F.wobble_vs_decay([90, 50])["ok"] is False


def test_the_personal_threshold_shows_how_long_the_item_holds():
    out = F.personal_threshold(70, [{"gap_days": 2, "score": 85},
                                    {"gap_days": 9, "score": 60}])
    assert out["longest_above"] == 2 and out["first_below"] == 9


def test_a_personal_threshold_needs_a_level():
    assert F.personal_threshold(120, [])["ok"] is False


def test_the_safe_interval_comes_before_the_first_drop():
    out = F.safe_interval(70, [{"gap_days": 5, "score": 85}, {"gap_days": 10, "score": 60}])
    assert out["safe_days"] == 8.0


def test_no_recorded_drop_means_no_safe_limit_yet():
    out = F.safe_interval(70, [{"gap_days": 5, "score": 85}])
    assert out["safe_days"] is None and out["no_drop_recorded"] is True


def test_two_successes_in_one_session_do_not_give_a_long_interval():
    out = F.stability_interval([{"gap_days": 0}, {"gap_days": 0}])
    assert out["long_interval"] is False


def test_spaced_successes_earn_a_long_interval():
    out = F.stability_interval([{"gap_days": 1}, {"gap_days": 4}, {"gap_days": 9}])
    assert out["long_interval"] is True and out["spaced_successes"] == 3


def test_stability_needs_two_successes():
    assert F.stability_interval([{"gap_days": 3}])["ok"] is False


def test_an_update_records_the_result_and_extends_the_gap():
    out = F.update_after_retrieval({"history": []}, 90, 4, "السبت")
    assert out["next_gap_days"] == 6.4 and out["keeps_history"] is True
    assert out["history"][0]["date"] == "السبت"


def test_a_weak_result_shortens_the_gap():
    out = F.update_after_retrieval({"history": []}, 40, 4)
    assert out["next_gap_days"] < 4


def test_an_update_needs_a_valid_score():
    assert F.update_after_retrieval({}, 140, 4)["ok"] is False

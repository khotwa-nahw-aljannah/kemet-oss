from kemet_ext import study_extras as s


def test_the_warning_beep_can_be_muted():
    out = s.warning_sound(True, muted=True)
    assert out["play"] is False and out["vibrate"] is True


def test_a_quiet_room_turns_the_beep_off():
    assert s.warning_sound(True, silent_room=True)["play"] is False


def test_a_normal_warning_plays_the_beep():
    assert s.warning_sound(True)["play"] is True


def test_before_the_threshold_there_is_no_warning():
    assert s.warning_sound(False)["play"] is False


def test_a_composite_question_gets_more_time():
    out = s.composite_time(4, base_minutes=4)
    assert out["minutes"] > 4 and "4 فروع" in out["verdict"]


def test_a_single_branch_keeps_the_base_time():
    assert s.composite_time(1, 4)["minutes"] == 4.0


def test_the_last_mastery_change_is_named_with_its_cause():
    out = s.mastery_change_log([{"at": "2026-12-01", "delta": -0.2, "reason": "امتحان"},
                                {"at": "2026-12-10", "delta": 0.3, "reason": "مراجعة"}])
    assert out["last"]["delta"] == 0.3 and "رفع" in out["verdict"]


def test_no_mastery_history_is_reported():
    assert s.mastery_change_log([])["last"] is None


def test_the_daily_goal_and_its_progress():
    assert s.daily_goal(4)["target"] == 4
    out = s.goal_progress(2, 4)
    assert out["left"] == 2 and out["percent"] == 50


def test_a_finished_goal_says_so():
    assert "خلصت" in s.goal_progress(4, 4)["verdict"]


def test_resetting_the_cycle_starts_from_today():
    out = s.reset_cycle({"title": "درس"}, "2026-12-13")
    assert out["reset"] is True and out["schedule"][0] == "2026-12-13"


def test_closed_errors_move_to_the_archive_and_stay_restorable():
    out = s.archive_closed([{"id": "e1", "successes": 2}, {"id": "e2", "successes": 0}])
    assert [e["id"] for e in out["closed"]] == ["e1"] and out["closed"][0]["restorable"]


def test_a_closed_error_can_be_reopened():
    out = s.reopen_error([{"id": "e1"}], "e1")
    assert out["ok"] is True and "رجع" in out["verdict"]


def test_reopening_an_unknown_error_is_refused():
    assert s.reopen_error([], "e9")["ok"] is False


def test_the_share_card_hides_the_answer_by_default():
    out = s.share_card("نص طويل للمقطع عشان نتأكد إنه بيتقصّر في البطاقة", "بداية المقطع")
    assert out["answer"] is None and out["prompt"] == "بداية المقطع"


def test_a_card_with_the_answer_is_marked_for_correction_only():
    out = s.share_card("نص", hide_answer=False)
    assert out["answer"] == "نص" and "للتصحيح بس" in out["verdict"]


def test_the_best_study_period_is_the_one_with_the_highest_retention():
    out = s.best_time_of_day([{"period": "صباح", "retention": 0.6},
                              {"period": "مساء", "retention": 0.9}])
    assert out["best"] == "مساء" and out["table"]["مساء"] == 0.9


def test_no_sessions_means_no_best_period():
    assert s.best_time_of_day([])["best"] is None


def test_nearly_full_storage_warns_before_downloading():
    out = s.storage_warning(used_mb=900, total_mb=1000, next_pack_mb=200)
    assert out["warn"] is True and "احذف حزم قديمة" in out["verdict"]


def test_plenty_of_space_does_not_warn():
    assert s.storage_warning(100, 1000, 50)["warn"] is False


def test_the_report_is_saved_locally_and_opens_offline():
    saved = s.save_report({"score": 10}, online=True)
    assert saved["saved"] is True
    assert s.open_report(saved, online=False)["ok"] is True


def test_opening_a_report_that_was_never_saved_asks_for_a_connection():
    assert s.open_report(None)["ok"] is False


def test_the_error_pattern_names_the_worst_time_and_state():
    out = s.error_context_pattern([{"period": "ليل", "state": "مرهق"},
                                   {"period": "ليل", "state": "مركز"},
                                   {"period": "صباح", "state": "مركز"}])
    assert out["worst_time"] == "ليل" and out["by_time"]["ليل"] == 2


def test_the_appeal_timeline_shows_state_and_last_update():
    out = s.appeal_timeline({"submitted": "2026-12-01", "review_started": "2026-12-02",
                             "review_finished": "2026-12-03"})
    assert out["state"] == "انتهت" and out["last_update"] == "2026-12-03"


def test_an_appeal_without_a_submission_time_is_unknown():
    assert s.appeal_timeline({})["ok"] is False

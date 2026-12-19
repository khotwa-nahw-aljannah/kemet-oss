from kemet_ext import focus_recovery as F


def test_weak_branches():
    out = F.weak_branches_map([{"branch": "أ", "score": 9}, {"branch": "ب", "score": 3}])
    assert out["weakest"][0] == "ب"
    assert F.weak_branches_map([])["ok"] is False


def test_reasoning_trace():
    assert F.reasoning_trace("س", "ج", "لأن", valid=True)["ok"] is True
    assert F.reasoning_trace("س", "ج", "لأن", valid=False)["ok"] is False
    assert F.reasoning_trace("س", "ج")["ok"] is False


def test_comparisons():
    assert F.week_comparison(0.8, 0.5)["trend"] == "تحسن"
    assert F.week_comparison(0.5, 0.8)["trend"] == "تراجع"
    assert F.week_comparison(0.5, 0.51)["trend"] == "ثابت"
    assert F.week_comparison(2, 0.5)["ok"] is False
    assert F.session_drift(0.9, 0.5)["fatigue"] is True
    assert F.session_drift(0.9, 0.85)["fatigue"] is False


def test_interruption_and_outside():
    out = F.interruption_effect(["أ", "ب", "ج", "د"], 10)
    assert out["affected"] == ["ب", "ج", "د"]
    assert F.interruption_effect(["أ"], 2)["affected"] == ["أ"]
    assert F.interruption_effect([], 2)["ok"] is False
    assert F.outside_data_cause(0.3, ["نوم قليل"])["outside"] is True
    assert F.outside_data_cause(0.1, ["نوم قليل"])["outside"] is False


def test_minutes_by_weight():
    out = F.minutes_by_weight([{"branch": "أ", "weight": 3}, {"branch": "ب", "weight": 1}], 60)
    assert out["plan"]["أ"] == 45 and out["plan"]["ب"] == 15
    assert F.minutes_by_weight([{"branch": "أ", "weight": 0}], 60)["ok"] is False
    assert F.minutes_by_weight([], 60)["ok"] is False


def test_adjust_plan():
    out = F.adjust_daily_plan(40, ["أ", "ب"])
    assert out["dropped"] == ["ب"]
    assert F.adjust_daily_plan(10, ["أ", "ب"])["dropped"] == []
    assert F.adjust_daily_plan(40, [])["ok"] is False


def test_reward_and_low_energy():
    assert F.quiet_reward("خطوة")["ok"] is True
    assert F.quiet_reward("")["ok"] is False
    assert "خفيف" in F.low_energy_activity("فتور")["verdict"]
    assert F.low_energy_activity("")["ok"] is False


def test_three_minutes_and_angle():
    assert "٣ دقايق" in F.three_minute_test("قاعدة")["task"]
    assert F.three_minute_test("")["ok"] is False
    assert F.single_angle("درس", ["زاوية١", "زاوية٢"])["angle"] == "زاوية١"
    assert F.single_angle("درس", [])["ok"] is False


def test_aversion():
    assert F.aversion_cause("صعوبة")["fix"] == "قسّم لأصغر خطوة"
    assert F.aversion_cause("")["ok"] is False
    assert F.aversion_cause("سبب غامض")["ok"] is False


def test_quiet_and_noise():
    assert F.quiet_hours_tasks(["أدق", "أخف"], True)["task"] == "أدق"
    assert F.quiet_hours_tasks(["أدق", "أخف"], False)["task"] == "أخف"
    assert F.quiet_hours_tasks([], True)["ok"] is False
    assert F.family_call_handling()["ok"] is True
    assert F.noise_resistant_tasks(["حفظ متن", "مراجعة"])["tasks"] == ["مراجعة"]
    assert F.reset_after_noise()["steps"]


def test_interruptions():
    assert F.repeated_interruptions(3)["pause"] is True
    assert F.repeated_interruptions(1)["pause"] is False
    assert F.repeated_interruptions(-1)["ok"] is False


def test_efficiency():
    assert F.completion_vs_time(5, 10, 60)["rate"] == 0.5
    assert F.completion_vs_time(1, 10, 60)["ok"] is False
    assert F.completion_vs_time(-1, 10, 60)["ok"] is False
    assert F.study_hour_efficiency(50, 60)["ok"] is True
    assert F.study_hour_efficiency(20, 60)["ok"] is False
    assert F.study_hour_efficiency(70, 60)["ok"] is False
    assert F.inflation_check(120, 30)["ok"] is False
    assert F.inflation_check(60, 50)["ok"] is True


def test_procrastination_helpers():
    assert F.deferred_reminder(["أ"])["first"] == "أ"
    assert F.deferred_reminder([])["count"] == 0
    assert F.one_question_start("سؤال")["question"] == "سؤال"
    assert F.one_question_start("")["ok"] is False
    assert F.no_perfect_mood("لازم أكون فايق")["ok"] is False
    assert F.no_perfect_mood("جاهز")["ok"] is True
    assert F.shorter_session_test(60, True)["ok"] is True
    assert F.shorter_session_test(60, False)["ok"] is False
    assert F.first_question_block()["step"]
    assert F.subject_transition_delay(30)["ok"] is False
    assert F.subject_transition_delay(5)["ok"] is True


def test_reason_and_open_tasks():
    assert F.delay_reason_one_word("تعبان جدًا")["reason"] == "تعبان"
    assert F.delay_reason_one_word("")["ok"] is False
    out = F.open_tasks_lightening(["أ", "ب", "ج", "د"])
    assert len(out["bounded"]) == 3
    assert F.open_tasks_lightening([])["ok"] is False
    assert F.closing_step()["ok"] is True
    assert F.closing_step("")["ok"] is False


def test_options_boredom_end():
    assert F.too_many_options(["أ", "ب", "ج"])["chosen"] == ["أ"]
    assert F.too_many_options(["أ", "ب"])["chosen"] == ["أ", "ب"]
    assert F.too_many_options([])["ok"] is False
    assert F.repetition_boredom(4)["bored"] is True
    assert F.repetition_boredom(1)["bored"] is False
    assert F.clear_end_time(20, True)["ok"] is True
    assert F.clear_end_time(20, False)["ok"] is False
    assert F.thinking_to_writing()["step"]
    assert F.imperfect_start()["step"]


def test_distractions_freeze_exit():
    assert F.small_distractions(30)["ok"] is False
    assert F.small_distractions(5)["ok"] is True
    assert F.freeze_action()["action"]
    assert F.short_exit(5)["minutes"] == 5
    assert F.short_exit(30)["ok"] is False

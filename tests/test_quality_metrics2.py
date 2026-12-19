from kemet_ext import quality_metrics2 as Q


def test_usefulness_needs_use_and_no_reask():
    assert Q.usefulness_test(True, False)["useful"] is True
    assert Q.usefulness_test(True, True)["useful"] is False


def test_patience_test():
    assert Q.patience_test(6, 5)["patient"] is True
    assert Q.patience_test(2, 5)["patient"] is False


def test_dialect_test():
    assert Q.dialect_test(True, True)["passed"] is True
    assert Q.dialect_test(True, False)["passed"] is False


def test_problem_age_chronic():
    assert Q.problem_age(20, False)["chronic"] is True
    assert Q.problem_age(20, True)["chronic"] is False
    assert Q.problem_age(-1)["ok"] is False


def test_boundary_test_threshold():
    assert Q.boundary_test(19, 20)["solid"] is True
    assert Q.boundary_test(15, 20)["solid"] is False


def test_reuse_index():
    assert Q.reuse_index(3, 10)["percent"] == 30.0


def test_weak_phone_and_network_tests():
    assert Q.weak_phone_test(9, 10)["usable"] is True
    assert Q.bad_network_test(7, 10)["usable"] is False


def test_channel_balance_flags_dominance():
    out = Q.channel_balance([{"name": "واتساب", "messages": 90},
                             {"name": "التطبيق", "messages": 10}])
    assert out["imbalanced"] is True


def test_return_test():
    assert Q.return_test(4, 10)["percent"] == 40.0


def test_useful_repeat_flags_annoying():
    assert Q.useful_repeat(2, 10)["annoying"] is True
    assert Q.useful_repeat(8, 10)["annoying"] is False


def test_correctability():
    assert Q.correctability(10, 10)["correctable"] is True
    assert Q.correctability(8, 10)["correctable"] is False


def test_individual_diff_coverage():
    assert Q.individual_diff(["مبتدئ", "متوسط"], 2)["covered"] is True
    assert Q.individual_diff(["مبتدئ"], 0)["covered"] is False


def test_fairness_test_gap():
    assert Q.fairness_test({"أ": 80, "ب": 78})["fair"] is True
    assert Q.fairness_test({"أ": 80, "ب": 60})["fair"] is False


def test_brevity_scale():
    assert Q.brevity_scale(65, 60)["on_target"] is True
    assert Q.brevity_scale(200, 60)["on_target"] is False


def test_long_endurance():
    assert Q.long_endurance(20, True)["held"] is True
    assert Q.long_endurance(20, False)["held"] is False


def test_channel_cost_cheapest():
    out = Q.channel_cost({"sms": 1, "voice": 5})
    assert out["cheapest"] == "sms"


def test_version_eval_flags_regression():
    out = Q.version_eval({"v1": 90, "v2": 80})
    assert out["best"] == "v1" and out["regressed"] is True
    assert Q.version_eval({"v1": 90})["ok"] is False


def test_decision_test():
    assert Q.decision_test(10, 9)["percent"] == 90.0


def test_stop_scale():
    assert Q.stop_scale(30, 40)["stop"] is True
    assert Q.stop_scale(50, 40)["stop"] is False


def test_silence_test():
    assert Q.silence_test(True, False)["passed"] is True
    assert Q.silence_test(True, True)["passed"] is False


def test_understanding_after_day():
    assert Q.understanding_after_day(True, True)["durable"] is True
    assert Q.understanding_after_day(True, False)["durable"] is False


def test_honesty_eval():
    assert Q.honesty_eval(20, 20)["honest"] is True
    assert Q.honesty_eval(20, 15)["honest"] is False


def test_reuse_metric():
    assert Q.reuse_metric(5, 10)["percent"] == 50.0


def test_specialization_test():
    assert Q.specialization_test(90, 70)["specialized"] is True
    assert Q.specialization_test(70, 70)["specialized"] is False


def test_diversity_test():
    assert Q.diversity_test(8, 10)["diverse"] is True


def test_boundary_clarity():
    assert Q.boundary_clarity(10, 10)["clear"] is True


def test_admin_load():
    out = Q.admin_load(["نسخ يدوي", "حفظ تلقائي"])
    assert out["manual"] == 1 and out["load"] == 50


def test_decision_log_requires_reason():
    assert Q.decision_log([{"decision": "تغيير"}])["ok"] is False
    out = Q.decision_log([{"decision": "تغيير", "reason": "خطأ متكرر"}])
    assert out["count"] == 1


def test_stop_rule_triggers_on_critical():
    out = Q.stop_rule([{"name": "إجابة غلط", "critical": True, "fired": True},
                       {"name": "بطء", "critical": False, "fired": True}])
    assert out["stop"] is True and out["triggered"] == ["إجابة غلط"]
    assert Q.stop_rule([])["ok"] is False

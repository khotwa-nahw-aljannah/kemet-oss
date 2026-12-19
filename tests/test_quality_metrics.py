from kemet_ext import quality_metrics as Q


def test_error_budget_within_limit():
    out = Q.error_budget(1, 100, 2)
    assert out["percent"] == 1.0 and out["within"] is True
    assert Q.error_budget(5, 100, 2)["within"] is False


def test_error_budget_rejects_zero_total():
    assert Q.error_budget(1, 0)["ok"] is False
    assert Q.error_budget(-1, 10)["ok"] is False


def test_understanding_requires_retest():
    assert Q.understanding_measure(True, False)["real_understanding"] is False
    assert Q.understanding_measure(True, True)["real_understanding"] is True


def test_repeat_question_rate_flags_high():
    assert Q.repeat_question_rate(30, 100)["high"] is True
    assert Q.repeat_question_rate(5, 100)["high"] is False


def test_helpful_cost_records_help():
    out = Q.helpful_cost(500, True)
    assert out["tokens"] == 500.0 and out["helped"] is True
    assert Q.helpful_cost(-5, True)["ok"] is False


def test_completion_index():
    assert Q.completion_index(3, 4)["percent"] == 75.0


def test_independence_index():
    assert Q.independence_index(1, 3)["percent"] == 75.0
    assert Q.independence_index(0, 0)["ok"] is False


def test_brevity_balance():
    assert Q.brevity_balance(50, ["حكم"])["balanced"] is True
    assert Q.brevity_balance(200, ["حكم"])["balanced"] is False


def test_clarity_measure_threshold():
    assert Q.clarity_measure(8, 10)["clear"] is True
    assert Q.clarity_measure(3, 10)["clear"] is False


def test_stability_test_detects_variance():
    assert Q.stability_test(["أ", "أ"])["stable"] is True
    assert Q.stability_test(["أ", "ب"])["stable"] is False
    assert Q.stability_test(["أ"])["ok"] is False


def test_regression_detector():
    assert Q.regression_detector(90, 85)["regressed"] is True
    assert Q.regression_detector(80, 88)["regressed"] is False


def test_fix_rate():
    assert Q.fix_rate(3, 4)["percent"] == 75.0
    assert Q.fix_rate(0, 0)["ok"] is False


def test_annoyance_index_flags_noisy():
    assert Q.annoyance_index(5, 20)["noisy"] is True
    assert Q.annoyance_index(1, 50)["noisy"] is False


def test_refusal_test_separates_wrong_refusals():
    out = Q.refusal_test(8, 2)
    assert out["precision"] == 0.8 and out["wrong"] == 2


def test_escalation_rate():
    assert Q.escalation_rate(2, 50)["percent"] == 4.0


def test_withdrawal_point():
    assert Q.withdrawal_point(["رسائل قصيرة", "سكوت"])["withdrawn"] is True
    assert Q.withdrawal_point(["رسالة قصيرة"])["withdrawn"] is False


def test_wait_index_flags_slow():
    assert Q.wait_index(12, 8)["too_slow"] is True
    assert Q.wait_index(3, 8)["too_slow"] is False


def test_clarifying_rate():
    assert Q.clarifying_rate(6, 10)["too_many"] is True


def test_practical_trust_threshold():
    assert Q.practical_trust(10, 9)["trustworthy"] is True
    assert Q.practical_trust(10, 5)["trustworthy"] is False


def test_success_index():
    assert Q.success_index(9, 10)["percent"] == 90.0


def test_fake_improvement_needs_held_out():
    assert Q.fake_improvement(60, 75)["held_out"] is False
    assert Q.fake_improvement(60, 75, 50)["real_improvement"] is False
    assert Q.fake_improvement(60, 75, 70)["real_improvement"] is True

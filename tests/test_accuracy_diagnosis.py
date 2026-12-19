from kemet_ext import accuracy_diagnosis as A


def test_rushed_reading():
    assert A.rushed_reading("اشرح", "شرح", True)["off_task"] is False
    assert A.rushed_reading("اشرح", "تعريف", False)["off_task"] is True
    assert A.rushed_reading("", "x", True)["ok"] is False


def test_forgotten_branches():
    out = A.forgotten_branches("النحو", ["مبتدأ", "خبر", "تمييز"], ["مبتدأ", "خبر"])
    assert out["missing"] == ["تمييز"]
    assert A.forgotten_branches("النحو", ["أ"], ["أ"])["ok"] is True
    assert A.forgotten_branches("النحو", [], [])["ok"] is False


def test_transition_error():
    steps = ["أ", "ب", "ج", "د"]
    assert A.transition_steps_error(steps, 2)["transition_error"] is True
    assert A.transition_steps_error(steps, 1)["transition_error"] is False
    assert A.transition_steps_error(["أ", "ب"], 2)["ok"] is False


def test_similar_cases():
    assert A.similar_cases("قاعدة١", "حالة٢", False)["ok"] is False
    assert A.similar_cases("قاعدة١", "حالة١", True)["ok"] is True


def test_monthly_forecast():
    out = A.monthly_forecast_readings([{"value": 5}, {"value": 8}])
    assert out["trend"] == "تحسن"
    assert A.monthly_forecast_readings([])["ok"] is False
    assert A.forecast_confirm_step()["ok"] is False
    assert A.forecast_confirm_step("راجع باب كذا")["ok"] is True


def test_over_time_comparisons():
    out = A.compound_accuracy_over_time([{"direct": 0.5, "compound": 0.5},
                                         {"direct": 0.9, "compound": 0.6}])
    assert out["compound_lagging"] is True
    assert A.compound_accuracy_over_time([{"direct": 0.5}])["ok"] is False
    assert A.quiz_series_over_time([0.5, 0.8])["trend"] == "تحسن"
    assert A.quiz_series_over_time([0.8, 0.5])["trend"] == "تراجع"
    assert A.reasoning_quality_over_time([0.4, 0.7])["improved"] is True


def test_priority_by_error():
    out = A.priority_by_error_kind("النحو", "فهم")
    assert out["approach"] == "شرح من جديد بأمثلة"
    assert A.priority_by_error_kind("النحو", "غامض")["ok"] is False
    assert A.priority_by_error_kind("", "فهم")["ok"] is False


def test_practice_order():
    assert A.practice_order("متعثر")["order"][0] == "سؤال مباشر"
    assert A.practice_order("متقدم")["order"][0] == "سؤال ربط"
    assert A.practice_order("خارق")["ok"] is False


def test_review_and_gap():
    assert A.pre_lesson_review([])["review"] == []
    assert len(A.pre_lesson_review(["أ", "ب", "ج", "د"])["review"]) == 3
    assert A.weakness_time_gap("التمييز")["ok"] is False
    assert A.weakness_time_gap("التمييز", 3)["days"] == 3
    assert A.weakness_time_gap("التمييز", -1)["ok"] is False


def test_comeback_and_priority():
    out = A.comeback_list(["نحو", "فقه", "تاريخ"])
    assert out["first"] == "نحو" and len(out["rest"]) == 2
    assert A.comeback_list([])["ok"] is False
    chosen = A.similar_lessons_priority({"lesson": "أ", "exam_weight": 5},
                                        {"lesson": "ب", "exam_weight": 3})
    assert chosen["first_choice"] == "أ"
    tie = A.similar_lessons_priority({"lesson": "أ", "exam_weight": 3},
                                     {"lesson": "ب", "exam_weight": 3})
    assert tie["tie"] is True


def test_attempts_and_mock():
    assert A.recent_attempts_warning(10, 1)["unreliable"] is True
    assert A.recent_attempts_warning(10, 60)["unreliable"] is False
    assert A.recent_attempts_warning(-1, 5)["ok"] is False
    assert A.mock_test_gap(1)["reliable"] is False
    assert A.mock_test_gap(3)["reliable"] is True

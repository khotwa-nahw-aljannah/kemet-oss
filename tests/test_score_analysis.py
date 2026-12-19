from kemet_ext import score_analysis as A


def test_accuracy_per_minute_and_the_main_time_sink_are_reported():
    out = A.accuracy_vs_speed([{"model": "نموذج ١", "accuracy": 80, "minutes": 20,
                                "time_sink": "الصياغة"},
                               {"model": "نموذج ٢", "accuracy": 60, "minutes": 20,
                                "time_sink": "الصياغة"}])
    assert out["accuracy_per_minute"] == 3.5 and out["main_time_sink"] == "الصياغة"


def test_an_unknown_time_sink_is_refused():
    out = A.accuracy_vs_speed([{"model": "ن", "accuracy": 50, "minutes": 10,
                                "time_sink": "الموبايل"}])
    assert out["ok"] is False


def test_the_speed_measure_needs_models():
    assert A.accuracy_vs_speed([])["ok"] is False


def test_only_applied_and_inferential_questions_enter_the_deep_set():
    out = A.deep_understanding_set([{"question": "طبّق", "kind": "تطبيقي"},
                                    {"question": "اذكر", "kind": "حفظي"}])
    assert len(out["questions"]) == 1 and out["explain_in_own_words_first"] is True


def test_the_deep_set_needs_qualifying_questions():
    assert A.deep_understanding_set([{"question": "اذكر", "kind": "حفظي"}])["ok"] is False


def test_the_wrong_word_must_exist_in_the_statement():
    out = A.spot_distortion("الحكم مباح", "مباح", "محرم")
    assert out["wrong_word"] == "مباح" and out["fix"] == "محرم"


def test_a_word_missing_from_the_statement_is_refused():
    assert A.spot_distortion("عبارة", "كلمة")["ok"] is False


def test_without_a_named_word_the_student_is_asked():
    out = A.spot_distortion("عبارة فيها تحريف")
    assert out["ask_student"] is True


def test_a_bad_result_is_handled_without_blame_and_two_steps_only():
    out = A.handle_bad_result(40, ["نقطة أولى", "نقطة ثانية", "نقطة ثالثة"])
    assert out["no_blame"] is True and len(out["steps_today"]) == 2
    assert out["max_points"] == 2


def test_a_result_outside_the_range_is_refused():
    assert A.handle_bad_result(120)["ok"] is False

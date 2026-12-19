from kemet_ext import weakness_diagnostics as W


def test_a_chat_command_maps_to_its_report():
    out = W.command("أدلة خطئي")
    assert out["report"] == "أدلة الخطأ" and out["command"] == "أدلة خطئي"


def test_a_command_inside_a_sentence_is_recognised():
    assert W.command("ممكن تقولي نمط أخطائي")["report"] == "نمط الخطأ"


def test_an_unknown_command_is_refused():
    assert W.command("ذاكرلي")["ok"] is False


def test_a_command_needs_text():
    assert W.command("")["ok"] is False


def test_error_evidence_locates_the_exact_word():
    out = W.error_evidence("الوضوء ركن", "الوضوء شرط")
    assert out["differences"][0]["correct"] == "شرط" and out["guess"] is False


def test_an_identical_answer_shows_no_difference():
    out = W.error_evidence("الوضوء شرط", "الوضوء شرط")
    assert out["match"] is True


def test_error_evidence_needs_both_answers():
    assert W.error_evidence("إجابة", "")["ok"] is False


def test_the_same_error_across_lessons_is_a_pattern():
    out = W.error_pattern([{"kind": "استثناء", "lesson": "الطهارة"},
                           {"kind": "استثناء", "lesson": "الصلاة"}])
    assert out["is_pattern"] is True and "استثناء" in out["repeated"]


def test_a_single_lesson_error_is_not_a_pattern():
    out = W.error_pattern([{"kind": "استثناء", "lesson": "الطهارة"}])
    assert out["is_pattern"] is False


def test_a_pattern_needs_recorded_errors():
    assert W.error_pattern([])["ok"] is False


def test_an_understanding_error_sends_you_back_to_the_rule():
    out = W.classify_error("خطأ فهم")
    assert out["next_step"] == "إعادة شرح القاعدة"


def test_an_execution_error_sends_you_to_practice_steps():
    assert W.classify_error("خطأ تنفيذ")["next_step"] == "تدريب على الخطوات"


def test_an_unknown_error_type_is_refused():
    assert W.classify_error("خطأ سرعة")["ok"] is False


def test_a_large_gap_means_the_idea_is_not_consolidated():
    out = W.independent_gap(90, 60)
    assert out["gap"] == 30 and out["not_consolidated"] is True


def test_a_small_gap_means_the_idea_held():
    assert W.independent_gap(90, 85)["not_consolidated"] is False


def test_an_out_of_range_score_is_refused():
    assert W.independent_gap(120, 80)["ok"] is False


def test_a_lucky_guess_needs_review():
    out = W.guess_check(True, 0.2)
    assert out["lucky_guess"] is True and out["review_needed"] is True


def test_a_confident_correct_answer_is_not_a_guess():
    assert W.guess_check(True, 0.9)["lucky_guess"] is False


def test_a_wrong_answer_is_not_a_lucky_guess():
    assert W.guess_check(False, 0.2)["lucky_guess"] is False


def test_an_invalid_confidence_is_refused():
    assert W.guess_check(True, 3)["ok"] is False


def test_a_failed_example_shows_an_application_gap():
    out = W.rule_example_gap("القاعدة", "المثال الذي أخطأت فيه")
    assert out["application_gap"] is True and out["practice_count"] == 3


def test_the_rule_and_the_example_are_both_required():
    assert W.rule_example_gap("القاعدة", "")["ok"] is False


def test_two_confused_terms_need_a_distinguishing_test():
    out = W.term_confusion("الفرض", "الواجب", "استخدمت الفرض مكان الواجب")
    assert out["needs_distinguishing_test"] is True


def test_a_term_cannot_be_confused_with_itself():
    assert W.term_confusion("الفرض", "الفرض")["ok"] is False


def test_a_missed_exception_produces_a_review_card():
    out = W.missed_exception("كل بيع جائز", "بيع الغرر")
    assert out["review_card"] == "كل بيع جائز إلا بيع الغرر"


def test_missed_exception_needs_the_exception():
    assert W.missed_exception("قاعدة", "")["ok"] is False


def test_adjacent_lessons_get_a_two_point_comparison():
    out = W.adjacent_lessons("الطهارة", "الصلاة")
    assert out["comparison_points"] == 2 and out["lessons"] == ["الطهارة", "الصلاة"]


def test_the_same_lesson_is_not_an_adjacent_confusion():
    assert W.adjacent_lessons("الطهارة", "الطهارة")["ok"] is False


def test_a_ruling_without_reason_is_flagged():
    out = W.ruling_without_reason("الوضوء شرط")
    assert out["missing_reason"] is True


def test_a_ruling_with_its_reason_passes():
    out = W.ruling_without_reason("الوضوء شرط", "لأن الطهارة شرط للصلاة")
    assert out["missing_reason"] is False


def test_a_ruling_needs_text():
    assert W.ruling_without_reason("")["ok"] is False


def test_a_drop_after_mastery_goes_to_the_front_of_review():
    out = W.regression([{"lesson": "الطهارة", "score": 95},
                        {"lesson": "الطهارة", "score": 60}])
    assert out["dropped"] and out["review_first"] == ["الطهارة"]


def test_a_stable_lesson_is_not_flagged():
    out = W.regression([{"lesson": "الطهارة", "score": 80},
                        {"lesson": "الطهارة", "score": 78}])
    assert out["dropped"] == []


def test_regression_needs_enough_history():
    assert W.regression([{"lesson": "الطهارة", "score": 80}])["ok"] is False


def test_an_invalid_score_in_history_is_refused():
    assert W.regression([{"lesson": "أ", "score": "جيد"}, {"lesson": "أ", "score": 50}])["ok"] is False

from kemet_ext import grading_accuracy as G


def test_the_model_answer_is_asked_for_its_required_meanings():
    out = G.meaning_marks("الإجابة النموذجية")
    assert out["ask_meanings"] is True


def test_required_meanings_make_the_check_order_independent():
    out = G.meaning_marks("نموذج", ["السبب", "النتيجة"])
    assert out["order_independent"] is True and out["meanings"] == ["السبب", "النتيجة"]


def test_a_model_answer_is_required():
    assert G.meaning_marks("")["ok"] is False


def test_a_meaning_present_in_different_wording_counts():
    out = G.check_meanings("لأن المطر غزير توقفت الحركة", ["المطر غزير", "توقف الحركة"])
    assert out["complete"] is True and out["by_meaning_not_wording"] is True


def test_a_missing_meaning_is_named():
    out = G.check_meanings("لأن المطر غزير", ["المطر غزير", "توقف الحركة"])
    assert out["missing"] == ["توقف الحركة"]


def test_checking_needs_the_required_meanings():
    assert G.check_meanings("إجابة", [])["ok"] is False


def test_checking_needs_a_student_answer():
    assert G.check_meanings("", ["معنى"])["ok"] is False


def test_an_approved_synonym_needs_a_valid_context():
    out = G.accept_synonym("الغزير", "الكثير", ["الكثير"])
    assert out["approved_synonym"] is True and out["needs_context"] is True
    assert out["accepted"] is False


def test_an_approved_synonym_in_a_valid_context_is_accepted():
    out = G.accept_synonym("الغزير", "الكثير", ["الكثير"], True)
    assert out["accepted"] is True


def test_an_unapproved_word_is_not_a_synonym():
    out = G.accept_synonym("الغزير", "القليل", ["الكثير"], True)
    assert out["accepted"] is False and out["approved_synonym"] is False


def test_synonyms_need_the_approved_list():
    assert G.accept_synonym("أ", "ب", [])["ok"] is False


def test_a_later_error_from_the_same_cause_is_linked_not_charged_again():
    out = G.link_later_errors("إهمال الهمزة", ["إهمال الهمزة في السطر الثالث"])
    assert out["linked"] == ["إهمال الهمزة في السطر الثالث"] and out["charge_once"] is True


def test_an_independent_new_error_is_charged():
    out = G.link_later_errors("إهمال الهمزة", ["خطأ في ترتيب الكلمات"])
    assert out["independent"] == ["خطأ في ترتيب الكلمات"] and out["penalise_independent"] is True


def test_no_later_errors_still_charges_once():
    out = G.link_later_errors("خطأ")
    assert out["linked"] == [] and out["charge_once"] is True


def test_the_same_error_is_not_deducted_twice():
    out = G.penalty_once("همزة", ["همزة"])
    assert out["already_charged"] is True and out["apply_deduction"] is False


def test_a_new_error_gets_its_deduction():
    out = G.penalty_once("ترتيب", ["همزة"])
    assert out["apply_deduction"] is True


def test_a_penalty_needs_an_error_key():
    assert G.penalty_once("")["ok"] is False


def test_alternative_methods_accept_any_valid_route():
    out = G.alternative_methods("حل المعادلة", ["التحليل", "القانون العام"])
    assert out["accept_any"] is True and len(out["methods"]) == 2


def test_alternative_methods_need_a_required_result():
    assert G.alternative_methods("", ["طريقة"])["ok"] is False


def test_a_student_method_that_reaches_the_required_result_earns_credit():
    out = G.check_student_method("طريقة مختلفة", ["التحليل"], True)
    assert out["matches_model"] is False and out["credit"] is True


def test_a_method_that_matches_the_model_earns_credit():
    out = G.check_student_method("التحليل", ["التحليل"])
    assert out["credit"] is True


def test_a_wrong_method_without_the_result_earns_nothing():
    out = G.check_student_method("طريقة خاطئة", ["التحليل"])
    assert out["credit"] is False


def test_independent_evidence_allows_the_grade():
    out = G.evidence_independence(["صحة الاستدلال"], ["مخالفة الشرط"])
    assert out["independent"] is True and out["grade_allowed"] is True


def test_overlapping_evidence_blocks_the_grade():
    out = G.evidence_independence(["مخالفة الشرط"], ["مخالفة الشرط"])
    assert out["independent"] is False and out["grade_allowed"] is False


def test_independence_needs_both_evidence_sides():
    assert G.evidence_independence(["صحة"], [])["ok"] is False


def test_the_proven_grades_ratio_counts_only_complete_rows():
    rows = [
        {"quote": "اقتباس", "reference": "مرجع", "criterion": "معيار", "reason": "سبب"},
        {"quote": "اقتباس"},
    ]
    out = G.proven_grades(rows)
    assert out["proven"] == 1 and out["ratio"] == 0.5 and out["incomplete"] == [1]


def test_the_proven_ratio_is_kept_separate_from_the_test_count():
    rows = [{"quote": "ق", "reference": "ر", "criterion": "م", "reason": "س"}]
    out = G.proven_grades(rows)
    assert out["ratio"] == 1.0 and out["separate_from_test_count"] is True


def test_the_proven_indicator_needs_rows():
    assert G.proven_grades([])["ok"] is False

from kemet_ext import appeal_quality as a


# ---- 879
def test_a_changed_decision_shows_before_after_and_the_reason():
    out = a.compare_before_after({"score": 1, "evidence": ["ص ١٢"]},
                                 {"score": 2, "reason": "المرجع ص ١٢"})
    assert out["ok"] is True and out["diff"] == 1.0
    assert "1 ← 2" in out["verdict"] and "المرجع ص ١٢" in out["verdict"]


def test_a_score_change_without_a_reason_is_refused():
    out = a.compare_before_after({"score": 1}, {"score": 2})
    assert out["ok"] is False and "من غير سبب" in out["verdict"]


def test_an_unchanged_decision_keeps_the_old_one():
    out = a.compare_before_after({"score": 1}, {"score": 1, "reason": "الدليل مش كافي"})
    assert out["diff"] == 0 and "زي ما هو" in out["verdict"]


# ---- 880
def test_items_outside_the_appeal_are_frozen():
    out = a.frozen_items({"items": [{"id": "i1", "score": 1}, {"id": "i2", "score": 2}]},
                         "i1", {"i2": 0})
    assert out["ok"] is False and out["touched"] == ["i2"]


def test_only_the_appealed_item_may_move():
    out = a.frozen_items({"items": [{"id": "i1", "score": 1}, {"id": "i2", "score": 2}]},
                         "i1", {"i1": 2})
    assert out["ok"] is True and out["frozen"] == ["i2"]


# ---- 881
def test_a_different_student_reference_is_surfaced_not_silently_applied():
    out = a.reference_dispute({"version": "2", "text": "نص"},
                              {"version": "3", "source": "كتاب", "text": "نص تاني"})
    assert out["conflict"] is True and "قبل أي تعديل" in out["verdict"]


def test_agreeing_references_change_nothing():
    out = a.reference_dispute({"version": "3", "text": "الفاعل مرفوع"},
                              {"version": "3", "source": "كتاب", "text": "الفاعل مرفوع"})
    assert out["conflict"] is False


def test_a_reference_without_a_version_cannot_be_compared():
    assert a.reference_dispute({"text": "نص"}, {"source": "كتاب"})["usable"] is False


# ---- 883
def test_evidence_from_another_course_is_rejected():
    out = a.student_evidence_validity({"title": "كيمياء الباب الأول"}, "فيزياء", "السرعة")
    assert out["valid"] is False and "مش من مقرر" in out["verdict"]


def test_evidence_from_the_course_but_not_the_question_has_limits():
    out = a.student_evidence_validity({"title": "فيزياء الباب الثالث"}, "فيزياء", "ما إعراب الفاعل")
    assert out["valid"] is True and out["limits"]
    assert "مش إن الإجابة صح" in out["verdict"]


# ---- 884
def test_the_blind_review_package_hides_the_old_score():
    out = a.blind_review("س", "ج", "د")
    assert out["blind"] is True and "score" not in out["payload"]


def test_the_blind_decision_is_compared_afterwards():
    assert a.compare_review({"score": 2}, {"score": 1})["same"] is False
    assert a.compare_review({"score": 2}, {"score": 2})["same"] is True


# ---- 885
def test_repeating_the_same_appeal_gives_the_same_result():
    assert a.appeal_consistency([[1, 2], [1, 2]])["consistent"] is True


def test_a_flip_flopping_appeal_is_caught():
    out = a.appeal_consistency([[1, 2], [1, 3]])
    assert out["consistent"] is False and out["unstable"] == [1]


# ---- 886
def test_a_rejection_names_its_cause_and_evidence():
    out = a.rejection_reason("المرجع", "ص ١٢ بيقول كذا")
    assert out["ok"] is True and "المرجع" in out["verdict"]


def test_a_generic_rejection_is_refused():
    assert a.rejection_reason("مزاج", "")["ok"] is False
    assert a.rejection_reason("المرجع", "")["ok"] is False


# ---- 887
def test_a_partial_change_recomputes_the_total():
    out = a.recompute_total([{"score": 1}, {"score": 2}], displayed=4)
    assert out["ok"] is False and out["total"] == 3.0


def test_a_matching_total_passes():
    assert a.recompute_total([{"score": 1}, {"score": 2}], 3)["ok"] is True


# ---- 889
def test_two_reports_for_the_same_answer_are_diffed_by_element():
    out = a.attempt_diff({"question": "س", "answer": "ج", "reference": "م",
                          "rubric_version": "1", "score": 2},
                         {"question": "س", "answer": "ج", "reference": "م",
                          "rubric_version": "2", "score": 2})
    assert out["same"] is False and out["first_changed"] == "rubric_version"


def test_same_inputs_with_different_scores_is_a_contradiction():
    payload = {"question": "س", "answer": "ج", "reference": "م", "rubric_version": "1"}
    out = a.attempt_diff(dict(payload, score=2), dict(payload, score=1))
    assert out["changed"] == [] and "تناقض" in out["verdict"]


# ---- 890
def test_a_model_update_that_regresses_is_flagged():
    out = a.model_update_regression({"i1": 1, "i2": 2}, {"i1": 1, "i2": 1})
    assert out["ok"] is False and out["regressions"][0]["item"] == "i2"


def test_a_missing_baseline_item_counts_as_a_regression():
    out = a.model_update_regression({"i1": 1, "i2": 2}, {"i1": 1})
    assert any(r.get("why") == "اتشال من التشغيل" for r in out["regressions"])


def test_no_regression_passes():
    assert a.model_update_regression({"i1": 1}, {"i1": 1})["ok"] is True


# ---- 891
def test_edge_cases_need_an_approved_decision_each():
    out = a.edge_case_check("الفاعل مرفوع", ["الفاعل مرفوع؟"], [2])
    assert out["ok"] is True and out["rows"][0]["expected"] == 2


def test_a_missing_edge_decision_blocks_the_set():
    out = a.edge_case_check("نص", ["أ", "ب"], [2])
    assert out["ok"] is False and "ناقصة" in out["verdict"]


# ---- 892
def test_a_golden_entry_needs_label_score_reason_and_approval():
    out = a.golden_bank([{"id": "g1", "answer": "نص", "label": "صحيحة"}])
    assert out["ok"] is False and len(out["problems"]) == 3


def test_a_complete_golden_entry_passes():
    out = a.golden_bank([{"id": "g1", "answer": "نص", "label": "ناقصة", "score": 1,
                          "reason": "ناقص عنصر", "approved_by": "مراجعة"}])
    assert out["ok"] is True and out["count"] == 1


def test_an_unknown_golden_label_is_refused():
    out = a.golden_bank([{"id": "g1", "answer": "نص", "label": "حلو", "score": 1,
                          "reason": "كذا", "approved_by": "م"}])
    assert any("تصنيف مش معروف" in p for p in out["problems"])


# ---- 894
def test_errors_are_classified_and_rated_per_class():
    out = a.error_classes([{"expected": "خاطئة", "score": 1, "max": 1, "expected_score": 0},
                           {"expected": "صحيحة", "score": 0.5, "max": 1, "expected_score": 1}])
    assert out["counts"]["قبول خاطئ"] == 1 and out["counts"]["رفض خاطئ"] == 1
    assert out["rates"]["قبول خاطئ"] == 1.0


def test_a_clean_sample_reports_no_errors():
    out = a.error_classes([{"expected": "صحيحة", "score": 1, "max": 1, "expected_score": 1}])
    assert out["worst"] is None


# ---- 895
def test_the_false_reject_rate_counts_wronged_correct_answers():
    out = a.false_reject_rate([{"expected": "صحيحة", "score": 0.5, "expected_score": 1},
                               {"expected": "صحيحة", "score": 1, "expected_score": 1}])
    assert out["wronged"] == 1 and out["rate"] == 0.5


def test_no_correct_answers_means_no_rate():
    assert a.false_reject_rate([])["rate"] is None


# ---- 896
def test_the_false_accept_rate_counts_wrong_answers_with_full_marks():
    out = a.false_accept_rate([{"expected": "خاطئة", "score": 1, "max": 1}])
    assert out["accepted"] == 1 and out["rate"] == 1.0


# ---- 897
def test_same_meaning_answers_must_get_the_same_score():
    out = a.equivalence_fairness([{"meaning": "م1", "scores": [2, 2]},
                                  {"meaning": "م2", "scores": [2, 1]}])
    assert out["fair"] is False and out["unfair"][0]["meaning"] == "م2"


def test_fair_groups_pass():
    assert a.equivalence_fairness([{"meaning": "م1", "scores": [2, 2]}])["fair"] is True


# ---- 898
def test_a_meaning_changing_diacritic_must_change_the_score():
    out = a.diacritic_sensitivity([{"id": "d1", "changes_meaning": True, "scored_same": True}])
    assert out["ok"] is False and "ما اتغيرتش" in out["verdict"]


def test_a_harmless_diacritic_must_not_be_penalised():
    out = a.diacritic_sensitivity([{"id": "d2", "changes_meaning": False, "scored_same": False}])
    assert out["ok"] is False and "اتخصم عليه" in out["verdict"]


def test_correct_diacritic_handling_passes():
    out = a.diacritic_sensitivity([{"id": "d1", "changes_meaning": True, "scored_same": False},
                                   {"id": "d2", "changes_meaning": False, "scored_same": True}])
    assert out["ok"] is True


# ---- 899
def test_a_harmless_spelling_error_must_not_reject_the_answer():
    out = a.spelling_sensitivity([{"id": "s1", "changes_meaning": False, "rejected": True}])
    assert out["ok"] is False and "غير مؤثر" in out["verdict"]


def test_a_meaning_changing_spelling_error_must_be_caught():
    out = a.spelling_sensitivity([{"id": "s2", "changes_meaning": True, "rejected": False}])
    assert out["ok"] is False and "غيّر المعنى وعدّى" in out["verdict"]


# ---- 900
def test_the_grounded_ratio_counts_only_fully_evidenced_items():
    out = a.grounded_score_ratio([{"quote": "q", "reference": "r", "criterion": "c",
                                   "reason": "why"}, {"quote": "q"}])
    assert out["grounded"] == 1 and out["ratio"] == 0.5
    assert "لوحة داخلية" in out["panel"]


def test_an_empty_report_has_no_ratio():
    assert a.grounded_score_ratio([])["ratio"] == 0.0

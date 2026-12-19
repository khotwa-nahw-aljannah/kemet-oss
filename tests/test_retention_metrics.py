from kemet_ext import retention_metrics as M


def test_retention_between_immediate_and_delayed():
    out = M.delayed_fingerprint(90, 60)
    assert out["retention"] == 67 and out["weak_retention"] is True


def test_good_retention_is_not_flagged():
    assert M.delayed_fingerprint(90, 85)["weak_retention"] is False


def test_an_out_of_range_score_is_refused():
    assert M.delayed_fingerprint(120, 60)["ok"] is False


def test_confusable_pairs_need_two_different_items():
    out = M.confusable_pairs([("الفرض", "الواجب")], ["خلطت بينهما"])
    assert out["pairs"] and out["custom_review"] is True


def test_identical_pairs_are_refused():
    assert M.confusable_pairs([("الفرض", "الفرض")])["ok"] is False


def test_context_dependence_is_detected():
    out = M.context_detector(90, 50)
    assert out["context_dependent"] is True


def test_a_strong_out_of_context_recall_is_not_context_dependent():
    assert M.context_detector(85, 80)["context_dependent"] is False


def test_recall_speed_is_classified():
    assert M.recall_speed([3, 4])["level"] == "سهل"
    assert M.recall_speed([10, 12])["level"] == "متوسط"
    assert M.recall_speed([30])["level"] == "صعب"


def test_a_non_positive_time_is_refused():
    assert M.recall_speed([0])["ok"] is False


def test_the_same_meaning_in_new_wording_passes():
    out = M.rephrase_test("الوضوء شرط لصحة الصلاة", "صحة الصلاة تتوقف على الوضوء")
    assert out["same_meaning"] is True


def test_a_different_answer_under_rephrasing_is_flagged():
    out = M.rephrase_test("الوضوء شرط", "الزكاة ركن")
    assert out["same_meaning"] is False


def test_the_term_is_not_shown_when_testing_meaning():
    out = M.meaning_without_term("الاستصحاب", "البقاء على الأصل", "الاستصحاب")
    assert out["recalled"] is True and out["term_shown"] is False


def test_a_wrong_term_is_recorded():
    assert M.meaning_without_term("الاستصحاب", "وصف", "القياس")["recalled"] is False


def test_a_corrected_item_needs_a_retest():
    out = M.recover_after_error("شرط الوضوء", corrected=True, retested=False)
    assert out["needs_retest"] is True


def test_a_retested_item_is_closed():
    out = M.recover_after_error("شرط الوضوء", corrected=True, retested=True)
    assert out["needs_retest"] is False


def test_interference_shows_in_the_mixed_test():
    out = M.interference("حكم الطهارة", "حكم الصلاة", mixed_correct=False)
    assert out["interference"] is True


def test_a_clean_mixed_test_shows_no_interference():
    assert M.interference("أ", "ب", mixed_correct=True)["interference"] is False


def test_missing_links_make_the_map_incomplete():
    out = M.links_completeness([{"pair": "الشرط والركن", "correct": True},
                                {"pair": "الفرض والواجب", "correct": False}])
    assert out["complete"] is False and out["missing"] == ["الفرض والواجب"]


def test_mechanical_sequence_is_flagged_when_function_is_unclear():
    out = M.sequence_function("الخطوة الثالثة", explained=False, related=True)
    assert out["mechanical_sequence"] is True


def test_an_explained_sequence_is_not_mechanical():
    out = M.sequence_function("الخطوة الثالثة", explained=True, related=True)
    assert out["mechanical_sequence"] is False


def test_a_stable_answer_across_days_is_recorded():
    out = M.answer_stability(["الوضوء شرط", "الوضوء شرط"])
    assert out["stable"] is True and out["variants"] == 1


def test_changing_answers_are_flagged():
    assert M.answer_stability(["الوضوء شرط", "الوضوء ركن"])["stable"] is False


def test_a_matching_answer_has_no_deviation():
    out = M.deviation_from_source("الوضوء شرط لصحة الصلاة", "الوضوء شرط لصحة الصلاة")
    assert out["matches_reference"] is True and out["kinds"] == []


def test_a_dropped_word_is_a_deletion():
    out = M.deviation_from_source("الوضوء شرط", "الوضوء شرط لصحة الصلاة")
    assert "حذف" in out["kinds"] and out["missing"]


def test_an_added_word_is_an_addition():
    out = M.deviation_from_source("الوضوء شرط دائمًا", "الوضوء شرط")
    assert "إضافة" in out["kinds"] and out["extra"] == ["دائما"]


def test_original_text_and_inference_are_classified():
    out = M.original_vs_inference([{"text": "نص", "kind": "نص أصلي",
                                    "classified_correctly": True},
                                   {"text": "استنتاج", "kind": "استنتاج",
                                    "classified_correctly": False}])
    assert out["needs_boundary_review"] is True


def test_an_unknown_classification_is_refused():
    assert M.original_vs_inference([{"text": "x", "kind": "رأي"}])["ok"] is False


def test_meaning_holds_when_all_elements_survive():
    out = M.meaning_stability(["شرط", "صحة"], ["الشرط", "صحة الصلاة"])
    assert out["meaning_stable"] is True


def test_a_lost_element_means_the_meaning_moved():
    out = M.meaning_stability(["شرط", "صحة"], ["الشرط"])
    assert out["missing"] == ["صحة"]


def test_a_concept_bound_to_one_example_is_detected():
    out = M.example_variation(True, False)
    assert out["bound_to_example"] is True


def test_a_concept_that_transfers_passes():
    assert M.example_variation(True, True)["bound_to_example"] is False


def test_memorising_ahead_of_understanding_is_flagged():
    out = M.balance_memorise_understand(90, 60)
    assert out["needs_understanding"] is True


def test_understanding_ahead_of_memorising_is_flagged():
    out = M.balance_memorise_understand(55, 85)
    assert out["needs_memorising"] is True


def test_understanding_without_retention_is_detected():
    out = M.understand_without_retention(90, 55)
    assert out["understanding_without_retention"] is True


def test_memorising_without_application_is_detected():
    out = M.memorise_without_apply(90, 55)
    assert out["memorise_without_apply"] is True


def test_review_efficiency_is_gain_per_minute():
    out = M.review_efficiency(10, 20)
    assert out["per_minute"] == 0.5


def test_efficiency_needs_positive_minutes():
    assert M.review_efficiency(10, 0)["ok"] is False


def test_topics_are_ordered_by_expected_gain():
    out = M.expected_gain([{"topic": "أ", "gains": [2, 4]}, {"topic": "ب", "gains": [9]}])
    assert out["order"][0] == "ب"


def test_expected_gain_needs_history():
    assert M.expected_gain([])["ok"] is False


def test_stable_verbal_recall_with_weak_explanation_shifts_to_understanding():
    out = M.shift_to_understanding(90, 55, 90)
    assert out["shift"] is True


def test_good_explanation_needs_no_shift():
    assert M.shift_to_understanding(90, 85, 85)["shift"] is False


def test_maturity_levels_are_classified():
    assert M.maturity(1, False, False)["level"] == "ناشئ"
    assert M.maturity(2, False, False)["level"] == "متقدم"
    assert M.maturity(4, True, True)["level"] == "مستقر"


def test_maturity_needs_a_valid_session_count():
    assert M.maturity(-1, True, True)["ok"] is False


def test_after_a_long_break_a_high_score_needs_no_relearning():
    out = M.after_long_break(85, previously_mastered=True)
    assert out["action"] == "لا حاجة لإعادة التعلم"


def test_a_middling_score_needs_a_quick_refresh():
    assert M.after_long_break(55)["action"] == "استعادة سريعة"


def test_a_low_score_needs_relearning():
    assert M.after_long_break(20)["action"] == "إعادة تعلم"


def test_fragmented_memorising_is_detected():
    out = M.fragmented_vs_whole([90, 85], 55)
    assert out["fragmented"] is True


def test_a_coherent_whole_is_not_fragmented():
    assert M.fragmented_vs_whole([85, 80], 82)["fragmented"] is False


def test_a_self_review_that_moves_away_from_the_source_is_flagged():
    out = M.self_review_quality("الوضوء شرط لصحة الصلاة", "الوضوء ركن",
                                "الوضوء شرط لصحة الصلاة")
    assert out["misjudged"] is True


def test_exam_readiness_combines_coverage_and_stability():
    out = M.exam_readiness([{"coverage": 80, "stability": 60},
                            {"coverage": 100, "stability": 80}])
    assert out["readiness"] == 80 and out["by_study_order"] is False


def test_readiness_needs_units():
    assert M.exam_readiness([])["ok"] is False

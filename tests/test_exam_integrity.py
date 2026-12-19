from kemet_ext import exam_integrity as e


# ---- 822 / 823
def test_the_same_answer_scores_the_same_across_wording():
    assert e.stability_report([2, 2, 2])["stable"] is True


def test_a_score_that_moves_with_the_wording_is_flagged():
    out = e.stability_report([2, 2, 1.5], "الصياغة")
    assert out["stable"] is False and out["spread"] == 0.5
    assert "مش ثابت" in out["verdict"]


def test_one_variant_is_not_enough_to_claim_stability():
    assert e.stability_report([2])["stable"] is None


# ---- 824
def test_an_empty_answer_is_named_empty():
    out = e.empty_or_partial("   ", ["الفاعل"])
    assert out["state"] == "فارغة" and "فارغة" in out["verdict"]


def test_a_short_answer_with_one_element_is_partial_not_zero():
    out = e.empty_or_partial("الفاعل بس", ["الفاعل", "العلامة"])
    assert out["state"] == "ناقصة" and out["score_state"] == "جزئية"


def test_an_irrelevant_answer_is_not_called_empty():
    out = e.empty_or_partial("مش عارف", ["الفاعل", "العلامة"])
    assert out["state"] == "بعيدة" and "مش صفر لعدم وجود إجابة" in out["verdict"]


# ---- 825
def test_a_concise_answer_covering_everything_gets_full_marks():
    out = e.accept_concise("الفاعل مرفوع بالضمة", ["الفاعل", "الضمة"])
    assert out["full"] is True and "درجة كاملة" in out["verdict"]


def test_a_concise_answer_missing_a_point_does_not():
    out = e.accept_concise("الفاعل مرفوع", ["الفاعل", "الضمة"])
    assert out["full"] is False


# ---- 826
def test_a_long_answer_can_still_miss_the_point():
    out = e.coverage(" ".join(["كلام"] * 70), ["الفاعل", "الضمة"])
    assert out["long_but_thin"] is True and out["missing"] == ["الفاعل", "الضمة"]
    assert "طويلة" in out["verdict"]


def test_coverage_is_measured_in_points_not_words():
    out = e.coverage("الفاعل مرفوع بالضمة", ["الفاعل", "الضمة"])
    assert out["ratio"] == 1.0


# ---- 827
def test_copying_the_book_in_an_applied_question_is_flagged():
    text = "الطالب يجيب كذا ويراعي كذا"
    out = e.copied_without_application(text, text, requires_application=True)
    assert out["flagged"] is True and "مفيش دليل تطبيق" in out["verdict"]


def test_copying_is_fine_for_a_recall_question():
    text = "الطالب يجيب كذا"
    out = e.copied_without_application(text, text, requires_application=False)
    assert out["similar"] is True and out["flagged"] is False


# ---- 828
def test_a_contradictory_given_suspends_decisive_grading():
    out = e.question_defect("احسب السرعة", [("الزمن", "2"), ("الزمن", "3")], "احسب السرعة")
    assert out["defect"] is True and out["suspend"] is True
    assert "متكرر بقيمتين" in out["verdict"]


def test_a_question_without_a_requirement_is_a_defect():
    out = e.question_defect("الفيزياء والباب التالت", [], "")
    assert out["defect"] is True


def test_a_sound_question_passes():
    out = e.question_defect("احسب السرعة", [("المسافة", "10")], "احسب السرعة")
    assert out["defect"] is False


# ---- 829
def test_two_correct_options_are_both_accepted():
    out = e.multiple_correct(["أ", "ب", "ج"], {"أ": True, "ب": True, "ج": False})
    assert out["valid"] is True and out["correct"] == ["أ", "ب"]


def test_a_question_with_no_correct_option_is_suspended():
    out = e.multiple_correct(["أ", "ب"], {"أ": False, "ب": False})
    assert out["valid"] is False and "معلّق" in out["verdict"]


# ---- 830
def test_a_key_that_contradicts_the_reference_stops_grading():
    out = e.key_conflict("الضمة", "الفتحة")
    assert out["conflict"] is True and "التصحيح موقوف" in out["verdict"]


def test_a_key_matching_the_reference_passes():
    assert e.key_conflict("الضمة", "الضمة")["conflict"] is False


def test_an_unverifiable_key_is_declared_unverified():
    out = e.key_conflict("الضمة", "")
    assert out["known"] is False and "مش متحقّق" in out["verdict"]


# ---- 831
def test_an_opinion_question_gets_multiple_criteria():
    out = e.open_question("ما رأيك في استخدام الطاقة النووية؟")
    assert out["open"] is True and len(out["criteria"]) >= 2
    assert "معايير قبول متعددة" in out["verdict"]


def test_a_closed_question_has_no_open_criteria():
    assert e.open_question("احسب السرعة إذا كانت المسافة ١٠ م والزمن ٢ ث")["open"] is False


# ---- 832
def test_a_displayed_score_that_does_not_match_the_items_is_refused():
    out = e.transfer_score([{"score": 1}, {"score": 2}], 4)
    assert out["ok"] is False and "التقرير مرفوض" in out["verdict"]


def test_only_approved_items_are_summed():
    out = e.transfer_score([{"score": 1, "approved": True}, {"score": 2, "approved": False}], 1)
    assert out["ok"] is True and out["computed"] == 1.0


# ---- 833
def test_a_score_above_the_maximum_is_clamped():
    out = e.check_bounds(11, 10)
    assert out["ok"] is False and out["clamped"] == 10.0


def test_a_negative_score_is_clamped_to_zero():
    out = e.check_bounds(-2, 10)
    assert out["ok"] is False and out["clamped"] == 0.0


# ---- 834
def test_fractions_are_added_exactly_and_rounded_once():
    out = e.exact_total(["0.33", "0.33", "0.33"])
    assert out["exact"] == 0.99 and out["rounded"] == 1.0
    assert "تقريب واحد" in out["rule"] and out["drift"] != 0


# ---- 835
def test_the_final_score_can_be_rebuilt_from_its_items():
    out = e.reproduce([{"score": 1, "weight": 2}, {"score": 0.5, "weight": 1}])
    assert out["total"] == 2.5 and out["steps"] == 2


# ---- 836
def test_a_report_that_disagrees_with_the_stored_record_is_refused():
    out = e.report_matches_record({"score": 2, "of": 3}, {"score": 1, "of": 3})
    assert out["match"] is False and "مرفوض" in out["verdict"]


def test_a_matching_report_passes():
    assert e.report_matches_record({"score": 2}, {"score": 2})["match"] is True


# ---- 837
def test_a_silent_score_change_is_refused():
    out = e.versioned_result([{"version": 1, "score": 2}], {"score": 1, "of": 3, "attempt": "a1"})
    assert out["saved"] is False and "الصامت مرفوض" in out["verdict"]


def test_a_change_with_a_reason_is_versioned():
    out = e.versioned_result([{"version": 1, "score": 2}],
                             {"score": 1, "of": 3, "attempt": "a1"}, reason="مراجعة بشرية")
    assert out["saved"] is True and out["version"] == 2
    assert "مراجعة بشرية" in out["verdict"]


def test_the_first_result_gets_version_one():
    out = e.versioned_result([], {"score": 2, "of": 3, "attempt": "a1"})
    assert out["version"] == 1 and out["saved"] is True


# ---- 838
def test_an_artifact_from_another_attempt_is_rejected():
    out = e.new_attempt("a1", [{"attempt": "a1"}, {"attempt": "a2"}])
    assert out["ok"] is False and len(out["mismatched"]) == 1


def test_a_report_without_an_attempt_id_is_rejected():
    assert e.new_attempt("")["ok"] is False


def test_everything_bound_to_one_attempt_passes():
    out = e.new_attempt("a1", [{"attempt": "a1"}, {"attempt": "a1"}])
    assert out["ok"] is True


# ---- 839
def test_a_report_with_an_undecided_item_is_blocked():
    out = e.items_complete(["أ", "ب"], {"أ": "تم"})
    assert out["complete"] is False and out["pending"] == ["ب"]


def test_all_items_decided_passes():
    assert e.items_complete(["أ", "ب"], {"أ": "تم", "ب": "تم"})["complete"] is True


# ---- 840
def test_an_unreadable_item_is_undecided_not_zero():
    out = e.undecidable("الصورة مش واضحة", "بند ٢")
    assert out["state"] == e.UNDECIDED and out["score"] is None
    assert out["ask_rewrite"] is True and "مفيش خصم" in out["verdict"]


def test_undecided_without_a_reason_still_states_one():
    assert "مفيش سبب" in e.undecidable("")["verdict"]


# ---- 841
def test_items_on_a_blurry_region_become_undecided():
    out = e.image_quality_gate({"r1": 0.3, "r2": 0.9},
                               {"بند ١": ["r1"], "بند ٢": ["r2"]})
    assert out["ok"] is False and [b["item"] for b in out["blocked"]] == ["بند ١"]


def test_a_clear_photo_passes():
    assert e.image_quality_gate({"r1": 0.9}, {"بند ١": ["r1"]})["ok"] is True

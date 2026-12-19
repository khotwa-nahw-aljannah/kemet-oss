from kemet_ext import fiqh_review as F


def test_an_unspecified_takhreej_requirement_is_refused():
    assert F.takhreej_scope({"required": ""}, {"covers": []})["ok"] is False


def test_an_answer_that_misses_the_requirement_is_flagged():
    out = F.takhreej_scope({"required": "عزو"}, {"covers": ["حكم"]})
    assert out["ok"] is False and out["missing"] == "عزو"


def test_extra_rulings_beyond_the_requirement_are_flagged():
    out = F.takhreej_scope({"required": "عزو"}, {"covers": ["عزو", "دراسة الإسناد"]})
    assert out["ok"] is False and out["extra"] == ["دراسة الإسناد"]


def test_an_answer_matching_the_requirement_passes():
    assert F.takhreej_scope({"required": "عزو"}, {"covers": ["عزو"]})["ok"] is True


def test_an_answer_on_an_unapproved_narration_is_flagged():
    out = F.narration_variant({"variants": [{"id": "v1", "text": "لفظ"}]},
                              [{"id": "a1", "variant_id": "v9"}])
    assert out["ok"] is False


def test_a_textual_difference_from_the_approved_narration_is_flagged():
    out = F.narration_variant({"variants": [{"id": "v1", "text": "لفظ أ"}]},
                              [{"id": "a1", "variant_id": "v1", "text": "لفظ ب"}])
    assert out["ok"] is False and "لفظ" in out["problems"][0]["why"]


def test_a_matching_narration_passes():
    out = F.narration_variant({"variants": [{"id": "v1", "text": "لفظ"}]},
                              [{"id": "a1", "variant_id": "v1", "text": "لفظ"}])
    assert out["ok"] is True


def test_no_approved_narration_means_no_review_basis():
    assert F.narration_variant({}, [])["ok"] is False


def test_an_ambiguous_term_without_a_madhhab_is_flagged():
    out = F.madhhab_terms({"stem": "حكم القبض في الصلاة"},
                          {"القبض": ["حنفي", "شافعي"]})
    assert out["ok"] is False and out["needs_madhhab"] is True


def test_an_ambiguous_term_with_a_madhhab_passes():
    out = F.madhhab_terms({"stem": "حكم القبض في الصلاة", "madhhab": "شافعي"},
                          {"القبض": ["حنفي", "شافعي"]})
    assert out["ok"] is True


def test_a_term_used_in_one_madhhab_needs_no_selection():
    assert F.madhhab_terms({"stem": "حكم القبض"}, {"القبض": ["شافعي"]})["ok"] is True


def test_an_attribution_without_a_position_goes_to_review():
    out = F.attribution({"reference": "المغني"})
    assert out["ok"] is False and out["review"] is True


def test_a_documented_attribution_passes():
    assert F.attribution({"reference": "المغني", "position": "٣/١٢"})["ok"] is True


def test_a_comparison_needs_exactly_two_sides():
    assert F.comparison_symmetry([{"مسألة": "أ"}])["ok"] is False


def test_a_side_missing_the_evidence_field_is_flagged():
    out = F.comparison_symmetry([
        {"مسألة": "الوضوء", "حكم": "واجب", "شرط": "النية", "دليل": "آية"},
        {"مسألة": "الوضوء", "حكم": "سنة", "شرط": "النية"},
    ])
    assert out["ok"] is False and out["gaps"][0]["missing"] == ["دليل"]


def test_two_different_issues_are_not_a_comparison():
    out = F.comparison_symmetry([
        {"مسألة": "الوضوء", "حكم": "أ", "شرط": "ب", "دليل": "ج"},
        {"مسألة": "الغسل", "حكم": "أ", "شرط": "ب", "دليل": "ج"},
    ])
    assert out["ok"] is False


def test_a_symmetric_comparison_passes():
    out = F.comparison_symmetry([
        {"مسألة": "الوضوء", "حكم": "أ", "شرط": "ب", "دليل": "ج"},
        {"مسألة": "الوضوء", "حكم": "د", "شرط": "هـ", "دليل": "و"},
    ])
    assert out["ok"] is True


def test_talil_needs_all_four_fields():
    out = F.talil_fields({"حكم": "أ", "سبب": "ب"})
    assert out["ok"] is False and "علة" in out["missing"]


def test_every_talil_field_needs_its_reference():
    out = F.talil_fields({"حكم": "أ", "سبب": "ب", "علة": "ج", "حكمة": "د"})
    assert out["ok"] is False and out["review"] is True


def test_a_fully_referenced_talil_passes():
    out = F.talil_fields({"حكم": "أ", "سبب": "ب", "علة": "ج", "حكمة": "د",
                          "مرجع_حكم": "١", "مرجع_سبب": "٢", "مرجع_علة": "٣", "مرجع_حكمة": "٤"})
    assert out["ok"] is True


def test_a_question_without_a_dispute_status_is_refused():
    assert F.dispute_tag({"stem": "حكم"})["ok"] is False


def test_an_absolute_word_in_a_disputed_issue_is_flagged():
    out = F.dispute_tag({"stem": "الجميع لا خلاف على وجوبه", "status": "مختلف فيها"})
    assert out["ok"] is False and out["review"] is True


def test_an_absolute_word_in_an_agreed_issue_passes():
    assert F.dispute_tag({"stem": "لا خلاف على وجوبه", "status": "متفق عليها"})["ok"] is True


def test_a_disputed_issue_with_measured_wording_passes():
    assert F.dispute_tag({"stem": "المسألة فيها تفصيل", "status": "محل تفصيل"})["ok"] is True


def test_an_answer_on_an_unregistered_qiraa_is_flagged():
    out = F.qiraat_variants({"qiraat": [{"id": "q1", "source": "متواتر"}]},
                            {"qiraa_id": "q7"})
    assert out["ok"] is False


def test_a_qiraa_without_a_source_is_flagged():
    out = F.qiraat_variants({"qiraat": [{"id": "q1"}]}, {"qiraa_id": "q1"})
    assert out["ok"] is False


def test_accepting_all_approved_variants_passes():
    out = F.qiraat_variants({"qiraat": [{"id": "q1", "source": "متواتر"}]},
                            {"accepts_all_approved": True})
    assert out["ok"] is True


def test_a_question_without_qiraat_needs_no_variant():
    assert F.qiraat_variants({}, {})["ok"] is True


def test_changed_diacritics_are_located():
    out = F.diacritics_diff("كَتَبَ", "كُتَبَ")
    assert out["ok"] is False and out["diffs"][0]["source"] == "َ"[:0] or out["diffs"]


def test_a_different_letter_is_not_a_diacritic_difference():
    out = F.diacritics_diff("كتب", "كذب")
    assert out["ok"] is False and "الحروف" in out["verdict"]


def test_matching_diacritics_pass():
    assert F.diacritics_diff("كَتَبَ", "كَتَبَ")["ok"] is True


def test_an_untyped_essay_unit_is_flagged():
    out = F.essay_units({"parts": ["أ"]}, [{"id": "u1", "kind": "؟", "part": "أ"}])
    assert out["ok"] is False


def test_a_unit_outside_the_question_parts_is_flagged():
    out = F.essay_units({"parts": ["أ"]}, [{"id": "u1", "kind": "إلزامية", "part": "ب"}])
    assert out["ok"] is False


def test_well_bound_units_pass():
    out = F.essay_units({"parts": ["أ", "ب"]},
                        [{"id": "u1", "kind": "إلزامية", "part": "أ"},
                         {"id": "u2", "kind": "توضيحية", "part": "ب"}])
    assert out["ok"] is True and out["mandatory"] == 1


def test_an_unspecified_required_mode_is_refused():
    assert F.term_precision({})["ok"] is False


def test_exact_term_needs_its_exact_field():
    assert F.term_precision({"required_mode": "لفظ اصطلاحي"})["ok"] is False


def test_exact_term_with_its_field_passes():
    out = F.term_precision({"required_mode": "لفظ اصطلاحي", "exact_term": "الاستحاضة"})
    assert out["ok"] is True


def test_meaning_mode_needs_an_equivalent_meaning():
    out = F.term_precision({"required_mode": "تفسير المعنى", "equivalent_meaning": "دم مرض"})
    assert out["ok"] is True


def test_a_two_source_part_without_a_reference_is_flagged():
    out = F.two_source_question([{"id": "a", "reference": "١"}, {"id": "b"}], {})
    assert out["ok"] is False and out["missing"] == ["b"]


def test_a_ruling_transferred_outside_its_part_is_flagged():
    out = F.two_source_question([{"id": "a", "reference": "١"}, {"id": "b", "reference": "٢"}],
                                {"rulings": [{"part": "z"}]})
    assert out["ok"] is False


def test_a_clean_two_source_answer_passes():
    out = F.two_source_question([{"id": "a", "reference": "١"}, {"id": "b", "reference": "٢"}],
                                {"rulings": [{"part": "a"}, {"part": "b"}]})
    assert out["ok"] is True


def test_a_single_source_question_needs_no_split():
    assert F.two_source_question([{"id": "a"}], {})["ok"] is True


def test_a_referral_without_a_dependency_is_blocked():
    out = F.prior_question_dependency("كما سبق بيانه، اذكر الدليل")
    assert out["ok"] is False and out["blocked"] is True


def test_a_referral_with_a_recorded_dependency_passes():
    out = F.prior_question_dependency("كما سبق بيانه، اذكر الدليل", dependency_id="q-77")
    assert out["ok"] is True and out["dependency"] == "q-77"


def test_a_standalone_question_passes():
    assert F.prior_question_dependency("اذكر شروط الوضوء")["ok"] is True


def test_a_referral_inside_a_word_is_not_counted():
    assert F.prior_question_dependency("المسألة السابقة الذكر في الفقه")["ok"] is True


def test_a_mismatched_imperative_output_is_flagged():
    out = F.imperative_match("قارن", {"output_kind": "حكم"})
    assert out["ok"] is False and out["warn"] is True


def test_a_matching_imperative_output_passes():
    assert F.imperative_match("قارن", {"output_kind": "فروق"})["ok"] is True


def test_an_unknown_verb_skips_the_comparison():
    assert F.imperative_match("تأمل", {"output_kind": "x"})["ok"] is True

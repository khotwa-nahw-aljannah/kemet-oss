from kemet_ext import english_translation as T


def test_reverse_translation_compares_meaning_and_lists_gaps():
    out = T.reverse_translation("ذهبت إلى المدرسة", "I went to school")
    assert out["list_semantic_gaps"] is True and out["rephrase_meaning_in_arabic"] is True


def test_reverse_translation_needs_both_sides():
    assert T.reverse_translation("نص", "")["ok"] is False


def test_a_missing_unit_is_detected():
    out = T.missing_meaning(["الطالب", "المجتهد", "نجح"], ["الطالب", "نجح"])
    assert out["missing"] == ["المجتهد"] and out["complete"] is False


def test_a_complete_translation_reports_no_missing_unit():
    out = T.missing_meaning(["أ", "ب"], ["أ", "ب"])
    assert out["complete"] is True and out["missing"] == []


def test_the_missing_check_needs_both_unit_lists():
    assert T.missing_meaning(["أ"], [])["ok"] is False


def test_an_added_meaning_is_unsupported():
    out = T.added_meaning(["ذهب", "إلى السوق"], ["went", "quickly", "to the market"])
    assert out["unsupported"] == ["went", "quickly", "to the market"][:3]


def test_an_addition_check_needs_both_sides():
    assert T.added_meaning([], ["x"])["ok"] is False


def test_literal_structures_are_flagged_with_a_natural_alternative():
    out = T.literal_translation(["ترتيب عربي"], "a natural phrasing")
    assert out["explain_structure_difference"] is True and out["natural"]


def test_literal_detection_needs_structures():
    assert T.literal_translation([])["ok"] is False


def test_the_role_mapping_is_asked_before_any_verdict():
    out = T.subject_object("أحمد", "الكتاب")
    assert out["ask_role_mapping"] is True and out["preserved"] is None


def test_subject_and_object_relations_can_be_preserved():
    out = T.subject_object("أحمد", "الكتاب", "أحمد", "الكتاب")
    assert out["preserved"] is True and out["swapped"] is False


def test_a_swapped_relation_is_caught():
    out = T.subject_object("أحمد", "الكتاب", "الكتاب", "أحمد")
    assert out["preserved"] is False and out["swapped"] is True


def test_relations_need_a_source_subject_and_object():
    assert T.subject_object("أحمد", "")["ok"] is False


def test_time_adverbials_record_whether_the_order_held():
    out = T.time_adverbials(["قبل", "بعد"], ["after", "before"])
    assert out["order_preserved"] is False and out["explain_difference"] is True


def test_time_review_needs_adverbials_on_both_sides():
    assert T.time_adverbials(["قبل"], [])["ok"] is False


def test_an_idiom_can_be_explained_or_matched():
    out = T.idiom("break the ice", "كسر الحرج", "مقابل")
    assert out["purpose"] == "مقابل" and out["equivalent"] == "كسر الحرج"


def test_an_unknown_idiom_purpose_is_refused():
    assert T.idiom("break the ice", purpose="ترجمة")["ok"] is False


def test_several_acceptable_variants_are_compared_in_meaning_and_style():
    out = T.acceptable_variants("الوقت من ذهب", ["Time is gold.", "Time is money."])
    assert out["compare_meaning_and_style"] is True and len(out["variants"]) == 2


def test_variants_need_at_least_two():
    assert T.acceptable_variants("جملة", ["واحد"])["ok"] is False


def test_the_translation_scale_is_declared_and_not_official():
    out = T.grade_translation(["أ", "ب", "ج"], 12)
    assert out["official_scheme"] is False and out["per_criterion"] == 4.0
    assert out["criteria"] == ("نقل المعنى", "اكتمال المعنى", "سلامة التركيب")


def test_a_bad_total_is_refused():
    assert T.grade_translation(["أ"], 0)["ok"] is False


def test_grading_needs_units():
    assert T.grade_translation([])["ok"] is False

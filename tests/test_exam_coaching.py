from kemet_ext import exam_coaching as E


def test_the_header_map_is_blocked_without_the_asset_bank():
    out = E.answer_sheet_header(asset_available=False)
    assert out["blocked"] is True and out["state"] == "blocked" and "الأصول" in out["reason"]


def test_a_complete_header_passes():
    out = E.answer_sheet_header(True, {"اسم المادة": "فقه", "الفرع": "شافعي",
                                       "المنطقة الأزهرية": "الدقهلية", "رقم الجلوس": "123"})
    assert out["ok"] is True


def test_a_missing_header_field_is_reported():
    out = E.answer_sheet_header(True, {"اسم المادة": "فقه"})
    assert out["ok"] is False and "رقم الجلوس" in out["missing"]


def test_a_single_branch_subject_is_not_composite():
    assert E.branch_split("فقه", [{"title": "العبادات"}])["ok"] is False


def test_a_composite_subject_lists_its_branches_in_order():
    out = E.branch_split("فقه", [{"title": "العبادات", "page": 3}, {"title": "المعاملات", "page": 40}])
    assert out["ok"] is True and out["plan"][1]["title"] == "المعاملات"


def test_lettered_subpoints_are_counted():
    out = E.subpoint_counter("اذكر: أ) الشروط ب) الأركان ج) النواقض")
    assert out["count"] == 3 and len(out["checklist"]) == 3


def test_a_single_demand_gets_a_one_item_checklist():
    out = E.subpoint_counter("ما حكم الوضوء؟")
    assert out["count"] == 1


def test_multiple_demand_verbs_make_a_checklist():
    out = E.subpoint_counter("اذكر الشروط وعلل الحكم")
    assert out["count"] == 2


def test_an_unrecorded_essay_standard_is_refused():
    assert E.essay_length({"demand": "علل"})["ok"] is False


def test_a_recorded_essay_standard_gives_a_length():
    out = E.essay_length({"demand": "علل"}, {"علل": 4})
    assert out["ok"] is True and out["lines"] == 4


def test_a_choice_header_is_detected():
    assert E.compulsory_or_optional("اختر سؤالين من الأسئلة التالية")["mode"] == "اختياري"


def test_a_compulsory_header_is_detected():
    assert E.compulsory_or_optional("أجب عن جميع الأسئلة")["mode"] == "إجباري"


def test_an_unclear_header_is_reported():
    assert E.compulsory_or_optional("تكلم عن الوضوء")["mode"] == "غير محدد"


def test_a_combined_paragraph_is_split_into_numbered_demands():
    out = E.split_combined("اذكر الشروط؛ علل الحكم")
    assert out["ok"] is True and len(out["demands"]) == 2


def test_a_single_demand_paragraph_is_not_split():
    assert E.split_combined("ما حكم الوضوء؟")["ok"] is False


def test_a_question_without_marks_is_refused():
    assert E.grade_distribution({})["ok"] is False


def test_marks_map_to_the_number_of_required_elements():
    out = E.grade_distribution({"marks": 4}, {4: 3})
    assert out["ok"] is True and out["elements"] == 3


def test_missing_rules_for_the_marks_are_refused():
    assert E.grade_distribution({"marks": 4}, {5: 3})["ok"] is False


def test_a_non_reasoning_question_needs_no_causes():
    assert E.multi_cause("ما حكم الوضوء؟")["causes"] == 0


def test_an_explicit_cause_count_is_used():
    assert E.multi_cause("علل ذاكرًا 3 أسباب")["causes"] == 3


def test_a_plain_why_question_needs_one_cause():
    assert E.multi_cause("لماذا يجب الوضوء؟")["causes"] == 1


def test_an_answer_over_the_space_is_flagged():
    out = E.answer_space({"words_limit": 5, "draft": "كلمة " * 9})
    assert out["ok"] is False and out["words"] == 9


def test_an_answer_inside_the_space_passes():
    assert E.answer_space({"words_limit": 20, "draft": "كلمة كلمة"})["ok"] is True


def test_a_missing_space_limit_is_refused():
    assert E.answer_space({})["ok"] is False


def test_a_missing_sharia_element_is_reported():
    out = E.completeness({"elements": ["الحكم"]})
    assert out["ok"] is False and "الدليل" in out["missing"]


def test_a_complete_sharia_answer_passes():
    out = E.completeness({"elements": list(E.SHARIA_ELEMENTS)})
    assert out["ok"] is True


def test_conflicting_answers_keep_the_curriculum_one():
    out = E.conflicting_answers([{"text": "جائز", "from_curriculum": True},
                                 {"text": "ممنوع"}])
    assert out["ok"] is True and out["keep"] == "جائز"


def test_conflicting_answers_without_grounding_raise_a_warning():
    out = E.conflicting_answers([{"text": "جائز"}, {"text": "ممنوع"}])
    assert out["ok"] is False and out["warn"] is True


def test_identical_answers_do_not_conflict():
    assert E.conflicting_answers([{"text": "جائز"}, {"text": "جائز"}])["ok"] is True


def test_extraction_returns_the_word_and_its_position():
    out = E.extract_from_text({"wanted": "النية"}, "شروط الوضوء النية والوقت")
    assert out["ok"] is True and out["position"] == 12


def test_extraction_of_a_word_not_in_the_text_is_refused():
    assert E.extract_from_text({"wanted": "النية"}, "الوقت والطهارة")["ok"] is False


def test_extraction_without_a_target_word_is_refused():
    assert E.extract_from_text({}, "نص")["ok"] is False

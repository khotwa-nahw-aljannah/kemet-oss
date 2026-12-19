from kemet_ext import last_hour as H


def test_the_concept_map_links_each_idea_to_its_rule():
    out = H.concept_map("الباب الأول", [{"idea": "المرفوعات", "link": "الفاعل مرفوع"}])
    assert out["plain_text_map"] is True and out["read_once_before_quiz"] is True


def test_the_concept_map_needs_nodes():
    assert H.concept_map("باب", [])["ok"] is False


def test_trap_points_are_listed_for_every_question():
    out = H.trap_points(["استثناء إن", "الفرق بين إلا وغير"])
    assert out["check_each_question"] is True and len(out["traps"]) == 2


def test_trap_points_need_content():
    assert H.trap_points([])["ok"] is False


def test_grammar_cases_flag_the_missing_example():
    out = H.grammar_core([{"case": "الفاعل", "example": "نجح الطالب"},
                          {"case": "المفعول"}])
    assert out["missing_example"] == ["المفعول"] and out["skip_rare"] is True


def test_grammar_review_needs_cases():
    assert H.grammar_core([])["ok"] is False


def test_the_closing_plan_has_steps_and_calm_breathing():
    out = H.closing_plan(10)
    assert out["minutes_before"] == 10 and out["calm_breathing"] is True
    assert len(out["steps"]) == 3


def test_a_negative_closing_window_is_refused():
    assert H.closing_plan(-5)["ok"] is False


def test_model_answers_keep_the_idea_and_evidence_order():
    out = H.model_answers(["سؤال مقالي"])
    assert out["show_idea_and_evidence_order"] is True


def test_model_answers_need_questions():
    assert H.model_answers([])["ok"] is False


def test_recall_by_titles_hides_the_details():
    out = H.recall_by_titles(["العنوان الأول", "العنوان الثاني"])
    assert out["no_details"] is True and out["then_quick_correction"] is True


def test_conditions_are_a_checklist_before_the_exam():
    out = H.conditions_list(["البلوغ", "القدرة"])
    assert out["checklist"] is True and out["read_before_exam"] is True


def test_the_tools_card_needs_exactly_four_points():
    out = H.tools_card(["اقرأ السؤال", "حدد المطلوب", "اكتب", "راجع"])
    assert out["keep_in_mind"] is True


def test_three_points_are_not_a_tools_card():
    out = H.tools_card(["أ", "ب", "ج"])
    assert out["ok"] is False and out["count"] == 3


def test_quick_correction_needs_three_questions_and_three_answers():
    out = H.quick_correction(["١", "٢", "٣"], ["أ", "ب", "ج"])
    assert out["instant_feedback"] is True
    assert out["show_missing_for_full_mark"] is True


def test_missing_answers_are_refused():
    out = H.quick_correction(["١", "٢", "٣"], ["أ"])
    assert out["ok"] is False and out["answers"] == 1


def test_a_two_minute_card_holds_one_rule_with_an_example():
    out = H.two_minute_card("الفرق بين الحال والتمييز", "مثال")
    assert out["minutes"] == 2 and out["self_test_without_looking"] is True


def test_a_two_minute_card_needs_a_concept():
    assert H.two_minute_card("")["ok"] is False


def test_quick_dictation_needs_three_items():
    out = H.quick_dictation(["كلمة١", "كلمة٢", "كلمة٣"])
    assert out["instant_short_correction"] is True and len(out["targets"]) == 3


def test_two_dictation_items_are_refused():
    out = H.quick_dictation(["أ", "ب"])
    assert out["ok"] is False and out["count"] == 2


def test_the_fast_comparison_needs_three_points():
    out = H.fast_compare("حكم أ", "حكم ب", ["فرق١", "فرق٢", "فرق٣"])
    assert out["fix_main_difference"] is True and out["within_break"] is True


def test_a_comparison_with_two_points_is_refused():
    out = H.fast_compare("أ", "ب", ["١", "٢"])
    assert out["ok"] is False


def test_a_law_check_reports_correctness():
    out = H.law_check("ق = ك × ت", True, "صحيحة")
    assert out["correct"] is True and out["instant"] is True


def test_a_law_check_needs_the_statement():
    assert H.law_check("")["ok"] is False


def test_a_why_question_allows_two_lines_and_a_hint():
    out = H.why_question("علل: رفع الفاعل", "تذكر علامة الإعراب")
    assert out["lines"] == 2 and out["compare_with_accepted_reason"] is True


def test_a_why_question_needs_the_question():
    assert H.why_question("")["ok"] is False


def test_a_worked_example_goes_from_givens_to_result():
    out = H.worked_example("مسألة", ["المعطيات", "القانون", "النتيجة"])
    assert out["from_givens_to_result"] is True


def test_a_worked_example_needs_two_steps():
    assert H.worked_example("مسألة", ["خطوة"])["ok"] is False


def test_a_teacher_question_is_formatted_and_kept():
    out = H.teacher_question("الفرق بين الحال والتمييز", "ما الفرق بين الحال والتمييز؟")
    assert out["specific"] is True and out["keep_for_class"] is True


def test_a_teacher_question_needs_the_confusing_idea():
    assert H.teacher_question("")["ok"] is False


def test_extracting_a_ruling_needs_text_and_question():
    out = H.extract_ruling("نص قصير", "ما الحكم؟")
    assert out["lines"] == 2 and out["quick_evaluation"] is True


def test_extraction_without_a_question_is_refused():
    assert H.extract_ruling("نص", "")["ok"] is False


def test_the_break_reminder_leaves_time_to_move():
    out = H.break_reminder(15, 5)
    assert out["remind_before"] == 5 and out["leave_on_time"] is True


def test_a_reminder_longer_than_the_break_is_refused():
    assert H.break_reminder(5, 10)["ok"] is False


def test_a_complex_sentence_is_split_into_parts():
    out = H.simplify_sentence("جملة معقدة", ["جزء أول", "جزء ثانٍ"])
    assert out["explain_relations"] is True


def test_simplifying_needs_two_parts():
    assert H.simplify_sentence("جملة", ["جزء"])["ok"] is False


def test_details_are_deferred_to_a_longer_session():
    out = H.defer_details("الفكرة الأساسية", ["مثال إضافي"])
    assert out["core_only"] is True and out["later_session"] is True


def test_deferring_needs_the_core_idea():
    assert H.defer_details("")["ok"] is False


def test_true_false_needs_exactly_five_statements():
    out = H.true_false_set(["١", "٢", "٣", "٤", "٥"])
    assert out["answer_word"] is True and out["short_reason"] is True


def test_four_true_false_statements_are_refused():
    out = H.true_false_set(["١", "٢", "٣", "٤"])
    assert out["ok"] is False and out["count"] == 4


def test_the_understanding_check_comes_before_homework():
    out = H.understanding_check("القاعدة", "فهمي في سطرين")
    assert out["before_homework"] is True and out["lines"] == 2


def test_the_understanding_check_needs_the_rule():
    assert H.understanding_check("")["ok"] is False

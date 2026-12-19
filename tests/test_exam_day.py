from kemet_ext import exam_day as E

BANK = [{"correct": "الوضوء شرط لصحة الصلاة"}] 


def test_a_matching_statement_is_true():
    assert E.detect_fallacy("الوضوء شرط لصحة الصلاة", BANK)["false"] is False


def test_a_changed_word_makes_the_statement_false_and_is_named():
    out = E.detect_fallacy("الوضوء سنة لصحة الصلاة", BANK)
    assert out["false"] is True and out["diff"][0]["right"] == "شرط"


def test_a_statement_far_from_the_curriculum_is_not_judged():
    out = E.detect_fallacy("الشمس تشرق من الغرب كل يوم", BANK)
    assert out["ok"] is False and out["blocked"] is True


def test_an_empty_bank_blocks_the_check():
    assert E.detect_fallacy("أي عبارة", [])["blocked"] is True


def test_an_empty_statement_is_refused():
    assert E.detect_fallacy("", BANK)["ok"] is False


def test_time_is_split_by_question_weight():
    out = E.time_per_question(60, [{"n": 1, "weight": 1}, {"n": 2, "weight": 3}])
    assert out["plan"][0]["minutes"] == 15.0 and out["plan"][1]["minutes"] == 45.0


def test_checkpoints_exist():
    out = E.time_per_question(60, [{"n": 1, "weight": 1}])
    assert [c["at_percent"] for c in out["checkpoints"]] == [25, 50, 75]


def test_no_weighted_questions_fails():
    assert E.time_per_question(60, [])["ok"] is False


def test_zero_total_time_fails():
    assert E.time_per_question(0, [{"n": 1, "weight": 1}])["ok"] is False


def test_overrunning_the_plan_raises_a_warning():
    plan = E.time_per_question(60, [{"n": 1, "weight": 1}, {"n": 2, "weight": 1}])["plan"]
    out = E.overdue(plan, {"1": 30}, 45)
    assert out["alert"] is True and out["over"] == 15.0


def test_staying_inside_the_plan_is_quiet():
    plan = E.time_per_question(60, [{"n": 1, "weight": 1}, {"n": 2, "weight": 1}])["plan"]
    assert E.overdue(plan, {"1": 30}, 20)["alert"] is False


def test_overdue_without_a_plan_fails():
    assert E.overdue([], {}, 10)["ok"] is False


def test_priority_puts_the_biggest_impact_first():
    out = E.priority_list([{"name": "نحو", "weight": 50, "mastery": 40},
                           {"name": "فقه", "weight": 50, "mastery": 90}], 3)
    assert out["order"][0] == "نحو"


def test_the_plan_is_spread_over_the_days():
    out = E.priority_list([{"name": "أ", "weight": 1, "mastery": 0},
                           {"name": "ب", "weight": 1, "mastery": 0},
                           {"name": "ج", "weight": 1, "mastery": 0}], 2)
    assert {p["day"] for p in out["plan"]} == {1, 2}


def test_priority_without_tasks_fails():
    assert E.priority_list([], 3)["ok"] is False


def test_a_low_result_gets_two_concrete_steps():
    out = E.low_result_reply(45, ["الباب التاني", "الإعراب", "التجويد"])
    assert out["ok"] is True and out["today"] == ["الباب التاني", "الإعراب"]


def test_a_low_result_without_points_cannot_plan():
    assert E.low_result_reply(45, [])["ok"] is False


def test_the_kit_lists_the_essentials():
    items = E.kit_checklist()["items"]
    assert any("أقلام" in i for i in items) and any("المستند" in i for i in items)


def test_a_missing_kit_item_is_named():
    out = E.kit_ready(["أقلام حبر احتياطية"])
    assert out["ok"] is False and any("المستند" in m for m in out["missing"])


def test_a_full_kit_passes():
    assert E.kit_ready(list(E.KIT_ITEMS))["ok"] is True


def test_the_leaving_time_is_computed_from_the_exam_time():
    out = E.arrival_plan("09:00", 30, 30)
    assert out["leave_home"] == "08:00" and out["arrive_by"] == "08:30"


def test_a_bad_time_format_is_refused():
    assert E.arrival_plan("9 صباحًا", 30)["ok"] is False


def test_an_impossible_time_is_refused():
    assert E.arrival_plan("25:00", 30)["ok"] is False


def test_the_first_five_minutes_are_four_steps():
    assert len(E.first_five_plan()["steps"]) == 4


def test_a_missed_first_five_step_is_named():
    out = E.first_five_check([E.FIRST_FIVE[0]])
    assert out["ok"] is False and len(out["missing"]) == 3


def test_all_first_five_steps_pass():
    assert E.first_five_check(list(E.FIRST_FIVE))["ok"] is True


def test_the_review_margin_is_carved_out_of_the_exam():
    out = E.time_plan(120, 15)
    assert out["solve_min"] == 105 and out["review_min"] == 15


def test_a_zero_review_margin_is_refused():
    assert E.time_plan(120, 0)["ok"] is False


def test_a_review_bigger_than_the_exam_is_refused():
    assert E.time_plan(30, 40)["ok"] is False


def test_too_little_review_in_a_long_exam_is_refused():
    assert E.time_plan(90, 3)["ok"] is False


def test_the_form_error_protocol_starts_with_not_tearing_the_paper():
    assert E.form_error_protocol()["steps"][0].startswith("لا تشطب")


def test_the_calm_plan_has_two_steps():
    assert len(E.calm_down_plan()["steps"]) == 2


def test_the_ambiguous_question_protocol_moves_on():
    assert any("انتقل" in s for s in E.ambiguous_question_protocol()["steps"])


def test_the_after_exam_protocol_forbids_comparing():
    assert "ما تقارنش" in E.after_exam_protocol()["steps"][0]


def test_closing_a_subject_with_a_next_one_names_both():
    out = E.close_previous_subject("فقه", "نحو")
    assert out["ok"] is True and any("نحو" in s for s in out["steps"])


def test_closing_without_a_subject_fails():
    assert E.close_previous_subject("")["ok"] is False


def test_the_sleep_plan_keeps_seven_hours():
    out = E.sleep_plan("09:00", 120, 7)
    assert out["wake"] == "07:00" and out["sleep_by"] == "00:00"
    assert out["stop_studying"] == "23:30"


def test_a_bad_sleep_time_is_refused():
    assert E.sleep_plan("bad")["ok"] is False


def test_deferred_questions_start_with_the_longest_first():
    out = E.deferred_plan([{"q": 5, "reason": "صعب"}, {"q": 2, "reason": "طويل"}])
    assert out["order"][0]["q"] == 2


def test_an_unknown_defer_reason_is_refused():
    assert E.deferred_plan([{"q": 1, "reason": "زهقت"}])["ok"] is False


def test_no_deferred_questions_fails():
    assert E.deferred_plan([])["ok"] is False


def test_a_real_error_allows_changing_the_answer():
    assert E.answer_change_verdict("اكتشفت خطأ صريح في المعلومة")["allowed"] is True


def test_hesitation_does_not_allow_changing():
    out = E.answer_change_verdict("حاسس إني ترددت")
    assert out["allowed"] is False and "ما تغيّرش" in out["verdict"]


def test_no_reason_keeps_the_first_answer():
    assert E.answer_change_verdict("")["allowed"] is False


def test_recall_uses_the_lesson_elements():
    out = E.recall_fallback("الوضوء", ["الفرائض", "السنن"])
    assert out["ok"] is True and len(out["steps"]) == 3


def test_recall_without_elements_fails():
    assert E.recall_fallback("الوضوء", [])["ok"] is False


def test_an_empty_answer_is_flagged_in_the_marker_review():
    out = E.marker_eye_check([{"q": 1, "answer": "", "required": ["الحكم"]}])
    assert out["ok"] is False and out["issues"][0]["issue"] == "فاضي"


def test_a_missing_required_element_is_flagged():
    out = E.marker_eye_check([{"q": 2, "answer": "الحكم كذا", "required": ["الحكم", "الدليل"]}])
    assert out["ok"] is False and "الدليل" in out["issues"][0]["issue"]


def test_a_complete_answer_passes_the_marker_review():
    out = E.marker_eye_check([{"q": 3, "answer": "الحكم والدليل", "required": ["الحكم", "الدليل"]}])
    assert out["ok"] is True


def test_no_answers_to_review_fails():
    assert E.marker_eye_check([])["ok"] is False


def test_a_long_question_within_its_share_is_started():
    assert E.long_question_decision(8, 60, 6)["decision"] == "ابدأ"


def test_a_long_question_over_its_share_is_deferred():
    out = E.long_question_decision(30, 20, 6)
    assert out["decision"] == "خطوتين أو أجّل" and len(out["steps"]) == 2


def test_no_remaining_time_is_refused():
    assert E.long_question_decision(10, 0, 3)["ok"] is False


def test_a_hard_first_question_says_do_not_stop():
    assert "متوقفش" in E.hard_first_question()["verdict"]


def test_a_missing_question_number_is_caught():
    out = E.number_audit(["1", "2", "3"], ["1", "3"])
    assert out["ok"] is False and out["missing"] == ["2"]


def test_all_numbers_answered_passes():
    assert E.number_audit(["1", "2"], ["1", "2"])["ok"] is True


def test_an_empty_required_list_fails():
    assert E.number_audit([], ["1"])["ok"] is False


def test_the_top_careless_errors_are_three():
    hist = [{"error": "نسيان الوحدة"}, {"error": "نسيان الوحدة"},
            {"error": "خطأ ترقيم"}, {"error": "شطب"}]
    out = E.careless_errors_top(hist)
    assert out["top"][0] == {"error": "نسيان الوحدة", "count": 2} and len(out["top"]) == 3


def test_no_careless_history_fails():
    assert E.careless_errors_top([])["ok"] is False


def test_revision_pack_keeps_one_focused_summary():
    out = E.revision_pack(["تعريف", "شروط", "مثال", "تفصيل زيادة"],
                          extra_materials=["كتاب المادة", "ملزمة ٢٠ صفحة"])
    assert out["ok"] is True
    assert out["carry"] == ["تعريف", "شروط", "مثال"]
    assert "تفصيل زيادة" in out["leave_home"]
    assert "كتاب المادة" in out["leave_home"]


def test_revision_pack_without_points_asks_for_them():
    assert E.revision_pack([])["ok"] is False


def test_revision_pack_short_list_carries_everything():
    out = E.revision_pack(["نقطة"], [])
    assert out["carry"] == ["نقطة"] and out["leave_home"] == []

from kemet_ext import tutor_boundaries as B


def test_teacher_instructions_are_labelled_as_such():
    out = B.label_source("المدرس", "سلم الواجب الخميس")
    assert out["label"] == "تعليمات المدرس" and out["changes_requirement"] is True


def test_the_agents_suggestion_is_labelled_as_a_suggestion():
    out = B.label_source("كيميت", "راجع الوحدة الأولى")
    assert out["label"] == "اقتراح إضافي من كيميت" and out["changes_requirement"] is False


def test_an_unknown_source_is_refused():
    assert B.label_source("الكتاب", "نص")["ok"] is False


def test_a_label_needs_its_text():
    assert B.label_source("المدرس", "")["ok"] is False


def test_claiming_the_teachers_view_without_text_is_refused():
    out = B.no_teacher_impersonation("قال المدرس إن الواجب اختياري")
    assert out["ok"] is False and out["phrases"]


def test_a_neutral_suggestion_does_not_impersonate_the_teacher():
    out = B.no_teacher_impersonation("اقتراح للمراجعة: راجع الوحدة الأولى")
    assert out["impersonates_teacher"] is False


def test_the_impersonation_check_needs_text():
    assert B.no_teacher_impersonation("")["ok"] is False


def test_the_suggestion_gets_its_own_section():
    out = B.suggestion_section("راجع الدرس", "حل تمارين ٤")
    assert out["section_title"] == "اقتراح إضافي من كيميت"
    assert out["original_modified"] is False


def test_a_suggestion_section_needs_the_original_task():
    assert B.suggestion_section("اقتراح", "")["ok"] is False


def test_the_original_task_is_preserved_untouched():
    out = B.preserve_task("احفظ ص ٤-٦", "١) ص ٤  ٢) ص ٥-٦")
    assert out["original"] == "احفظ ص ٤-٦" and out["original_untouched"] is True


def test_the_organised_version_can_be_compared():
    out = B.preserve_task("نص", "منظم")
    assert out["comparable"] is True


def test_a_task_needs_its_original_text():
    assert B.preserve_task("")["ok"] is False


def test_a_submission_homework_is_reviewed_not_solved():
    out = B.homework_policy(is_submission=True, wants_learning=False)
    assert out["full_solution"] is False and "مراجعة" in out["mode"]


def test_a_learning_request_gets_a_labelled_full_solution():
    out = B.homework_policy(is_submission=False, wants_learning=True)
    assert out["full_solution"] is True and "وليس تسليمًا" in out["label"]


def test_a_plain_explanation_has_no_full_solution():
    out = B.homework_policy(is_submission=False, wants_learning=False)
    assert out["full_solution"] is False and out["label"] is None


def test_the_teachers_help_policy_is_shown_before_use():
    out = B.help_instructions("غير مسموح", "ممنوع استخدام أدوات")
    assert out["show_before_use"] is True and out["allow_tools"] is False


def test_an_allowed_policy_permits_tools():
    assert B.help_instructions("مسموح")["allow_tools"] is True


def test_an_unknown_help_policy_is_refused():
    assert B.help_instructions("يمكن")["ok"] is False


def test_reviewing_keeps_the_students_own_text():
    out = B.review_without_rewriting("إجابتي", [{"change": "الأدق: ركن", "reason": "الوضوء ركن"}])
    assert out["rewrote_student_text"] is False and out["suggestions"]


def test_a_suggestion_needs_its_reason():
    out = B.review_without_rewriting("إجابتي", [{"change": "تعديل"}])
    assert out["suggestions"] == []


def test_review_needs_the_students_answer():
    assert B.review_without_rewriting("")["ok"] is False


def test_a_scientific_question_is_explained_by_the_assistant():
    out = B.classify_question("سؤال علمي", "ما شروط الوضوء؟")
    assert out["for_human"] is False


def test_a_question_about_the_teachers_decision_goes_to_the_teacher():
    out = B.classify_question("سؤال عن قرار المدرس", "الواجب إلزامي ولا اختياري؟")
    assert out["for_human"] is True


def test_an_unknown_question_kind_is_refused():
    assert B.classify_question("سؤال عام", "نص")["ok"] is False


def test_the_cycle_report_separates_completed_missing_and_pending():
    out = B.cycle_report("أكتوبر", {"completed": ["٣ حصص"], "missing": ["ملزمة ٢"],
                                    "awaiting_teacher": ["توضيح الواجب"]})
    assert out["completed"] == ["٣ حصص"] and out["missing"] == ["ملزمة ٢"]
    assert out["awaiting_teacher"] == ["توضيح الواجب"]


def test_the_cycle_report_does_not_judge_the_teaching():
    assert B.cycle_report("أكتوبر", {})["judges_teaching_quality"] is False


def test_the_cycle_report_needs_its_period():
    assert B.cycle_report("", {})["ok"] is False

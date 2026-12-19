from kemet_ext import azhari_paper as A


def test_an_optional_question_is_suggested_from_its_wording():
    out = A.mandatory_or_optional("اختر اثنين مما يلي")
    assert out["suggested"] == "اختياري" and out["read_header_first"] is True


def test_a_plain_question_is_suggested_as_mandatory():
    out = A.mandatory_or_optional("عرّف الاستصحاب")
    assert out["suggested"] == "إجباري"


def test_an_explicit_mode_is_recorded():
    out = A.mandatory_or_optional("سؤال", "إجباري")
    assert out["mode"] == "إجباري"


def test_an_unknown_mode_is_refused():
    assert A.mandatory_or_optional("سؤال", "مختلط")["ok"] is False


def test_the_student_term_is_compared_to_the_curriculum_term():
    out = A.term_consistency("الاستحسان", "الاستصحاب")
    assert out["matches"] is False and out["warn_synonym"] is True


def test_without_a_curriculum_term_the_comparison_is_asked_for():
    out = A.term_consistency("الاستصحاب")
    assert out["ask_curriculum_term"] is True


def test_a_two_part_question_is_split_and_both_parts_checked():
    out = A.two_part_question("سؤال مركب", ["الشق الأول", "الشق الثاني"])
    assert out["check_both_present"] is True and len(out["parts"]) == 2


def test_a_two_part_question_needs_two_parts():
    out = A.two_part_question("سؤال", ["شق واحد"])
    assert out["ok"] is False and out["count"] == 1


def test_a_wrong_statement_needs_its_fix():
    out = A.true_false_with_fix("خطأ")
    assert out["verdict_first"] is True and out["fix_needed"] is True


def test_a_correct_statement_needs_no_fix():
    out = A.true_false_with_fix("صح")
    assert out["fix_needed"] is False


def test_an_invalid_verdict_is_refused():
    assert A.true_false_with_fix("ربما")["ok"] is False


def test_tajweed_positions_need_all_three_aspects():
    out = A.tajweed_application("آية", [{"word": "من", "rule": "إخفاء"},
                                        {"word": "قال", "rule": "مد", "letter": "ا", "reason": "لازم"}])
    assert out["incomplete"] == ["من"] and out["aspects"] == ["الحكم", "الحرف", "السبب"]


def test_tajweed_application_needs_positions():
    assert A.tajweed_application("آية", [])["ok"] is False


def test_sub_header_drill_builds_template_and_items():
    out = A.answer_header_drill([{"number": "الأول", "branch": "أ"}, "ما حكم كذا؟"])
    assert out["ok"] is True
    assert out["drill"][0]["header"] == "السؤال الأول - أ:"
    assert out["drill"][1]["header"] == "السؤال الثاني - أ:"


def test_sub_header_drill_flags_answer_without_header():
    out = A.answer_header_drill(["سؤال"], answers=["الحكم كذا"])
    assert out["ok"] is False and "عنوان" in out["verdict"]
    assert out["drill"][0]["started_with_header"] is False


def test_sub_header_drill_accepts_headed_answer():
    out = A.answer_header_drill(["سؤال"], answers=["السؤال الأول - أ: الحكم كذا"])
    assert out["ok"] is True


def test_sub_header_drill_demands_questions():
    assert A.answer_header_drill([])["ok"] is False
    assert A.answer_header_drill(["س"], answers=[])["ok"] is False

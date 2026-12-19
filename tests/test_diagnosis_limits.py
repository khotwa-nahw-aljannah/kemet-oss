from kemet_ext import diagnosis_limits as D


def test_a_small_sample_is_not_enough_to_judge():
    out = D.can_judge(4)
    assert out["enough"] is False and out["statement"] == D.INSUFFICIENT


def test_a_sufficient_sample_allows_a_judgement():
    out = D.can_judge(25)
    assert out["enough"] is True and out["statement"] is None


def test_an_invalid_sample_is_refused():
    assert D.can_judge("كتير")["ok"] is False


def test_a_complete_answer_can_be_diagnosed():
    out = D.answer_completeness("الحكم: ركن، الدليل: حديث", ["الحكم", "الدليل"])
    assert out["complete"] is True and out["judge"] is True


def test_an_incomplete_answer_is_not_diagnosed_yet():
    out = D.answer_completeness("الحكم: ركن", ["الحكم", "الدليل"])
    assert out["judge"] is False and out["missing"] == ["الدليل"]


def test_completeness_needs_required_parts():
    assert D.answer_completeness("إجابة", [])["ok"] is False


def test_an_unclear_image_needs_a_reshoot():
    out = D.image_clarity(False, ["النص مقطوع"])
    assert out["judge"] is False and out["reshoot"] is True


def test_a_clear_image_can_be_judged():
    assert D.image_clarity(True)["judge"] is True


def test_missing_question_text_blocks_evaluation():
    out = D.context_complete("", ["معطى"])
    assert out["complete"] is False and "نص السؤال" in out["missing"]


def test_a_complete_context_allows_evaluation():
    assert D.context_complete("نص السؤال", ["معطى"])["complete"] is True


def test_an_external_factor_is_noted_but_not_counted():
    out = D.external_factor("كنت تعبان وقليل النوم")
    assert out["counts_in_record"] is False and out["recognised"]


def test_the_external_factor_notice_is_explicit():
    assert "ظروفك اليومية" in D.external_factor()["notice"]


def test_a_correct_but_incomplete_answer_is_flagged():
    out = D.right_but_incomplete(True, False)
    assert out["kind"] == "صحيح لكن ناقص" and out["partial_credit_hint"] is True


def test_a_fully_correct_answer_needs_no_flag():
    assert D.right_but_incomplete(True, True)["kind"] == "إجابة مستوفية"


def test_a_wrong_statement_is_an_error():
    assert D.right_but_incomplete(False, False)["kind"] == "خطأ"


def test_a_not_yet_studied_topic_is_not_a_failure():
    out = D.error_cause(studied_before=False, reasoning_error=False)
    assert out["cause"] == "نقص معلومة" and out["treat_as_failure"] is False


def test_a_reasoning_error_is_named():
    out = D.error_cause(studied_before=True, reasoning_error=True)
    assert out["cause"] == "سوء استنتاج" and out["treat_as_new_lesson"] is False


def test_a_simple_error_can_have_the_same_result_as_ignorance():
    out = D.simple_error_effect(knows_idea=True, error_kind="نقص معلومة")
    assert out["same_result_as_ignorance"] is True and out["fix_the_cause"] is True


def test_knowing_the_idea_with_a_reasoning_error_still_needs_fixing():
    out = D.simple_error_effect(knows_idea=True, error_kind="سوء استنتاج")
    assert out["same_result_as_ignorance"] is False


def test_an_unknown_error_cause_is_refused():
    assert D.simple_error_effect(True, "تسرع")["ok"] is False


def test_the_bot_states_what_it_sees_and_what_it_cannot():
    out = D.bot_limits()
    assert "سجل إجاباتك" in out["inside"] and "ظروفك اليومية" in out["outside"]
    assert out["explicit"] is True


def test_insufficient_evidence_is_declared_plainly():
    out = D.insufficiency_notice(2)
    assert out["insufficient"] is True and out["guess"] is False


def test_enough_evidence_needs_no_declaration():
    out = D.insufficiency_notice(8)
    assert out["insufficient"] is False and out["statement"] is None


def test_an_invalid_threshold_is_refused():
    assert D.insufficiency_notice(3, 0)["ok"] is False

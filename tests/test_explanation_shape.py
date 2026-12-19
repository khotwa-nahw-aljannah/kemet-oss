from kemet_ext import explanation_shape as X


def test_the_near_meaning_comes_before_the_curriculum_phrase():
    out = X.near_meaning_then_curriculum("حاجة لازم تكون موجودة", "ما يتوقف عليه وجود الشيء")
    assert out["order"] == ["المعنى القريب", "العبارة المنهجية"]


def test_near_meaning_needs_the_curriculum_phrase():
    assert X.near_meaning_then_curriculum("معنى", "")["ok"] is False


def test_two_similar_words_are_separated_by_two_short_examples():
    out = X.confusable_pair("الفرض", "الواجب", "الفرض يأثم تاركه", "الواجب لا يأثم تاركه")
    assert out["pair"] == ["الفرض", "الواجب"] and len(out["examples"]) == 2


def test_identical_words_need_no_separation():
    assert X.confusable_pair("الفرض", "الفرض", "أ", "ب")["ok"] is False


def test_separating_two_words_needs_both_examples():
    assert X.confusable_pair("الفرض", "الواجب", "أ", "")["ok"] is False


def test_a_relation_is_explained_as_cause_and_result():
    out = X.cause_result("نزول الحدث", "يؤدي إلى", "بطلان الطهارة")
    assert "يؤدي إلى" in out["text"]


def test_cause_and_result_needs_its_result():
    assert X.cause_result("سبب", "يؤدي إلى", "")["ok"] is False


def test_the_common_trap_is_flagged_before_the_practice_question():
    out = X.common_trap("الخلط بين الركن والشرط", "الركن لا يسقط والشرط يسقط بالنسيان")
    assert out["position"] == "قبل السؤال التدريبي" and out["text"].startswith("خد بالك")


def test_the_trap_needs_its_line():
    assert X.common_trap("فخ", "")["ok"] is False


def test_a_general_meaning_is_enough_for_one_kind_of_question():
    out = X.general_or_exact("معنى عام")
    assert out["exact_text_required"] is False


def test_exact_wording_is_required_for_another_kind():
    out = X.general_or_exact("نص دقيق")
    assert out["exact_text_required"] is True and "القيد" in out["guidance"]


def test_an_unknown_required_kind_is_refused():
    assert X.general_or_exact("حفظ كامل")["ok"] is False


def test_first_study_uses_a_gradual_explanation():
    out = X.study_mode("مذاكرة أولى")
    assert "مثال" in out["focus"] and out["mode"] == "مذاكرة أولى"


def test_final_revision_switches_to_focused_points():
    out = X.study_mode("مراجعة نهائية")
    assert "أسئلة متوقعة" in out["focus"] and "نقاط" in out["focus"]


def test_an_unknown_study_mode_is_refused():
    assert X.study_mode("قراءة سريعة")["ok"] is False


def test_a_direct_answer_sits_in_the_first_two_lines():
    out = X.direct_then_detail("الوضوء شرط. من غيره لا تصح الصلاة.")
    assert out["direct"] and out["collapsible_detail"] is False


def test_a_direct_answer_longer_than_two_lines_is_refused():
    out = X.direct_then_detail("أولًا كذا. ثانيًا كذا. ثالثًا كذا.")
    assert out["ok"] is False


def test_the_detail_is_optional_underneath():
    out = X.direct_then_detail("الجواب المباشر", "تفصيل طويل")
    assert out["collapsible_detail"] is True and "تفصيل:" in out["text"]


def test_a_direct_answer_needs_text():
    assert X.direct_then_detail("")["ok"] is False


def test_before_and_after_are_shown_in_two_short_lines():
    out = X.before_after("الكلمة مرفوعة", "الكلمة منصوبة")
    assert out["text"].startswith("قبل:") and "بعد:" in out["text"]


def test_an_unchanged_state_needs_no_comparison():
    assert X.before_after("حالة", "حالة")["ok"] is False


def test_comparison_needs_both_states():
    assert X.before_after("قبل", "")["ok"] is False


def test_many_clarifying_questions_lower_the_language():
    out = X.simplify_if_many(4)
    assert out["simplify"] is True and out["use_shorter_examples"] is True


def test_one_clarifying_question_does_not_lower_the_language():
    out = X.simplify_if_many(1)
    assert out["simplify"] is False


def test_an_invalid_question_count_is_refused():
    assert X.simplify_if_many("كتير")["ok"] is False


def test_an_idea_can_be_phrased_for_solving_and_for_understanding():
    out = X.solve_or_understand("الشرط", ["حدد الشرط", "اختبر وجوده"], "الشرط ما يتوقف عليه الوجود")
    assert out["styles"] == ["مباشر للحل", "فهم عميق"]


def test_the_solving_phrasing_needs_its_steps():
    assert X.solve_or_understand("الشرط", [], "فهم")["ok"] is False


def test_the_deep_phrasing_is_required():
    assert X.solve_or_understand("الشرط", ["خطوة"], "")["ok"] is False

from kemet_ext import explain_more as E


def test_a_clarify_request_is_detected_in_its_common_forms():
    assert E.detect_clarify_request("وضّح أكتر")["clarify"] is True


def test_a_colloquial_clarify_request_is_detected():
    assert E.detect_clarify_request("مش فاهم الجزء ده")["clarify"] is True


def test_an_ordinary_question_is_not_a_clarify_request():
    assert E.detect_clarify_request("اذكر شروط الصلاة")["clarify"] is False


def test_clarify_detection_needs_a_message():
    assert E.detect_clarify_request("")["ok"] is False


def test_an_idea_is_given_once_directly_and_once_as_an_analogy():
    out = E.dual_style("الشرط", "لا يصح العمل بدونه", "زي المفتاح للباب")
    assert out["styles"] == ["مباشر", "تشبيهي"]


def test_dual_style_needs_both_phrasings():
    assert E.dual_style("الشرط", "مباشر", "")["ok"] is False


def test_dual_style_needs_the_idea():
    assert E.dual_style("", "مباشر", "تشبيه")["ok"] is False


def test_clarifying_by_cause_and_result_splits_the_idea():
    out = E.cause_and_effect("الوضوء شرط", "الحدث يمنع الصلاة", ["ينزل الحدث", "تنقطع الطهارة"], "تبطل الصلاة")
    assert out["mode"] == "سبب ونتيجة" and out["steps"]


def test_cause_and_result_needs_its_result():
    assert E.cause_and_effect("فكرة", "سبب", ["خطوة"], "")["ok"] is False


def test_cause_and_result_needs_steps():
    assert E.cause_and_effect("فكرة", "سبب", [], "نتيجة")["ok"] is False


def test_a_second_example_must_differ_from_the_first():
    out = E.extra_example("قلم بخمسين", "كتاب بمية")
    assert out["differs"] is True and out["mode"] == "مثال إضافي"


def test_repeating_the_same_example_is_refused():
    assert E.extra_example("قلم بخمسين", "قلم بخمسين")["ok"] is False


def test_a_second_example_needs_a_first():
    assert E.extra_example("", "مثال")["ok"] is False


def test_an_idea_comes_simple_then_precise():
    out = E.simple_and_precise("الطهارة", "نضافة", "رفع الحدث وإزالة الخبث")
    assert out["styles"] == ["مبسّط", "اصطلاحي دقيق"]


def test_simple_and_precise_needs_both_versions():
    assert E.simple_and_precise("فكرة", "بسيط", "")["ok"] is False


def test_a_compound_idea_is_numbered_step_by_step():
    out = E.numbered_steps("الوضوء", ["انوِ", "اغسل الوجه", "امسح الرأس"])
    assert out["text"].startswith("1. انوِ") and len(out["steps"]) == 3


def test_numbered_steps_needs_at_least_two():
    assert E.numbered_steps("فكرة", ["خطوة"])["ok"] is False


def test_a_step_too_long_to_read_as_a_step_is_refused():
    long_step = " ".join(["كلمة"] * 25)
    out = E.numbered_steps("فكرة", ["خطوة", long_step])
    assert out["ok"] is False and out["long"]


def test_clarifying_one_word_does_not_redo_the_whole_answer():
    out = E.ambiguous_word("الوضوء شرط لصحة الصلاة", "شرط", "حاجة لازم تتوفر الأول")
    assert out["scope"] == "الكلمة فقط" and out["word"] == "شرط"


def test_a_word_not_in_the_previous_answer_is_refused():
    out = E.ambiguous_word("الوضوء شرط", "النية", "توضيح")
    assert out["ok"] is False


def test_ambiguous_word_needs_a_previous_answer():
    assert E.ambiguous_word("", "شرط", "توضيح")["ok"] is False


def test_the_idea_is_tied_to_an_exam_question():
    out = E.tie_to_exam("الشرط", "علل: لا تصح الصلاة بلا طهارة")
    assert "في الامتحان" in out["text"]


def test_tying_to_exam_needs_the_question():
    assert E.tie_to_exam("الشرط", "")["ok"] is False


def test_clarifying_goes_from_easy_to_deeper():
    out = E.graded("الشرط", "حاجة لازم تكون موجودة", "ما يتوقف عليه وجود المشروط")
    assert out["ladder"][0].startswith("حاجة") and len(out["ladder"]) == 2


def test_a_ladder_with_identical_rungs_is_refused():
    assert E.graded("فكرة", "نفس", "نفس")["ok"] is False


def test_a_second_repeat_must_change_the_angle():
    out = E.repeat_clarify(2, ["سبب ونتيجة"], "مثال إضافي")
    assert out["change_angle"] is True and out["must_use_example_or_analogy"] is True


def test_reusing_a_failed_angle_on_the_second_repeat_is_refused():
    out = E.repeat_clarify(2, ["سبب ونتيجة"], "سبب ونتيجة")
    assert out["ok"] is False


def test_the_first_clarify_can_keep_its_angle():
    out = E.repeat_clarify(1, [], "سبب ونتيجة")
    assert out["change_angle"] is False


def test_an_unknown_mode_is_refused():
    assert E.repeat_clarify(1, [], "أطول")["ok"] is False


def test_only_the_key_differences_are_summarised():
    out = E.differences_only({"الفرض": "يأثم تاركه", "السنة": "لا يأثم تاركها"})
    assert out["lines"][0].startswith("الفرض:") and out["mode"] == "تلخيص الفروق"


def test_a_single_point_is_not_a_comparison():
    assert E.differences_only({"الفرض": "يأثم"})["ok"] is False


def test_a_point_without_its_difference_is_refused():
    assert E.differences_only({"الفرض": "يأثم", "السنة": ""})["ok"] is False


def test_an_idea_is_phrased_conversationally_and_formally():
    out = E.dialogue_and_curriculum("الشرط", "يعني من غيره الحاجة مش تامة", "ما يتوقف عليه وجود الشيء")
    assert out["styles"] == ["حواري", "منهجي"]


def test_dialogue_and_curriculum_needs_both_versions():
    assert E.dialogue_and_curriculum("فكرة", "حواري", "")["ok"] is False

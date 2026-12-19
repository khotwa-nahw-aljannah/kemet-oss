from kemet_ext import readability as R


def test_simplifying_keeps_the_required_term():
    out = R.simplify_keep_term("بالإضافة إلى ذلك فالحكم جائز", ["الحكم"])
    assert out["ok"] is True and "الحكم" in out["text"] and "وكمان" in out["text"]


def test_simplifying_that_loses_a_term_is_rejected():
    out = R.simplify_keep_term("الحكم جائز", ["الدليل"])
    assert out["ok"] is False and out["lost_terms"] == ["الدليل"]


def test_simplifying_without_terms_is_refused():
    assert R.simplify_keep_term("نص", [])["ok"] is False


def test_simplifying_needs_text():
    assert R.simplify_keep_term("", ["x"])["ok"] is False


def test_one_step_is_delivered_at_a_time():
    out = R.one_step(["اقرأ السؤال", "حدد المطلوب", "اكتب الإجابة"], 2)
    assert out["step"] == "حدد المطلوب" and out["next"] == 3


def test_the_last_step_has_no_next():
    assert R.one_step(["أ", "ب"], 2)["next"] is None


def test_an_out_of_range_step_is_refused():
    assert R.one_step(["أ"], 5)["ok"] is False


def test_one_step_needs_steps():
    assert R.one_step([], 1)["ok"] is False


def test_rephrasing_shortens_the_sentences():
    body = "بالإضافة إلى ذلك " + " ".join(["كلمة"] * 30)
    out = R.rephrase_plain(body)
    assert out["ok"] is True and "وكمان" in out["text"]


def test_rephrasing_counts_words_before_and_after():
    out = R.rephrase_plain("من ثم نكمل")
    assert out["before_words"] == 3 and out["after_words"] >= 1


def test_rephrasing_needs_text():
    assert R.rephrase_plain("")["ok"] is False


def test_the_example_is_separated_from_the_rule():
    out = R.separate_sections("الوضوء شرط", "توضأ ثم صلّى")
    assert "\n\nمثال:" in out["text"]


def test_separation_needs_both_parts():
    assert R.separate_sections("قاعدة", "")["ok"] is False


def test_negation_is_highlighted():
    out = R.highlight_negation("ما حكم الصلاة بدون وضوء")
    assert out["ok"] is True and "بدون" in out["found"] and "«بدون»" in out["text"]


def test_a_positive_stem_has_no_negation():
    out = R.highlight_negation("ما حكم الصلاة")
    assert out["found"] == []


def test_highlighting_needs_a_stem():
    assert R.highlight_negation("")["ok"] is False


def test_multiple_questions_are_numbered_and_spaced():
    out = R.space_questions(["ما الحكم", "ما الدليل"])
    assert out["count"] == 2 and "\n\n" in out["text"] and out["text"].startswith("1)")


def test_a_single_question_needs_no_spacing():
    assert R.space_questions(["ما الحكم"])["count"] == 1


def test_spacing_needs_questions():
    assert R.space_questions([])["ok"] is False


def test_a_short_definition_stays_one_line():
    out = R.one_line_definition("الوضوء", "استعمال ماء طهور")
    assert out["trimmed"] is False and out["text"].startswith("الوضوء:")


def test_a_long_definition_is_trimmed():
    out = R.one_line_definition("الوضوء", " ".join(["كلمة"] * 30))
    assert out["trimmed"] is True and out["text"].endswith("…")


def test_a_definition_needs_both_parts():
    assert R.one_line_definition("", "تعريف")["ok"] is False


def test_a_shared_device_needs_an_active_student():
    out = R.shared_device({"device": "shared"})
    assert out["ok"] is False and out["blocked"] is True


def test_a_shared_device_is_scoped_to_one_student():
    out = R.shared_device({"active_student": "stu-1"})
    assert out["ok"] is True and len(out["steps"]) == 3


def test_a_comparison_is_bulleted():
    out = R.bullet_comparison({"name": "الفرض", "points": ["طلب جازم"]},
                              {"name": "الندب", "points": ["طلب غير جازم"]})
    assert out["ok"] is True and "الفرض:" in out["text"] and "• طلب جازم" in out["text"]


def test_a_comparison_needs_both_sides():
    assert R.bullet_comparison({"points": ["أ"]}, {"points": []})["ok"] is False


def test_a_repeated_idea_is_dropped():
    out = R.drop_repeated_ideas("الوضوء شرط لصحة الصلاة. الوضوء شرط لصحة الصلاة. والنية شرط.")
    assert out["removed"] == 1


def test_a_clean_text_keeps_everything():
    out = R.drop_repeated_ideas("الحكم جائز. الدليل من السنة.")
    assert out["removed"] == 0


def test_dropping_repetition_needs_text():
    assert R.drop_repeated_ideas("")["ok"] is False


def test_a_simplified_version_is_ready_on_command():
    out = R.simpler_version("بالإضافة إلى ذلك الحكم جائز", ["الحكم"])
    assert out["ok"] is True and out["trigger"] == "بسّط"


def test_a_simplified_version_needs_text():
    assert R.simpler_version("")["ok"] is False


def test_a_bright_screen_is_not_night_mode():
    out = R.night_mode({"brightness": 1.0, "contrast": 1.0})
    assert out["ok"] is False and "السطوع عالي" in out["problems"]


def test_a_comfortable_night_setting_passes():
    assert R.night_mode({"brightness": 0.4, "contrast": 0.7})["ok"] is True


def test_night_mode_needs_settings():
    assert R.night_mode({})["ok"] is False


def test_the_result_is_emphasized():
    out = R.emphasize_result("الحكم جائز", "جائز")
    assert out["ok"] is True and "**جائز**" in out["text"]


def test_emphasizing_a_missing_result_is_refused():
    assert R.emphasize_result("نص", "نتيجة")["ok"] is False


def test_a_busy_chart_on_a_small_screen_is_flagged():
    out = R.image_clarity(400, "كثير")
    assert out["ok"] is False and "شاشة صغيرة" in out["problem"]


def test_a_simple_chart_fits_a_small_screen():
    assert R.image_clarity(400, "قليل")["ok"] is True


def test_an_invalid_width_is_refused():
    assert R.image_clarity(0)["ok"] is False


def test_an_unknown_detail_level_is_refused():
    assert R.image_clarity(800, "كله")["ok"] is False

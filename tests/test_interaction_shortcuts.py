from kemet_ext import interaction_shortcuts as I


def test_a_summary_picks_short_points():
    out = I.high_clarity_summary("الحكم جائز. الشرط بيان الأجل. الدليل من السنة.")
    assert out["ok"] is True and out["count"] == 3


def test_the_summary_caps_the_points():
    body = ". ".join(f"جملة رقم {i} فيها كلام" for i in range(10))
    assert I.high_clarity_summary(body, 3)["count"] == 3


def test_a_summary_needs_text():
    assert I.high_clarity_summary("")["ok"] is False


def test_givens_and_the_wanted_are_separated():
    out = I.order_givens("اشترى أحمد عشرين قلمًا بثمن خمسين جنيهًا فما ثمن القلم الواحد")
    assert out["ok"] is True and out["wanted"].startswith("فما")


def test_a_stem_without_a_demand_is_refused():
    assert I.order_givens("كلام عام بدون مطلوب")["ok"] is False


def test_a_stem_without_givens_is_refused():
    assert I.order_givens("احسب الناتج")["ok"] is False


def test_clean_ocr_text_passes():
    assert I.ocr_clarity("الوضوء شرط لصحة الصلاة")["ok"] is True


def test_broken_ocr_text_asks_for_a_retake():
    out = I.ocr_clarity("الـوضـوء ▯▯ شـرط ▯")
    assert out["ok"] is False and "صوّر" in out["ask"]


def test_ocr_needs_text():
    assert I.ocr_clarity("")["ok"] is False


def test_a_direct_question_gets_a_short_answer():
    body = " ".join(["كلمة"] * 40)
    out = I.short_direct_answer("مباشر", body)
    assert out["trimmed"] is True and out["text"].endswith("…")


def test_a_complex_question_keeps_the_full_answer():
    body = " ".join(["كلمة"] * 40)
    out = I.short_direct_answer("مركب", body)
    assert out["trimmed"] is False


def test_an_answer_is_required():
    assert I.short_direct_answer("مباشر", "")["ok"] is False


def test_the_result_goes_on_its_own_last_line():
    out = I.result_line("الخطوات كلها. جائز", "جائز")
    assert out["text"].endswith("النتيجة: جائز")


def test_a_result_line_needs_both_parts():
    assert I.result_line("", "جائز")["ok"] is False


def test_sections_get_numeric_commands():
    out = I.quick_nav(["القاعدة", "المثال", "السؤال"])
    assert len(out["commands"]) == 3 and out["commands"][0]["command"] == "1"


def test_quick_nav_needs_sections():
    assert I.quick_nav([])["ok"] is False


def test_crowded_small_buttons_are_flagged():
    out = I.button_spacing([{"label": "أ", "per_row": 4, "height_px": 30}])
    assert out["ok"] is False and out["crowded"] == 1 and out["small"] == 1


def test_well_sized_buttons_pass():
    assert I.button_spacing([{"label": "ابدأ", "per_row": 2, "height_px": 48}])["ok"] is True


def test_button_spacing_needs_buttons():
    assert I.button_spacing([])["ok"] is False


def test_shortcuts_use_the_last_subject():
    out = I.start_shortcuts({"last_subject": "نحو"})
    assert out["ok"] is True and "نحو" in out["shortcuts"][0]["action"]


def test_a_profile_without_a_subject_gets_one_shortcut():
    assert len(I.start_shortcuts({"name": "أحمد"})["shortcuts"]) == 1


def test_shortcuts_need_a_profile():
    assert I.start_shortcuts({})["ok"] is False


def test_a_known_shortcut_resolves():
    out = I.resolve_shortcut("م")
    assert out["ok"] is True and out["action"] == "مراجعة سريعة"


def test_an_unknown_shortcut_is_refused():
    assert I.resolve_shortcut("ز")["ok"] is False


def test_picking_by_number_works():
    out = I.pick_by_number(["س1", "س2", "س3"], "2")
    assert out["ok"] is True and out["picked"] == "س2"


def test_an_out_of_range_number_is_refused():
    assert I.pick_by_number(["س1"], "5")["ok"] is False


def test_a_non_numeric_choice_is_refused():
    assert I.pick_by_number(["س1"], "أول واحد")["ok"] is False


def test_picking_needs_items():
    assert I.pick_by_number([], "1")["ok"] is False


def test_long_lines_are_wrapped():
    body = " ".join(["كلمة"] * 30)
    out = I.wrap_lines(body, 40)
    assert out["ok"] is True and out["longest"] <= 40


def test_short_lines_are_left_alone():
    out = I.wrap_lines("الحكم جائز", 60)
    assert out["lines"] == 1


def test_wrapping_needs_text():
    assert I.wrap_lines("")["ok"] is False


def test_a_quick_review_command_is_built():
    out = I.quick_review_command("فقه", 5)
    assert out["ok"] is True and out["command"] == "م" and out["count"] == 5


def test_a_quick_review_needs_a_positive_count():
    assert I.quick_review_command("فقه", 0)["ok"] is False


def test_closing_a_session_needs_confirmation():
    out = I.close_session()
    assert out["closed"] is False and "خ" in out["prompt"]


def test_a_confirmed_close_saves_progress():
    out = I.close_session(confirm=True)
    assert out["closed"] is True and "حفظ التقدم" in out["steps"][0]


def test_switching_subject_changes_it():
    out = I.switch_subject("فقه", "نحو")
    assert out["changed"] is True and out["to"] == "نحو"


def test_switching_to_the_same_subject_does_nothing():
    out = I.switch_subject("فقه", "فقه")
    assert out["changed"] is False


def test_switching_needs_a_target():
    assert I.switch_subject("فقه", "")["ok"] is False


def test_the_next_step_is_shown_when_known():
    out = I.next_step("حل السؤال التالي")
    assert out["ok"] is True and out["text"].startswith("الخطوة التالية")


def test_no_next_step_is_not_invented():
    assert I.next_step("")["ok"] is False

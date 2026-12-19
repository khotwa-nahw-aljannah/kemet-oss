from kemet_ext import language_correction as C


def test_the_answer_comes_complete_before_any_note():
    out = C.answer_first("الوضوء شرط لصحة الصلاة", "الأدق: صحة الصلاة")
    assert out["answer"] == "الوضوء شرط لصحة الصلاة" and out["note_position"] == "آخر الرد"


def test_the_note_sits_in_a_separate_last_line():
    out = C.answer_first("الجواب", "ملاحظة")
    assert out["text"].endswith("ملاحظة لغوية: ملاحظة")


def test_an_answer_can_come_without_a_note():
    out = C.answer_first("الجواب")
    assert out["ok"] is True and "note" not in out


def test_an_empty_answer_is_refused():
    assert C.answer_first("")["ok"] is False


def test_a_hamza_note_explains_by_pronunciation():
    out = C.hamza_note("احمد", "أحمد", "أحمد بهمزة في أولها")
    assert "بننطقها" in out["text"] and out["kind"] == "همزة"


def test_a_hamza_note_needs_its_pronunciation():
    assert C.hamza_note("احمد", "أحمد", "")["ok"] is False


def test_a_hamza_note_needs_the_correct_form():
    assert C.hamza_note("احمد", "", "نطق")["ok"] is False


def test_taa_and_haa_are_explained_by_waqf_and_wasl():
    out = C.taa_vs_haa("مدرسه", "مدرسة", "مدرسه", "مدرسةٌ")
    assert out["waqf"] == "مدرسه" and out["wasl"] == "مدرسةٌ"


def test_taa_and_haa_need_both_pronunciations():
    assert C.taa_vs_haa("مدرسه", "مدرسة", "مدرسه", "")["ok"] is False


def test_a_meaning_changing_error_is_corrected_at_once():
    out = C.classify_error("مؤثر")
    assert out["correct_now"] is True and out["meaning"] == "يغيّر المعنى"


def test_a_passing_slip_is_skipped_in_chat():
    out = C.classify_error("عابر")
    assert out["skip"] is True and out["correct_now"] is False


def test_an_unknown_error_kind_is_refused():
    assert C.classify_error("كبير")["ok"] is False


def test_the_correction_is_worded_as_a_suggestion():
    out = C.suggest_better("انت ذهبة", "أنت ذهبت")
    assert out["tone"] == "اقتراح" and out["text"].startswith("الكتابة الأدق")


def test_identical_phrasings_need_no_suggestion():
    assert C.suggest_better("نفس", "نفس")["ok"] is False


def test_a_suggestion_needs_the_original_wording():
    assert C.suggest_better("", "أدق")["ok"] is False


def test_an_irab_correction_keeps_its_reason():
    out = C.irab_correction("الجو جميل", "الجو جميلٌ", "خبر مرفوع")
    assert out["reason"] == "خبر مرفوع" and out["kind"] == "ضبط إعرابي"


def test_an_irab_correction_with_praise_keeps_the_encouragement():
    out = C.irab_correction("الجو جميل", "الجو جميلٌ", "خبر مرفوع", "محاولتك واضحة")
    assert out["keeps_encouragement"] is True


def test_an_irab_correction_without_praise_flags_it():
    out = C.irab_correction("الجو جميل", "الجو جميلٌ", "خبر مرفوع")
    assert out["keeps_encouragement"] is False


def test_an_irab_correction_needs_its_reason():
    assert C.irab_correction("أ", "ب", "")["ok"] is False


def test_an_intended_dialect_word_is_not_an_error():
    out = C.is_dialect_word("مش")
    assert out["dialect"] is True and out["correct_it"] is False


def test_a_fusha_misspelling_is_still_corrected():
    out = C.is_dialect_word("الصلاه")
    assert out["dialect"] is False and out["correct_it"] is True


def test_dialect_detection_accepts_a_custom_list():
    out = C.is_dialect_word("خالص", ["خالص"])
    assert out["dialect"] is True


def test_dialect_detection_needs_a_word():
    assert C.is_dialect_word("")["ok"] is False


def test_praise_comes_before_the_correction():
    out = C.praise_then_correct("فكرتك واضحة.", "الأدق: صلّى.")
    assert out["order"] == ["تقدير", "تصحيح"] and out["text"].startswith("فكرتك")


def test_a_correction_without_praise_is_refused():
    assert C.praise_then_correct("", "تصحيح")["ok"] is False


def test_both_writings_are_shown_side_by_side():
    out = C.side_by_side("ذهبة", "ذهبت", "ذهبت")
    assert out["layout"] == "جنبًا إلى جنب" and out["changed"] == "ذهبت"


def test_a_changed_word_must_exist_in_the_revised_wording():
    out = C.side_by_side("ذهبة", "ذهبت", "كتبت")
    assert out["ok"] is False


def test_comparison_needs_both_writings():
    assert C.side_by_side("", "ذهبت", "ذهبت")["ok"] is False


def test_the_note_waits_while_the_student_is_solving():
    out = C.should_defer(True)
    assert out["defer"] is True and out["when"] == "بعد انتهاء الحل"


def test_the_note_can_come_now_when_nothing_is_in_progress():
    out = C.should_defer(False)
    assert out["defer"] is False and out["when"] == "الآن"


def test_the_rule_is_given_in_one_sentence():
    assert C.one_line_rule("التاء المربوطة تُنطق هاءً عند الوقف")["sentences"] == 1


def test_a_multi_sentence_rule_is_refused():
    assert C.one_line_rule("القاعدة الأولى كذا. والقاعدة الثانية كذا.")["ok"] is False


def test_a_rule_stacked_in_two_lines_is_refused():
    assert C.one_line_rule("سطر أول\nسطر تاني")["ok"] is False


def test_a_very_long_rule_is_refused():
    long_rule = " ".join(["كلمة"] * 25)
    assert C.one_line_rule(long_rule)["ok"] is False


def test_the_tone_follows_the_azhari_branch():
    out = C.branch_tone("اللغة العربية")
    assert "نحوي" in out["tone"] and out["branch"] == "اللغة العربية"


def test_each_branch_has_its_own_tone():
    tones = {C.branch_tone(b)["tone"] for b in ["أصول الدين", "اللغة العربية", "العلوم الشرعية", "المنطق"]}
    assert len(tones) == 4


def test_an_unknown_branch_is_refused():
    assert C.branch_tone("الجيولوجيا")["ok"] is False


def test_the_branch_name_is_required():
    assert C.branch_tone("")["ok"] is False

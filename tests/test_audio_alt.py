from kemet_ext import audio_alt as A

BANK = [{"term": "الضحى", "pronunciation": "الضَّحى"}]


def test_a_voice_message_gets_a_transcript():
    out = A.voice_transcript("ما حكم الوضوء")
    assert out["ok"] is True and out["chars"] == len("ما حكم الوضوء")


def test_an_empty_transcript_is_refused():
    assert A.voice_transcript("")["ok"] is False


def test_spoken_text_drops_symbols_and_links():
    out = A.to_spoken("**الحكم** جائز https://x.test")
    assert "**" not in out["text"] and "https" not in out["text"]


def test_spoken_conversion_needs_text():
    assert A.to_spoken("")["ok"] is False


def test_readable_text_is_numbered():
    out = A.to_readable("الحكم جائز. الشرط معلوم")
    assert out["count"] == 2 and out["text"].startswith("1.")


def test_readable_conversion_needs_text():
    assert A.to_readable("")["ok"] is False


def test_existing_alt_text_is_kept():
    out = A.alt_text_for_nontext({"alt": "رسم بياني"})
    assert out["generated"] is False


def test_a_generated_alt_text_names_the_content():
    out = A.alt_text_for_nontext({"kind": "مخطط", "detected": "خط زمني"})
    assert out["generated"] is True and "خط زمني" in out["alt"]


def test_alt_text_cannot_be_invented():
    out = A.alt_text_for_nontext({"kind": "صورة"})
    assert out["ok"] is False and out["blocked"] is True


def test_a_short_text_version_sits_beside_the_audio():
    out = A.short_text_alongside_audio("الحكم جائز. الشرط بيان الأجل")
    assert out["ok"] is True and "الحكم" in out["text"]


def test_a_short_text_version_needs_a_script():
    assert A.short_text_alongside_audio("")["ok"] is False


def test_stored_pronunciations_are_returned():
    out = A.pronounce_terms(["الضحى"], BANK)
    assert out["ok"] is True and out["found"]["الضحى"] == "الضَّحى"


def test_a_missing_pronunciation_blocks_the_list():
    out = A.pronounce_terms(["الضحى", "الظن"], BANK)
    assert out["ok"] is False and out["missing"] == ["الظن"]


def test_pronunciation_needs_terms():
    assert A.pronounce_terms([], BANK)["ok"] is False


def test_a_long_voice_message_is_summarised():
    out = A.summarize_voice("الحكم جائز. الشرط بيان الأجل. الدليل من السنة.", 2)
    assert out["count"] == 2


def test_a_voice_summary_needs_a_transcript():
    assert A.summarize_voice("")["ok"] is False


def test_symbols_are_stripped_before_speech():
    out = A.strip_symbols_for_speech("## عنوان\n- نقطة https://x.test")
    assert "https" not in out["text"] and out["links"] == 1


def test_unclear_words_are_marked():
    out = A.mark_unclear("ما حكم الوضوء", [2])
    assert out["marked"] == 1 and "غير واضح" in out["text"]


def test_invalid_unclear_positions_are_refused():
    assert A.mark_unclear("نص", [9])["ok"] is False


def test_a_clean_transcript_marks_nothing():
    out = A.mark_unclear("نص واضح", [])
    assert out["marked"] == 0


def test_weak_network_keeps_text_only():
    out = A.text_fallback("ضعيفة")
    assert out["audio"] is False and out["text"] is True


def test_a_good_network_keeps_audio():
    assert A.text_fallback("جيدة")["audio"] is True


def test_an_unknown_network_quality_is_refused():
    assert A.text_fallback("ممتازة")["ok"] is False


def test_undiacritized_words_are_reported():
    out = A.diacritics_check("الوضوء شرط لصحة الصلاة")
    assert out["ok"] is False and out["problems"]


def test_fully_diacritized_text_passes():
    assert A.diacritics_check("الوُضُوءُ شَرْطٌ")["ok"] is True


def test_diacritics_need_text():
    assert A.diacritics_check("")["ok"] is False


def test_the_correct_answer_is_highlighted_after_a_wrong_attempt():
    out = A.highlight_correct("سنة", "شرط")
    assert out["same"] is False and "**الإجابة الصحيحة: شرط**" in out["text"]


def test_a_matching_answer_is_confirmed():
    assert A.highlight_correct("شرط", "شرط")["same"] is True


def test_highlighting_needs_a_correct_answer():
    assert A.highlight_correct("سنة", "")["ok"] is False


def test_the_three_point_summary_has_three_points():
    out = A.three_point_summary("أ. ب. ج. د.")
    assert out["count"] == 3 and out["points"] == ["أ", "ب", "ج"]


def test_a_short_text_is_padded_to_three():
    out = A.three_point_summary("نقطة واحدة")
    assert out["count"] == 3 and out["points"][1] == "—"


def test_a_summary_needs_text():
    assert A.three_point_summary("")["ok"] is False


def test_an_alternative_explanation_is_offered():
    out = A.alternative_explanation("مثال عملي")
    assert out["ok"] is True and "مثال عملي" not in out["style"]


def test_a_requested_alternative_style_is_used():
    out = A.alternative_explanation("مثال عملي", "خطوات مرقمة")
    assert out["style"] == "خطوات مرقمة"


def test_an_alternative_needs_the_current_style():
    assert A.alternative_explanation("")["ok"] is False


def test_options_stay_with_their_question():
    out = A.question_options_link("ما حكم الوضوء", ["واجب", "سنة"])
    assert out["ok"] is True and out["text"].startswith("السؤال:")


def test_options_link_needs_both_parts():
    assert A.question_options_link("سؤال", [])["ok"] is False


def test_a_tilted_photo_gets_guidance():
    out = A.photo_guidance({"tilted": True})
    assert out["ok_image"] is False and any("مايلة" in p for p in out["problems"])


def test_a_faded_photo_gets_guidance():
    assert A.photo_guidance({"faded": True})["ok_image"] is False


def test_a_clear_photo_passes():
    assert A.photo_guidance({"sharp": True})["ok_image"] is True


def test_scan_friendly_lines_are_labelled():
    out = A.scan_friendly("الحكم جائز. الدليل من السنة")
    assert out["ok"] is True and out["text"].startswith("الحكم:")


def test_scan_friendly_needs_text():
    assert A.scan_friendly("")["ok"] is False


def test_the_warning_comes_before_the_exceptions():
    out = A.warn_before_exceptions("ممنوع التغيير بعد التسليم", ["إلا بخطأ صريح"])
    assert out["text"].startswith("**تحذير:")


def test_a_warning_alone_is_enough():
    out = A.warn_before_exceptions("خد بالك من الوقت", [])
    assert out["ok"] is True and "تحذير" in out["text"]


def test_a_warning_is_required():
    assert A.warn_before_exceptions("", ["استثناء"])["ok"] is False


def test_voice_fillers_are_removed():
    out = A.clean_voice_transcript("يعني ما حكم الوضوء يعني")
    assert out["removed"] >= 1 and "يعني" not in out["text"]


def test_a_clean_transcript_stays_clean():
    out = A.clean_voice_transcript("ما حكم الوضوء")
    assert out["removed"] == 0


def test_cleaning_needs_a_transcript():
    assert A.clean_voice_transcript("")["ok"] is False


def test_a_readable_summary_of_audio_is_produced():
    out = A.readable_summary_of_audio("الحكم جائز. الشرط معلوم. الدليل واضح.", 2)
    assert out["ok"] is True and out["count"] == 2


def test_spoken_repetition_is_trimmed():
    out = A.trim_spoken_repetition("الحكم جائز. الحكم جائز. والشرط معلوم.")
    assert out["removed"] == 1


def test_no_repetition_in_spoken_text():
    assert A.trim_spoken_repetition("الحكم جائز. الشرط معلوم.")["removed"] == 0


def test_numbers_matching_the_reference_pass():
    out = A.verify_numbers("عدد الفروض ٤", [{"label": "عدد الفروض", "value": "٤"}])
    assert out["ok"] is True


def test_a_wrong_number_is_caught():
    out = A.verify_numbers("عدد الفروض ٣", [{"label": "عدد الفروض", "value": "٤"}])
    assert out["ok"] is False and out["wrong"][0]["value"] == "٤"


def test_number_verification_needs_facts():
    assert A.verify_numbers("نص", [])["ok"] is False


def test_a_quiet_room_keeps_reading_mode():
    out = A.switch_mode("مقروء", "هادئ")
    assert out["changed"] is False and out["mode"] == "مقروء"


def test_a_busy_street_switches_to_audio():
    out = A.switch_mode("مقروء", "شارع")
    assert out["changed"] is True and out["mode"] == "مسموع"


def test_an_unknown_state_is_refused():
    assert A.switch_mode("مقروء", "على القمر")["ok"] is False


def test_an_unknown_mode_is_refused():
    assert A.switch_mode("مختلط", "شارع")["ok"] is False

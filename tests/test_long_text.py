from kemet_ext import long_text as L


def test_a_reading_command_maps_to_its_mode():
    out = L.command("/اقسم")
    assert out["mode"] == "تقسيم" and out["command"] == "/اقسم"


def test_a_command_inside_a_sentence_is_recognised():
    assert L.command("ابعت النص مع /مفردات")["mode"] == "مفردات"


def test_an_unknown_command_is_refused():
    assert L.command("/لخص")["ok"] is False


def test_a_long_passage_is_split_into_numbered_parts():
    out = L.split_passage(" ".join(["كلمة"] * 20), 4)
    assert len(out["chunks"]) == 4 and out["numbered"] is True
    assert out["question_after_each"] is True


def test_more_parts_than_words_is_refused():
    assert L.split_passage("كلمتان", 5)["ok"] is False


def test_splitting_needs_text():
    assert L.split_passage("", 2)["ok"] is False


def test_contextual_words_are_found_in_the_paragraph():
    out = L.contextual_vocabulary("العلم نور والجهل ظلام", ["العلم", "النور"])
    assert out["in_context"] == ["العلم"] and out["missing"] == ["النور"]


def test_contextual_vocabulary_asks_before_explaining():
    assert L.contextual_vocabulary("نص", ["كلمة"])["ask_before_explain"] is True


def test_contextual_vocabulary_needs_selected_words():
    assert L.contextual_vocabulary("نص", [])["ok"] is False


def test_a_sharia_text_is_split_into_three_boxes():
    out = L.sharia_analysis("نص شرعي")
    assert out["boxes"] == ["الحكم", "العلة", "الدليل"]
    assert out["student_extracts_first"] == "العلة"


def test_an_unknown_box_is_refused():
    assert L.sharia_analysis("نص", "القاعدة")["ok"] is False


def test_conditions_are_highlighted_in_a_fiqh_phrase():
    out = L.conditions_track("لا تصح الصلاة إلا بطهارة إذا كان قادرًا")
    assert "إلا" in out["conditions"] and out["ask_if_dropped"] is True


def test_a_phrase_without_conditions_is_flagged_as_such():
    assert L.conditions_track("الوضوء شرط")["conditions"] == []


def test_a_phrase_is_required():
    assert L.conditions_track("")["ok"] is False


def test_opinions_are_shown_one_at_a_time():
    out = L.opinions_view("نص فيه آراء")
    assert out["one_view_at_a_time"] is True and out["ask_author_position"] is True


def test_rephrasing_compares_with_the_original_meaning():
    out = L.rephrase_training("فقرة", "شرحي بكلماتي")
    assert out["compare_with_original"] is True


def test_rephrasing_needs_a_paragraph():
    assert L.rephrase_training("")["ok"] is False


def test_commentary_is_separated_and_marked():
    out = L.separate_commentary("نص", "الأصل", "الشرح")
    assert out["marked"] is True and out["ask_addition"] is True


def test_separation_needs_both_parts():
    assert L.separate_commentary("نص", "الأصل", "")["ok"] is False


def test_a_pivotal_word_is_highlighted_with_its_removal_question():
    out = L.pivotal_word("لا تصح الصلاة بلا طهارة", "بلا")
    assert out["ask_effect_of_removal"] is True


def test_a_word_missing_from_the_sentence_is_refused():
    assert L.pivotal_word("جملة قصيرة", "طهارة")["ok"] is False


def test_the_escalating_dialogue_takes_three_chunks_and_two_questions():
    out = L.escalating_dialogue("نص طويل")
    assert out["chunks"] == 3 and out["questions"] == 2
    assert out["open_next_after_answers"] is True


def test_the_dialogue_needs_a_text():
    assert L.escalating_dialogue("")["ok"] is False


def test_a_rule_is_applied_to_a_new_sentence():
    out = L.apply_rule("نص", "القاعدة", "جملة جديدة")
    assert out["ask_application"] is True


def test_applying_a_rule_needs_the_text():
    assert L.apply_rule("")["ok"] is False


def test_no_summary_before_two_answers():
    out = L.summary_after_understanding("نص", ["إجابة واحدة"])
    assert out["ok"] is False and out["answers"] == 1


def test_a_summary_comes_after_two_answers():
    out = L.summary_after_understanding("نص", ["أولى", "ثانية"])
    assert out["ok"] is True and out["summary"]


def test_summarising_needs_a_text():
    assert L.summary_after_understanding("", ["أ", "ب"])["ok"] is False

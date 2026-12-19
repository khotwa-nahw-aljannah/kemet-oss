from kemet_ext import offline_cards as K


def test_content_is_saved_as_plain_text_for_offline_review():
    out = K.save_for_offline("أسئلة علل ولماذا", "المفضلة")
    assert out["plain_text"] is True and out["no_network_needed"] is True


def test_an_unknown_save_place_is_refused():
    assert K.save_for_offline("نص", "سحابة")["ok"] is False


def test_saving_needs_content():
    assert K.save_for_offline("")["ok"] is False


def test_the_answer_is_hidden_until_an_attempt_is_made():
    out = K.self_test_cover("الإجابة")
    assert out["answer_hidden"] is True and out["reveal_after_attempt"] is True


def test_parsing_cards_go_in_one_message_with_their_keys():
    out = K.parsing_cards(["الجملة الأولى", "الجملة الثانية"])
    assert out["one_message"] is True and out["keys_included"] is True
    assert out["correct_after_reconnect"] is True


def test_parsing_cards_need_sentences():
    assert K.parsing_cards([])["ok"] is False


def test_the_madhhab_map_is_a_plain_text_table():
    out = K.madhhab_text_map("مسألة", {"حنفي": ["نقطة"], "شافعي": ["نقطة"]})
    assert out["plain_text_table"] is True and out["no_heavy_table"] is True


def test_the_madhhab_map_needs_two_schools():
    assert K.madhhab_text_map("مسألة", {"حنفي": ["نقطة"]})["ok"] is False


def test_error_codes_must_match_the_unified_pattern():
    out = K.error_code_log([{"code": "E1", "material": "نحو"}])
    assert out["send_in_one_message"] is True and out["duplicates"] == []


def test_a_malformed_error_code_is_refused():
    out = K.error_code_log([{"code": "خطأ١"}])
    assert out["ok"] is False and out["example"] == "E1"


def test_duplicate_error_codes_are_flagged():
    out = K.error_code_log([{"code": "E1"}, {"code": "E1"}])
    assert out["duplicates"] == ["E1"]


def test_the_session_note_is_two_lines_and_updates_the_tracker_later():
    out = K.offline_session_note("أنجزت درس النحو", "بقي البلاغة")
    assert out["two_lines"] is True and out["update_tracker_on_reconnect"] is True


def test_a_session_note_needs_what_was_done():
    assert K.offline_session_note("")["ok"] is False


def test_morphology_cards_flag_incomplete_examples():
    out = K.morphology_cards([{"word": "كاتب", "pattern": "فاعل", "change": "زيادة ألف"},
                              {"word": "مكتوب"}])
    assert out["incomplete"] == ["مكتوب"] and out["self_test_offline"] is True


def test_morphology_cards_need_examples():
    assert K.morphology_cards([])["ok"] is False


def test_the_term_pack_is_question_and_answer():
    out = K.term_qa_pack([{"term": "الاستصحاب", "definition": "استبقاء الحال"}])
    assert out["pack"][0]["question"] == "ما تعريف الاستصحاب؟"


def test_a_term_without_a_definition_is_listed_for_verification():
    out = K.term_qa_pack([{"term": "القياس"}])
    assert out["missing_definitions"] == ["ما تعريف القياس؟"]


def test_peer_questions_hide_the_answers():
    out = K.peer_questions("نحو", [{"question": "ما الفاعل؟", "answer": "مرفوع"}])
    assert out["answers_hidden"] is True and out["resolve_disagreements_after"] is True


def test_peer_questions_need_a_lesson():
    assert K.peer_questions("", [{"question": "س"}])["ok"] is False


def test_the_solution_template_has_no_ready_numbers():
    out = K.solution_steps_template("معادلة", ["اكتب المعطيات", "طبق القانون"])
    assert out["no_ready_numbers"] is True and out["paper_reference"] is True


def test_a_template_needs_two_steps():
    assert K.solution_steps_template("معادلة", ["خطوة"])["ok"] is False


def test_confusion_points_name_the_missing_difference():
    out = K.confusion_points([{"pair": ["الفرض", "الواجب"]}])
    assert out["missing_difference"] == [["الفرض", "الواجب"]]
    assert out["compare_with_book"] is True


def test_confusion_points_need_pairs():
    assert K.confusion_points([])["ok"] is False


def test_a_two_line_summary_is_checked_against_two_lines():
    out = K.two_line_summary("نحو", "سطر أول\nسطر ثانٍ")
    assert out["within_two_lines"] is True and out["verify_after_reconnect"] is True


def test_a_summary_longer_than_two_lines_is_flagged():
    out = K.two_line_summary("نحو", "أ\nب\nج")
    assert out["within_two_lines"] is False


def test_idea_extraction_expects_exactly_two_sub_ideas():
    out = K.idea_extraction("فقرة", "فكرة", ["فرعية"])
    assert out["needs_two_subs"] is True and out["grade_after_reconnect"] is True


def test_idea_extraction_needs_a_paragraph():
    assert K.idea_extraction("")["ok"] is False

from kemet_ext import page_index as P


def test_a_printed_page_number_is_detected():
    out = P.detect_printed_page_number("١٢\nالوضوء شرط")
    assert out["ok"] is True and out["page_number"] == "١٢"


def test_a_number_from_metadata_is_used_when_missing():
    out = P.detect_printed_page_number("نص", {"printed_number": 7})
    assert out["page_number"] == "7"


def test_a_page_without_a_number_is_reported():
    assert P.detect_printed_page_number("نص فقط")["ok"] is False


def test_page_detection_needs_text():
    assert P.detect_printed_page_number("")["ok"] is False


def test_the_index_uses_headings():
    out = P.build_index([{"page": 1, "heading": "العبادات"},
                         {"page": 2, "heading": "المعاملات"}])
    assert out["ok"] is True and out["index"][1]["heading"] == "المعاملات"


def test_a_page_without_a_heading_uses_its_first_line():
    out = P.build_index([{"page": 1, "text": "باب الطهارة\nشرح"}])
    assert out["index"][0]["heading"] == "باب الطهارة"


def test_index_needs_pages():
    assert P.build_index([])["ok"] is False


def test_a_page_is_split_into_paragraphs():
    out = P.split_paragraphs("فقرة أولى\n\nفقرة تانية")
    assert out["count"] == 2


def test_single_block_text_falls_back_to_lines():
    out = P.split_paragraphs("سطر أول\nسطر تاني")
    assert out["count"] == 2


def test_paragraph_split_needs_text():
    assert P.split_paragraphs("")["ok"] is False


def test_a_paragraph_is_linked_to_its_position():
    out = P.link_paragraph_to_position("فقرة", {"page": 1, "x": 10, "y": 20})
    assert out["ok"] is True and out["position"]["y"] == 20


def test_linking_needs_coordinates():
    assert P.link_paragraph_to_position("فقرة", {"page": 1})["ok"] is False


def test_linking_needs_a_paragraph():
    assert P.link_paragraph_to_position("", {"page": 1, "x": 0, "y": 0})["ok"] is False


def test_the_line_position_is_reported():
    out = P.line_position({"page": 2, "line": 5})
    assert out["line"] == 5 and out["page"] == 2


def test_a_line_position_needs_a_line():
    assert P.line_position({"page": 2})["ok"] is False


def test_a_direct_paragraph_link_is_built():
    out = P.paragraph_link(3, {"x": 5, "y": 9})
    assert out["ok"] is True and out["link"].startswith("kemet://page/3")


def test_a_link_needs_a_page():
    assert P.paragraph_link(None, {"x": 1, "y": 1})["ok"] is False


def test_a_result_is_highlighted():
    out = P.highlight_result({"x": 1, "y": 2})
    assert out["ok"] is True and out["highlight"]["x"] == 1


def test_highlighting_needs_coordinates():
    assert P.highlight_result({})["ok"] is False


def test_the_context_around_a_result_is_shown():
    out = P.context_preview("الوضوء شرط لصحة الصلاة والدليل السنة", "شرط", 5)
    assert out["ok"] is True and "شرط" in out["preview"]


def test_a_missing_term_has_no_context():
    assert P.context_preview("نص", "كلمة")["ok"] is False


def test_context_needs_text_and_term():
    assert P.context_preview("", "كلمة")["ok"] is False


def test_searching_by_page_number_works():
    out = P.search_by_page(2, [{"page": 1}, {"page": 2}])
    assert out["ok"] is True and out["entry"]["page"] == 2


def test_an_unknown_page_number_is_reported():
    assert P.search_by_page(9, [{"page": 1}])["ok"] is False


def test_search_needs_an_index():
    assert P.search_by_page(1, [])["ok"] is False


def test_a_partial_phrase_finds_results():
    out = P.search_partial("الوضوء", [{"text": "الوضوء شرط"}, {"text": "الصلاة"}])
    assert out["count"] == 1


def test_a_partial_phrase_with_no_match_is_reported():
    assert P.search_partial("التيمم", [{"text": "الوضوء"}])["ok"] is False


def test_partial_search_needs_a_fragment():
    assert P.search_partial("", [])["ok"] is False


def test_an_exact_term_match_is_reported():
    out = P.normalize_term_match("الوضوء", "الوضوء شرط")
    assert out["match"] == "مطابق"


def test_a_hamza_variant_still_matches():
    out = P.normalize_term_match("الإمام", "الامام في الصلاة")
    assert out["ok"] is True and out["match"] != "غير موجود"


def test_a_missing_term_is_reported():
    assert P.normalize_term_match("التيمم", "الوضوء شرط")["ok"] is False


def test_a_question_image_finds_its_page():
    out = P.find_by_question_image("اذكر شروط الوضوء", [{"page": 4, "text": "اذكر شروط الوضوء كاملة"}])
    assert out["ok"] is True and out["page"] == 4


def test_a_question_without_a_page_is_reported():
    assert P.find_by_question_image("سؤال غريب", [{"page": 1, "text": "الوضوء"}])["ok"] is False


def test_question_image_search_needs_text():
    assert P.find_by_question_image("", [])["ok"] is False


def test_a_rule_is_found_by_its_shape():
    out = P.search_by_shape("قاعدة", [{"shape": "قاعدة أصولية", "rule": "اليقين"}])
    assert out["ok"] is True and out["count"] == 1


def test_an_unknown_shape_is_reported():
    assert P.search_by_shape("شكل", [{"shape": "قاعدة"}])["ok"] is False


def test_shape_search_needs_a_shape():
    assert P.search_by_shape("", [])["ok"] is False


def test_a_worked_example_is_found_with_its_steps():
    out = P.find_worked_example("مثال محلول", [{"page": 2, "text": "مثال محلول في النحو",
                                               "steps": ["١", "٢"]}])
    assert out["ok"] is True and len(out["steps"]) == 2


def test_a_missing_example_is_reported():
    assert P.find_worked_example("مثال", [{"text": "نص"}])["ok"] is False


def test_example_search_needs_a_start():
    assert P.find_worked_example("", [])["ok"] is False


def test_results_are_filtered_by_subject():
    out = P.filter_by_subject([{"subject": "فقه"}, {"subject": "نحو"}], "فقه")
    assert out["count"] == 1


def test_a_subject_without_results_is_reported():
    assert P.filter_by_subject([{"subject": "نحو"}], "فقه")["ok"] is False


def test_filtering_needs_a_subject():
    assert P.filter_by_subject([{"subject": "فقه"}], "")["ok"] is False


def test_teacher_notes_are_separated():
    out = P.separate_teacher_notes("قال المدرس: ركز على الشرط")
    assert out["ok"] is True and out["teacher"]


def test_pure_book_text_has_no_teacher_notes():
    out = P.separate_teacher_notes("الوضوء شرط لصحة الصلاة")
    assert out["teacher"] == []


def test_teacher_note_check_needs_text():
    assert P.separate_teacher_notes("")["ok"] is False


def test_the_source_of_information_is_labelled():
    out = P.source_label({"source": "كراسة", "page": 3})
    assert out["ok"] is True and "كراسة" in out["label"]


def test_an_unknown_source_is_refused():
    assert P.source_label({"source": "الإنترنت"})["ok"] is False


def test_a_note_is_linked_to_its_source_page():
    out = P.link_to_source({"text": "ملاحظة"}, {"page": 5})
    assert out["ok"] is True and out["source_page"] == 5


def test_a_note_link_needs_both_parts():
    assert P.link_to_source({"text": "ملاحظة"}, {})["ok"] is False


def test_an_empty_note_cannot_be_linked():
    assert P.link_to_source({"text": ""}, {"page": 5})["ok"] is False


def test_a_note_is_linked_to_its_lesson():
    out = P.link_note_to_lesson({"text": "ملاحظة", "paragraph": 2}, "الوضوء")
    assert out["ok"] is True and out["lesson"] == "الوضوء"


def test_a_lesson_link_needs_a_lesson():
    assert P.link_note_to_lesson({"text": "ملاحظة"}, "")["ok"] is False


def test_a_reference_card_is_built_from_an_image():
    out = P.reference_card({"text": "الوضوء شرط", "page": 2, "subject": "فقه"})
    assert out["ok"] is True and out["card"]["subject"] == "فقه"


def test_a_card_needs_extracted_text():
    assert P.reference_card({"page": 2})["ok"] is False


def test_a_card_needs_an_image():
    assert P.reference_card({})["ok"] is False

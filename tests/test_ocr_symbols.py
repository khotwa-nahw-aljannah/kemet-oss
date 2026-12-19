from kemet_ext import ocr_symbols as O


def test_a_small_exponent_is_detected():
    out = O.detect_superscript("س² + ٣")
    assert out["ok"] is True and out["found"]


def test_a_caret_exponent_is_detected():
    assert O.detect_superscript("x^2 + 1")["found"] == ["^2"]


def test_plain_text_has_no_exponents():
    assert O.detect_superscript("الوضوء شرط")["found"] == []


def test_exponent_check_needs_text():
    assert O.detect_superscript("")["ok"] is False


def test_a_detached_root_is_flagged():
    out = O.preserve_roots("√ 16 = 4")
    assert out["ok"] is False and out["broken"] == 1


def test_an_attached_root_passes():
    assert O.preserve_roots("√16 = 4")["ok"] is True


def test_root_check_needs_text():
    assert O.preserve_roots("")["ok"] is False


def test_both_comparison_signs_are_flagged():
    out = O.comparison_signs("5 > 3 و 2 < 4")
    assert out["ok"] is False and out["pairs"]


def test_a_single_comparison_sign_passes():
    out = O.comparison_signs("5 > 3")
    assert out["ok"] is True and out["found"] == [">"]


def test_comparison_check_needs_text():
    assert O.comparison_signs("")["ok"] is False


def test_a_chemical_formula_is_detected():
    out = O.chemical_symbols("H2O و CO2")
    assert out["ok"] is True and out["formulas"]


def test_subscripts_are_counted():
    out = O.chemical_symbols("H₂O")
    assert out["subscripts"] >= 1


def test_plain_text_has_no_formulas():
    assert O.chemical_symbols("الوضوء شرط")["formulas"] == []


def test_fiqh_abbreviations_are_expanded():
    out = O.fiqh_abbreviations("قال ص: الوضوء شرط")
    assert out["ok"] is True and any("صلى الله عليه وسلم" in f for f in out["found"])


def test_text_without_abbreviations_passes():
    out = O.fiqh_abbreviations("الوضوء شرط لصحة الصلاة")
    assert out["found"] == []


def test_abbreviation_check_needs_text():
    assert O.fiqh_abbreviations("")["ok"] is False


def test_a_correct_verse_transcription_passes():
    out = O.quran_handwriting_check("بسم الله الرحمن الرحيم", "بسم الله الرحمن الرحيم")
    assert out["ok"] is True and out["ratio"] == 1.0


def test_a_missing_word_in_the_verse_is_caught():
    out = O.quran_handwriting_check("بسم الله الرحمن الرحيم", "بسم الله الرحيم")
    assert out["ok"] is False and out["missing"] == ["الرحمن"]


def test_verse_check_needs_both_texts():
    assert O.quran_handwriting_check("", "نص")["ok"] is False


def test_hadith_markers_are_found():
    out = O.hadith_vs_notes("قال رسول الله صلى الله عليه وسلم: إنما الأعمال بالنيات")
    assert out["ok"] is True and out["markers"]


def test_notes_without_a_hadith_pass():
    out = O.hadith_vs_notes("شرح الوضوء")
    assert out["hadith"] is None


def test_hadith_check_needs_text():
    assert O.hadith_vs_notes("")["ok"] is False


def test_identical_ocr_variants_agree():
    out = O.compare_ocr_variants(["الوضوء شرط", "الوضوء شرط"])
    assert out["same"] is True


def test_different_ocr_variants_are_diffed():
    out = O.compare_ocr_variants(["الوضوء شرط", "الوصول شرط"])
    assert out["same"] is False and out["diffs"]


def test_comparing_needs_two_variants():
    assert O.compare_ocr_variants(["نص"])["ok"] is False


def test_a_word_is_broken_into_syllables():
    out = O.syllable_read("الوضوء")
    assert out["ok"] is True and len(out["parts"]) >= 2


def test_syllable_reading_needs_a_word():
    assert O.syllable_read("")["ok"] is False


def test_a_working_config_is_reported():
    out = O.multi_config_retry([{"config": "a", "ok": False}, {"config": "b", "ok": True}])
    assert out["ok"] is True and out["config"] == "b" and out["tries"] == 2


def test_all_configs_failing_is_reported():
    out = O.multi_config_retry([{"config": "a", "ok": False}])
    assert out["ok"] is False


def test_retry_needs_attempts():
    assert O.multi_config_retry([])["ok"] is False


def test_unread_regions_are_marked():
    out = O.unread_regions([{"text": "نص"}, {"text": ""}])
    assert out["ok"] is False and out["unread"] == 1


def test_all_regions_read_pass():
    assert O.unread_regions([{"text": "نص"}])["ok"] is True


def test_unread_check_needs_regions():
    assert O.unread_regions([])["ok"] is False


def test_a_word_snippet_is_produced():
    out = O.word_review_snippet("الوضوء شرط لصحة الصلاة والدليل من السنة", "شرط", 10)
    assert out["ok"] is True and "شرط" in out["snippet"]


def test_a_missing_word_cannot_be_located():
    assert O.word_review_snippet("نص", "كلمة")["ok"] is False


def test_a_snippet_needs_text_and_word():
    assert O.word_review_snippet("", "كلمة")["ok"] is False


def test_an_edit_keeps_the_ocr_source():
    out = O.edit_keep_source({"ocr_text": "الوضوء شرط", "edited_text": "الوضوء شرطٌ"})
    assert out["ok"] is True and out["source"] == "الوضوء شرط"


def test_an_edit_without_a_source_is_refused():
    assert O.edit_keep_source({"edited_text": "نص"})["ok"] is False


def test_mixed_direction_is_detected():
    out = O.mixed_direction("درس physics النهاردة")
    assert out["mixed"] is True and out["direction"] == "RTL أساسي"


def test_single_direction_is_reported():
    out = O.mixed_direction("درس الفقه")
    assert out["mixed"] is False and out["direction"] == "RTL"


def test_direction_check_needs_text():
    assert O.mixed_direction("")["ok"] is False


def test_a_full_page_passes_the_coverage_check():
    assert O.ocr_coverage({"covered_ratio": 0.95})["ok"] is True


def test_a_partial_page_is_refused():
    out = O.ocr_coverage({"covered_ratio": 0.6})
    assert out["ok"] is False and "مش مقروء" in out["verdict"]


def test_an_invalid_coverage_is_refused():
    assert O.ocr_coverage({"covered_ratio": 2})["ok"] is False


def test_a_short_open_line_is_truncated():
    out = O.truncated_line("الوضوء")
    assert out["truncated"] is True


def test_a_complete_line_passes():
    assert O.truncated_line("الوضوء شرط لصحة الصلاة.")["truncated"] is False


def test_truncation_check_needs_a_line():
    assert O.truncated_line("")["ok"] is False


def test_text_outside_the_frame_is_caught():
    out = O.line_outside_frame({"text_outside_frame": True})
    assert out["ok"] is False and out["outside"] is True


def test_text_inside_the_frame_passes():
    assert O.line_outside_frame({"text_outside_frame": False})["ok"] is True


def test_frame_check_needs_meta():
    assert O.line_outside_frame({})["ok"] is False


def test_duplicate_pages_are_found():
    out = O.duplicate_pages([{"page": 1, "text": "نفس النص هنا"},
                             {"page": 2, "text": "نفس النص هنا"}])
    assert out["ok"] is False and out["duplicates"][0]["same_as"] == 1


def test_distinct_pages_pass():
    out = O.duplicate_pages([{"page": 1, "text": "نص أول"}, {"page": 2, "text": "نص تاني"}])
    assert out["ok"] is True


def test_duplicate_check_needs_pages():
    assert O.duplicate_pages([])["ok"] is False


def test_a_known_page_type_is_classified():
    assert O.classify_page_type({"kind": "مسألة"})["route"] == "مسار مسألة"


def test_an_unknown_page_type_is_refused():
    assert O.classify_page_type({"kind": "شيء"})["ok"] is False


def test_page_classification_needs_meta():
    assert O.classify_page_type({})["ok"] is False


def test_book_pages_are_ordered():
    out = O.order_book_pages([{"number": 3}, {"number": 1}, {"number": 2}])
    assert out["order"] == [1, 2, 3] and out["missing"] == []


def test_a_missing_page_number_is_reported():
    out = O.order_book_pages([{"number": 1}, {"number": 3}])
    assert out["missing"] == [2]


def test_ordering_needs_numbered_pages():
    assert O.order_book_pages([])["ok"] is False

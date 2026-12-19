from kemet_ext import paper_ocr as P


def test_a_paper_photo_enters_the_personal_route():
    out = P.paper_intake({"kind": "image", "paper_detected": True, "owner": "stu-1"})
    assert out["ok"] is True and out["route"] == "محتوى شخصي" and out["start_ocr"] is True


def test_a_non_paper_photo_stays_out_of_the_route():
    out = P.paper_intake({"kind": "image", "paper_detected": False})
    assert out["ok"] is False


def test_a_text_message_is_not_a_paper_photo():
    assert P.paper_intake({"kind": "text"})["ok"] is False


def test_no_message_fails():
    assert P.paper_intake({})["ok"] is False


def test_the_text_is_not_adopted_before_the_preview():
    out = P.ocr_preview([{"page": 1, "text": "الوضوء شرط"}])
    assert out["adopted"] is False and out["preview"][0]["page"] == 1


def test_the_text_is_adopted_after_confirmation():
    out = P.ocr_preview([{"page": 1, "text": "الوضوء شرط"}], confirmed=True)
    assert out["adopted"] is True and out["pages"] == 1


def test_a_preview_needs_pages():
    assert P.ocr_preview([])["ok"] is False


def test_a_tiny_content_area_needs_a_crop():
    out = P.page_bounds({"content_ratio": 0.2})
    assert out["ok"] is False and out["need_crop"] is True


def test_outside_objects_need_a_crop():
    out = P.page_bounds({"content_ratio": 0.8, "extras": ["جزء من المكتب"]})
    assert out["ok"] is False and out["extras"] == ["جزء من المكتب"]


def test_clean_page_bounds_pass():
    assert P.page_bounds({"content_ratio": 0.8})["ok"] is True


def test_page_bounds_need_meta():
    assert P.page_bounds({})["ok"] is False


def test_a_straight_page_needs_no_rotation():
    assert P.deskew(0.2)["rotate"] == 0.0


def test_a_small_tilt_is_corrected():
    assert P.deskew(4)["rotate"] == -4.0


def test_a_big_tilt_is_refused():
    out = P.deskew(30)
    assert out["ok"] is False and out["rotate"] is None


def test_an_upright_page_is_detected():
    assert P.detect_rotation({"orientation": 0})["upside_down"] is False


def test_an_upside_down_page_is_rotated():
    out = P.detect_rotation({"orientation": 180})
    assert out["upside_down"] is True and out["rotate"] == 180


def test_a_sideways_page_gets_its_rotation():
    assert P.detect_rotation({"orientation": 90})["rotate"] == 270


def test_rotation_needs_meta():
    assert P.detect_rotation({})["ok"] is False


def test_a_blurry_page_is_not_processed():
    out = P.readability_score({"readability": 0.3})
    assert out["process"] is False and "صوّر تاني" in out["ask"]


def test_a_readable_page_is_processed():
    assert P.readability_score({"readability": 0.9})["process"] is True


def test_readability_needs_meta():
    assert P.readability_score({})["ok"] is False


def test_weak_regions_get_local_contrast():
    out = P.local_contrast([{"contrast": 0.8}, {"contrast": 0.2}])
    assert out["ok"] is False and out["weak"] == 1


def test_even_contrast_passes():
    assert P.local_contrast([{"contrast": 0.8}, {"contrast": 0.7}])["ok"] is True


def test_contrast_needs_regions():
    assert P.local_contrast([])["ok"] is False


def test_the_original_is_kept_beside_the_derived_copy():
    out = P.keep_original({"original_path": "/a.jpg", "derived_path": "/a-fixed.jpg"})
    assert out["ok"] is True and out["original"] == "/a.jpg"


def test_an_image_without_an_original_is_refused():
    assert P.keep_original({"derived_path": "/a-fixed.jpg"})["ok"] is False


def test_no_image_fails():
    assert P.keep_original({})["ok"] is False


def test_a_page_with_three_regions_lists_them():
    out = P.multi_region({"main": "المتن", "side": "شرح جانبي", "footer": "حاشية"})
    assert out["ok"] is True and set(out["regions"]) == {"main", "side", "footer"}


def test_a_page_without_a_main_text_is_refused():
    assert P.multi_region({"side": "شرح"})["ok"] is False


def test_margin_notes_are_extracted():
    out = P.extract_margins(["ملاحظة ١", "ملاحظة ٢"])
    assert out["count"] == 2


def test_no_margin_notes_fails():
    assert P.extract_margins([])["ok"] is False


def test_manual_numbering_is_detected():
    out = P.manual_numbering("١) الشرط الأول ٢) الشرط التاني")
    assert out["ok"] is True and out["count"] == 2


def test_text_without_numbering_is_reported():
    out = P.manual_numbering("الوضوء شرط لصحة الصلاة")
    assert out["items"] == []


def test_numbering_needs_text():
    assert P.manual_numbering("")["ok"] is False


def test_handwriting_shapes_are_collected():
    out = P.personal_handwriting([{"letter": "س", "shape": "a"}, {"letter": "س", "shape": "b"}])
    assert out["ok"] is True and out["ambiguous"] == ["س"]


def test_stable_handwriting_passes():
    out = P.personal_handwriting([{"letter": "س", "shape": "a"}, {"letter": "س", "shape": "a"}])
    assert out["ambiguous"] == []


def test_handwriting_needs_samples():
    assert P.personal_handwriting([])["ok"] is False


def test_repeated_ocr_errors_are_found():
    out = P.ocr_corrections_log([{"wrong": "الصاد", "right": "الصاد"}, {"wrong": "ص", "right": "س"},
                                  {"wrong": "ص", "right": "س"}])
    assert out["repeated"][0]["times"] == 2


def test_a_single_correction_is_not_a_pattern():
    out = P.ocr_corrections_log([{"wrong": "ص", "right": "س"}])
    assert out["repeated"] == []


def test_no_corrections_fails():
    assert P.ocr_corrections_log([])["ok"] is False


def test_lost_diacritics_are_refused():
    out = P.preserve_diacritics("كَتَبَ", "كتب")
    assert out["ok"] is False and out["lost"] == 3


def test_partial_diacritic_loss_is_counted():
    out = P.preserve_diacritics("كَتَبَ", "كَتب")
    # الأصل فيه ٣ حركات، والنص المطبَّع فيه واحدة
    assert out["ok"] is False and out["lost"] == 2


def test_preserved_diacritics_pass():
    assert P.preserve_diacritics("كَتَبَ", "كَتَبَ")["ok"] is True


def test_mixed_numeral_systems_are_flagged():
    out = P.arabic_indic_numbers("السؤال ١ ورقم 2")
    assert out["ok"] is False and out["indian"] == 1 and out["latin"] == 1


def test_a_single_numeral_system_passes():
    assert P.arabic_indic_numbers("السؤال ١ والسؤال ٢")["ok"] is True


def test_numbers_need_text():
    assert P.arabic_indic_numbers("")["ok"] is False


def test_fractions_are_protected():
    out = P.protect_fractions("النسبة 3/4 من الدرجة")
    assert out["ok"] is True and "⁄" in out["text"]


def test_text_without_fractions_passes():
    assert P.protect_fractions("لا كسور هنا")["fractions"] == []


def test_fractions_need_text():
    assert P.protect_fractions("")["ok"] is False

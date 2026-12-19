from kemet_ext import booklet_vs_book as C


def test_two_definitions_show_agreement_and_difference():
    out = C.compare_definitions("الوضوء استعمال ماء طهور", "الوضوء غسل أعضاء بماء")
    assert out["ok"] is True and out["agreement"] and out["difference"]


def test_the_book_definition_is_never_replaced():
    out = C.compare_definitions("تعريف الكتاب", "تعريف الملزمة")
    assert out["replace_book"] is False and out["book"] == "تعريف الكتاب"


def test_comparing_needs_both_definitions():
    assert C.compare_definitions("تعريف", "")["ok"] is False


def test_a_wording_difference_is_not_a_contradiction():
    out = C.diff_kind("صياغة")
    assert out["is_contradiction"] is False


def test_a_possible_contradiction_is_flagged():
    assert C.diff_kind("تناقض محتمل")["is_contradiction"] is True


def test_the_difference_carries_both_positions():
    out = C.diff_kind("إضافة", "ص ١٢", "ص ٤")
    assert out["book_place"] == "ص ١٢" and out["booklet_place"] == "ص ٤"


def test_an_unknown_difference_kind_is_refused():
    assert C.diff_kind("خطأ")["ok"] is False


def test_both_texts_are_shown_side_by_side_with_pages():
    out = C.side_by_side("نص الكتاب", "نص الملزمة", "١٢", "٤")
    assert out["layout"] == "جنبًا إلى جنب" and out["book"]["page"] == "١٢"


def test_side_by_side_needs_both_texts():
    assert C.side_by_side("نص", "")["ok"] is False


def test_priority_points_to_teacher_and_official_reference():
    out = C.priority_reference("نص الكتاب", "نص الملزمة")
    assert "توجيهات المدرس" in out["notice"] and out["invented_preference"] is False


def test_priority_needs_both_texts():
    assert C.priority_reference("نص", "")["ok"] is False


def test_an_inquiry_card_links_both_positions():
    out = C.inquiry_card("الكتاب ص ١٢", "الملزمة ص ٤")
    assert out["state"] == "لم يُسأل" and out["book_place"] == "الكتاب ص ١٢"


def test_an_inquiry_card_needs_both_positions():
    assert C.inquiry_card("الكتاب ص ١٢", "")["ok"] is False


def test_the_teachers_answer_is_recorded_with_its_date():
    card = C.inquiry_card("أ", "ب")
    out = C.teacher_answer(card, "الملزمة أولى هنا", "السبت")
    assert out["state"] == "أجاب المدرس" and out["date"] == "السبت"


def test_audio_recording_needs_consent():
    card = C.inquiry_card("أ", "ب")
    out = C.teacher_answer(card, "جواب", "السبت", consent=False)
    assert out["audio_consent"] is False


def test_an_answer_without_a_card_is_refused():
    assert C.teacher_answer({}, "جواب", "السبت")["ok"] is False


def test_a_curriculum_paragraph_is_memorised_verbatim():
    out = C.paragraph_kind("نص مقرر")
    assert out["memorize_verbatim"] is True and out["teacher_decides"] is True


def test_an_explanatory_paragraph_is_not_memorised_verbatim():
    assert C.paragraph_kind("شرح توضيحي")["memorize_verbatim"] is False


def test_an_unknown_paragraph_kind_is_refused():
    assert C.paragraph_kind("حاشية")["ok"] is False


def test_an_expansion_is_linked_to_its_official_paragraph():
    out = C.expansion_link("تفصيل الملزمة", "فقرة الكتاب")
    assert out["outside_curriculum"] is False


def test_expansion_linking_needs_both_paragraphs():
    assert C.expansion_link("تفصيل", "")["ok"] is False


def test_the_teachers_review_order_is_shown_before_starting():
    out = C.priority_order("أستاذ محمود", ["الوحدات ١-٢", "ثم ٣"])
    assert out["show_before_review"] is True and len(out["order"]) == 2


def test_a_review_order_needs_its_teacher():
    assert C.priority_order("", ["١"])["ok"] is False


def test_an_announced_removal_needs_its_announcement():
    assert C.removal_state(True, "")["ok"] is False


def test_an_announced_removal_is_recorded():
    out = C.removal_state(True, "إعلان الحصة")
    assert out["removed"] is True and out["place"] == "إعلان الحصة"


def test_an_absent_topic_is_only_uncovered():
    out = C.removal_state(False)
    assert out["removed"] is False and out["status"] == "غير مغطى في الملزمة"


def test_unmatchable_paragraphs_are_listed_without_guessed_links():
    out = C.unmatchable(["فقرة بلا مقابل"])
    assert out["unmatched"] == ["فقرة بلا مقابل"] and out["guessed_links"] is False


def test_unmatchable_needs_paragraphs():
    assert C.unmatchable([])["ok"] is False


def test_study_type_comes_from_the_teachers_instruction():
    out = C.study_priority("حفظ", "هذا الجزء للحفظ")
    assert out["from_instruction"] is True and out["inferred_from_wording"] is False


def test_study_type_is_not_inferred_from_the_wording():
    out = C.study_priority("فهم")
    assert out["from_instruction"] is False and out["inferred_from_wording"] is False


def test_an_unknown_study_type_is_refused():
    assert C.study_priority("مراجعة")["ok"] is False


def test_topics_only_in_the_booklet_are_listed():
    out = C.booklet_only_topics(["الطهارة", "موضوع زائد"], ["الطهارة"])
    assert out["extra"] == ["موضوع زائد"] and out["needs_teacher_scope"] is True


def test_book_topics_without_a_booklet_match_are_uncovered():
    out = C.uncovered_book_topics(["الطهارة", "الصلاة"], ["الطهارة"])
    assert out["uncovered"] == ["الصلاة"] and out["call_removed"] is False


def test_uncovered_topics_need_book_titles():
    assert C.uncovered_book_topics([], ["الطهارة"])["ok"] is False


def test_a_summary_paragraph_keeps_its_source_and_page():
    out = C.summary_source("فقرة ملخصة", "الملزمة", "٤")
    assert out["source"] == "الملزمة" and out["page"] == "٤"


def test_a_summary_paragraph_needs_its_source():
    assert C.summary_source("فقرة", "")["ok"] is False


def test_wording_that_omits_reference_terms_is_flagged():
    out = C.wording_check("الوضوء غسل أعضاء", ["الوضوء", "ماء طهور"])
    assert out["aligned"] is False and out["missing_terms"] == ["ماء طهور"]


def test_wording_using_the_reference_terms_is_aligned():
    out = C.wording_check("الوضوء استعمال ماء طهور", ["الوضوء", "ماء طهور"])
    assert out["aligned"] is True


def test_wording_check_needs_reference_terms():
    assert C.wording_check("نص", [])["ok"] is False


def test_coverage_is_a_percentage_with_unlinked_topics():
    out = C.coverage_indicator(["الطهارة"], ["الطهارة", "الصلاة", "الزكاة", "الصوم"])
    assert out["percent"] == 25 and len(out["unlinked"]) == 3


def test_coverage_needs_book_topics():
    assert C.coverage_indicator(["الطهارة"], [])["ok"] is False

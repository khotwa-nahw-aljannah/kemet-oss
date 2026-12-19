from kemet_ext import ocr_index as O


def test_shadow_and_contrast():
    bad = O.shadow_removal([{"area_pct": 30, "contrast": 0.2}])
    assert bad["ok"] is False and bad["bad"] == 1
    assert O.shadow_removal([{"area_pct": 5, "contrast": 0.8}])["ok"] is True
    assert O.shadow_removal([])["ok"] is False
    assert O.ink_paper_separation(0.7)["ok"] is True
    assert O.ink_paper_separation(0.2)["ok"] is False
    assert O.ink_paper_separation(2)["ok"] is False


def test_boxed_definition():
    assert O.boxed_definition("تعريف", True)["boxed"] is True
    assert O.boxed_definition("", True)["ok"] is False
    assert O.boxed_definition("نص", False)["found"] is True


def test_side_marks_and_interlinear():
    out = O.side_marks(["*", "!"])
    assert out["found"]["*"] == "مراجعة" and out["found"]["!"] == "مهم"
    assert O.side_marks([])["found"] == {}
    assert O.interlinear_addition("سطر", "زيادة", True)["separate"] is False
    assert O.interlinear_addition("سطر", "زيادة", False)["separate"] is True
    assert O.interlinear_addition("", "زيادة", False)["ok"] is False


def test_arabic_letter_endings():
    assert O.alef_maqsura("هدى")["form"] == "ألف مقصورة"
    assert O.alef_maqsura("هدى")["normalized"] == "هدا"
    assert O.alef_maqsura("بيت")["form"] is None
    assert O.ta_marbuta("مدرسة", "مدرسه")["ok"] is False
    assert O.ta_marbuta("مدرسة", "مدرسة")["ok"] is True
    assert O.ta_marbuta("كتاب")["applies"] is False


def test_letter_forms_and_arrow():
    assert O.letter_forms("ب", "وسط")["form"] == "ـبـ"
    assert O.letter_forms("ب", "غريب")["ok"] is False
    assert O.arrow_symbol(True)["found"] is True
    assert O.arrow_symbol(False)["ok"] is False


def test_unresolved_and_duplicates():
    out = O.unresolved_words(["كلمة", "تانية"])
    assert len(out["unresolved"]) == 2 and "اكتبها صح" in out["ask"]
    assert O.unresolved_words([])["unresolved"] == []
    dup = O.duplicate_from_shadow([{"word": "العلم", "pos": 10}, {"word": "العلم", "pos": 11}])
    assert dup["ok"] is False and dup["duplicate"] == ["العلم"]
    assert O.duplicate_from_shadow([{"word": "العلم", "pos": 10}])["ok"] is True


def test_index_pages_not_pdf():
    out = O.index_pages_not_pdf(["p1", "p2"])
    assert len(out["indexed"]) == 2 and out["indexed"][0]["page"] == 1
    assert O.index_pages_not_pdf([])["ok"] is False


def test_page_vs_question_number():
    assert O.page_vs_question_number("12", "12")["ambiguous"] is True
    assert O.page_vs_question_number("12", "3")["ambiguous"] is False


def test_lesson_start():
    assert O.lesson_start({"title": "الدرس الأول"})["start"] == "الدرس الأول"
    weak = O.lesson_start({"first_line": "بسم الله"})
    assert weak["weak"] is True
    assert O.lesson_start({})["ok"] is False


def test_searches():
    assert O.synonym_search("العلم", "العلم نور")["found"] is True
    assert O.synonym_search("الجهل", "العلم نور")["found"] is False
    assert O.margin_search("تعليق", "هامش", ["تعليق ١"])["matches"] == ["تعليق ١"]
    assert O.margin_search("تعليق", "جوانب", [])["ok"] is False
    tables = [{"caption": "جدول الأفعال"}]
    assert O.table_search("الأفعال", tables)["found"]
    assert O.table_search("الفقه", tables)["found"] == []
    items = [{"kind": "تعريف", "text": "الفاعل من فعل"}, {"kind": "مثال", "text": "الفاعل هنا"}]
    assert len(O.definition_search("الفاعل", items)["definitions"]) == 1
    reasons = [{"text": "لأن الفاعل مرفوع"}]
    assert len(O.reason_search("الفاعل", reasons)["reasons"]) == 1
    comps = [{"text": "الفرق بين الفاعل والمفعول"}]
    assert len(O.comparison_search("الفاعل", comps)["comparisons"]) == 1


def test_sketch_match():
    out = O.sketch_match(["دائرة", "سهم"], ["دائرة", "سهم", "مربع"])
    assert out["match"] is True and out["score"] == 0.67
    assert O.sketch_match(["دائرة"], ["مربع"])["match"] is False
    assert O.sketch_match([], [])["ok"] is False


def test_links_and_notes():
    assert O.link_teacher_correction("a1", "صحّح")["attempt"] == "a1"
    assert O.link_teacher_correction("", "x")["ok"] is False
    assert len(O.note_multi_lesson("قاعدة", ["درس١", "درس٢"])["lessons"]) == 2
    assert O.note_multi_lesson("قاعدة", [])["ok"] is False
    assert O.note_answers_question("الفاعل مرفوع", "ما حكم الفاعل؟")["linked"] is True
    assert O.note_answers_question("المفعول منصوب", "ما حكم الفاعل؟")["linked"] is False
    assert O.note_two_sources("شرح", ["كراسة", "كتاب"])["sources"] == ["كراسة", "كتاب"]
    assert O.note_two_sources("شرح", ["كراسة"])["ok"] is False


def test_wrong_page_and_source_shift():
    assert O.wrong_page_link("12", "12")["ok"] is True
    assert O.wrong_page_link("12", "13")["ok"] is False
    out = O.source_shift("ملاحظة", "ص١٢", "ص١٣")
    assert out["shifted"] is True and out["history"] == ["ص١٢", "ص١٣"]
    assert O.source_shift("ملاحظة", "ص١٢", "ص١٢")["shifted"] is False


def test_attachments():
    assert O.page_voice_note("ص١", "rec1")["audio"] == "rec1"
    assert O.page_voice_note("", "rec1")["ok"] is False
    assert O.board_photo_to_page("img1", "ص١")["page"] == "ص١"
    assert O.footnote_number("(١) قال", "١")["ok"] is True
    assert O.footnote_number("قال", "١")["ok"] is False


def test_header_sidebar_drawing():
    assert O.header_vs_body("الباب الأول", "الباب الأول: المتن")["ok"] is False
    assert O.header_vs_body("الباب الأول", "نص المتن")["ok"] is True
    assert O.sidebar_order("صندوق", "فقرة", "بعد")["ok"] is True
    assert O.sidebar_order("صندوق", "فقرة", "قبل")["ok"] is False
    assert O.sidebar_order("صندوق", "فقرة", "فوق")["ok"] is False
    assert O.drawing_only_page(5, True)["by"] == "رسم"
    assert O.drawing_only_page(5, False)["ok"] is False
    assert O.drawing_only_page(100, False)["by"] == "نص"

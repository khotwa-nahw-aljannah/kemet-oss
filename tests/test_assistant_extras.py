from kemet_ext import assistant_extras as X


def test_library_compare_needs_criteria():
    assert X.compare_libraries("requests", "httpx", [])["ok"] is False
    out = X.compare_libraries("requests", "httpx", ["السرعة", "الدعم"])
    assert out["ok"] is True and len(out["rows"]) == 2
    assert out["rows"][0]["first"] == "مش متأكد"


def test_library_compare_needs_two_names():
    assert X.compare_libraries("requests", "", ["x"])["ok"] is False


def test_palette_returns_five_hex_colors():
    out = X.palette("#3366CC")
    assert out["ok"] is True and len(out["colors"]) == 5
    assert all(c.startswith("#") and len(c) == 7 for c in out["colors"])


def test_palette_rejects_bad_input():
    assert X.palette("أزرق")["ok"] is False
    assert X.palette("#3366CC", "غامق")["ok"] is False


def test_palette_schemes_differ():
    assert X.palette("#3366CC", "متضاد")["colors"] != X.palette("#3366CC", "تناظري")["colors"]


def test_explain_io_needs_both_sides():
    assert X.explain_io("برنامج", ["اسم"], [])["ok"] is False
    out = X.explain_io("برنامج الحضور", ["اسم الطالب"], ["قائمة الحاضرين"])
    assert out["ok"] is True and out["outputs"] == ["قائمة الحاضرين"]


def test_clarify_question_flags_vague_words():
    out = X.clarify_question("هو الحاجة دي كذا؟")
    assert out["clear"] is False and "حاجة" in out["vague_words"]


def test_clarify_question_passes_clear_question():
    out = X.clarify_question("اشرح لي شروط صحة الصلاة في المذهب الشافعي")
    assert out["clear"] is True


def test_clarify_question_rejects_empty():
    assert X.clarify_question("")["ok"] is False


def test_compare_types_builds_rows():
    out = X.compare_types(["int", "dict"])
    assert out["ok"] is True and out["rows"][1]["name"] == "قاموس"


def test_compare_types_refuses_unknown():
    assert X.compare_types(["int", "قائمة مركبة"])["ok"] is False


def test_title_ideas_filters_long_and_hype():
    out = X.title_ideas("الطهارة", ["الطهارة في الفقه", "أخطر سر في الطهارة",
                                    "الطهارة وشروطها وأحكامها الكاملة في المذهب الشافعي المعتمد عند الفقهاء"])
    assert out["titles"] == ["الطهارة في الفقه"]
    assert len(out["rejected"]) == 2


def test_title_ideas_needs_candidates():
    assert X.title_ideas("الطهارة", [])["ok"] is False


def test_card_brief_checks_length_and_kind():
    assert X.card_brief("بطاقة", "نص")["ok"] is True
    assert X.card_brief("بوستر", "نص")["ok"] is False
    assert X.card_brief("بطاقة", "ا" * 80)["ok"] is False


def test_read_program_output_detects_error_and_shape():
    assert X.read_program_output("Traceback: KeyError")["is_error"] is True
    assert X.read_program_output("[1, 2, 3]")["shape"] == "قائمة"
    assert X.read_program_output("42")["shape"] == "رقم"
    assert X.read_program_output("")["ok"] is False


def test_visual_elements_caps_at_three():
    assert X.visual_elements("المسجد", ["هلال", "قوس", "نجمة", "زخرفة"])["ok"] is False
    out = X.visual_elements("المسجد", ["هلال", "قوس"])
    assert out["ok"] is True


def test_visual_elements_rejects_text_heavy_element():
    out = X.visual_elements("المسجد", ["فقرة كلام طويلة جدا عن المسجد وأحكامه"])
    assert out["ok"] is False and out["text_heavy"]


def test_availability_unknown_without_source():
    out = X.availability_check("Tesseract")
    assert out["known"] is False
    assert "مش متأكد" in out["verdict"]


def test_availability_confirms_with_source_and_date():
    out = X.availability_check("Tesseract", "صفحة المشروع", "2026-12-14", True)
    assert out["known"] is True and out["free"] is True

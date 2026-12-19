from kemet_ext import study_basics_plus as B


def test_dimensional_analysis_known_and_unknown():
    assert B.dimensional_analysis("القوة")["unit"] == "نيوتن"
    assert B.dimensional_analysis("اللزوجة")["known"] is False
    assert B.dimensional_analysis("")["ok"] is False


def test_question_bank_rejects_without_subject():
    out = B.question_bank([{"text": "س١", "subject": "نحو"},
                           {"text": "س٢"}])
    assert len(out["questions"]) == 1 and out["rejected"] == ["س٢"]


def test_given_first_requires_givens_and_required():
    assert B.given_first("مسألة")["missing"] == "المعطيات"
    assert B.given_first("مسألة", ["٣ م"])["missing"] == "المطلوب"
    out = B.given_first("مسألة", ["٣ م"], "الزمن")
    assert out["ready"] is True


def test_section_headings_splits():
    out = B.section_headings(" ".join(["كلمة"] * 60), 25)
    assert len(out["sections"]) == 3
    assert B.section_headings("نص", 5)["ok"] is False


def test_tafsir_review_needs_cause_and_source():
    out = B.tafsir_review("آية")
    assert out["complete"] is False and len(out["missing"]) == 2
    ok = B.tafsir_review("آية", "سبب النزول", "صحيح البخاري")
    assert ok["complete"] is True


def test_single_command_answer_flags_preamble():
    out = B.single_command_answer("احسب", "بالتأكيد، الناتج ٥")
    assert out["preamble"] and out["clean"] is False


def test_boundary_declaration_low_confidence():
    out = B.boundary_declaration(0.4)
    assert out["sure"] is False and "مش متأكد" in out["statement"]
    assert B.boundary_declaration(1.5)["ok"] is False


def test_next_step_one_limits_length():
    out = B.next_step_one("إجابة", "راجع القاعدة")
    assert out["simple"] is True
    assert B.next_step_one("إجابة")["next"] == "خطوة واحدة صغيرة"


def test_transparency_notice():
    out = B.transparency_notice(True, ["٢٠ طلب/ساعة"])
    assert "مجانية" in out["notice"]
    assert B.transparency_notice(False)["ok"] is False


def test_search_transparency():
    assert B.search_transparency(True)["live"] is True
    assert "مفيش بحث حيّ" in B.search_transparency(False, "مفيش اتصال")["notice"]


def test_five_question_summary_due():
    assert B.five_question_summary(10)["due"] is True
    assert B.five_question_summary(7)["due"] is False
    assert B.five_question_summary(-1)["ok"] is False


def test_praise_correct_first_order():
    out = B.praise_correct_first("محاولة", ["التعريف صح"])
    assert "الصح أولًا" in out["order"]


def test_exercise_reason_requires_why():
    assert "why" not in B.exercise_reason("تمرين")
    assert B.exercise_reason("تمرين", "لأنه بيقوي الضعف")["ok"] is True


def test_missing_input_question_asks():
    out = B.missing_input_question("مسألة", ["الزمن"])
    assert "الزمن" in out["ask"] and "مخترع" in out["rule"]
    assert B.missing_input_question("مسألة", [])["ask"] is None


def test_short_encouragement():
    out = B.short_encouragement("مراجعة الفصل")
    assert "مراجعة الفصل" in out["message"]
    assert B.short_encouragement("")["ok"] is False

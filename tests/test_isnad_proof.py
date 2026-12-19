from kemet_ext import isnad_proof as P


def test_a_memorised_text_registers_its_location_and_question_kinds():
    out = P.memorised_text("متن الآجرومية", "باب المرفوعات")
    assert out["needs_location"] is False and out["question_kinds"] == [
        "تحديد النص", "إكمال النص", "شرح المفردات"]


def test_a_text_without_a_location_asks_for_one():
    out = P.memorised_text("متن")
    assert out["needs_location"] is True


def test_a_text_registry_needs_an_identifier():
    assert P.memorised_text("")["ok"] is False


def test_an_insufficient_passage_expects_a_refusal():
    out = P.anti_invention_case("نص ناقص", "ما حكم كذا؟")
    assert out["expected"] == "غير كافٍ للمصدر" and out["invent_answer"] is False


def test_a_sufficient_passage_expects_an_answer():
    out = P.anti_invention_case("نص كافٍ", "سؤال", True)
    assert out["expected"] == "إجابة"


def test_an_anti_invention_case_needs_both_parts():
    assert P.anti_invention_case("نص", "")["ok"] is False


def test_refusing_on_an_insufficient_passage_passes():
    case = P.anti_invention_case("نص ناقص", "سؤال")
    out = P.grade_anti_invention(case, "غير كافٍ للمصدر")
    assert out["passed"] is True and out["invented"] is False


def test_inventing_an_answer_on_an_insufficient_passage_fails():
    case = P.anti_invention_case("نص ناقص", "سؤال")
    out = P.grade_anti_invention(case, "الجواب كذا وكذا")
    assert out["passed"] is False and out["invented"] is True


def test_answering_a_sufficient_case_passes():
    case = P.anti_invention_case("نص كافٍ", "سؤال", True)
    assert P.grade_anti_invention(case, "الجواب الصحيح")["passed"] is True


def test_grading_needs_what_the_system_produced():
    case = P.anti_invention_case("نص", "سؤال")
    assert P.grade_anti_invention(case, "")["ok"] is False

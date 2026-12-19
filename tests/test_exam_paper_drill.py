from kemet_ext import exam_paper_drill as P


def test_paper_analysis_totals_and_heaviest():
    out = P.paper_analysis([{"kind": "مقالي", "marks": 20}, {"kind": "اختيار", "marks": 5}])
    assert out["total_marks"] == 25 and out["heaviest"] == "مقالي"
    assert P.paper_analysis([])["ok"] is False


def test_choose_question_prefers_best_return():
    out = P.choose_question([{"name": "طويل", "minutes": 20, "marks": 10},
                             {"name": "قصير", "minutes": 5, "marks": 10}], 10)
    assert out["choice"]["question"] == "قصير"


def test_choose_question_when_nothing_fits():
    out = P.choose_question([{"name": "طويل", "minutes": 40, "marks": 10}], 10)
    assert out["choice"] is None
    assert P.choose_question([], 10)["ok"] is False


def test_answer_sheet_review_lists_empty_sections():
    out = P.answer_sheet_review([{"name": "أ", "answered": True},
                                 {"name": "ب", "answered": False}])
    assert out["empty"] == ["ب"]


def test_read_instructions_reports_missed_items():
    out = P.read_instructions("اكتب بخط واضح واذكر الدليل", ["خط واضح", "الدليل", "الترقيم"])
    assert out["missing"] == ["الترقيم"]


def test_sheet_drill_flags_missing_steps():
    out = P.sheet_drill(["الترويسة", "الإجابة"])
    assert "رقم السؤال" in out["missing"] and "المراجعة" in out["missing"]


def test_personal_data_check_lists_missing_fields():
    out = P.personal_data_check({"الاسم": "أحمد", "الصف": "الثالث"})
    assert out["missing"] == ["الشعبة", "رقم الجلوس"]


def test_sheet_simulator_divides_time():
    out = P.sheet_simulator(5, 60)
    assert out["per_question"] == 12.0
    assert P.sheet_simulator(0, 60)["ok"] is False


def test_misleading_question_finds_constraint():
    out = P.misleading_question("اذكر كل الشروط إلا الشرط الأول")
    assert "إلا" in out["markers"]
    assert P.misleading_question("سؤال بسيط", "إلا")["ok"] is False

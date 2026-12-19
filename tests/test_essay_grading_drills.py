from kemet_ext import essay_grading_drills as G


def test_answer_court_holds_without_evidence():
    out = G.answer_court("حكمي صح")
    assert out["ruling"] == "مؤجل"


def test_answer_court_gives_student_win_when_no_rebuttal():
    out = G.answer_court("حكمي صح", "الدليل من صفحة ١٢")
    assert out["ruling"] == "للطالب"


def test_answer_court_escalates_when_both_sides():
    out = G.answer_court("حكمي صح", "دليل", "المرجع يقول غير كده")
    assert "بشرية" in out["ruling"]


def test_grader_error_bank_counts_kinds():
    out = G.grader_error_bank([{"kind": "خصم زائد"}, {"kind": "خصم زائد"},
                               {"kind": "قبول خاطئ"}])
    assert out["top"] == "خصم زائد" and out["by_kind"]["خصم زائد"] == 2


def test_oral_surprise_timing():
    out = G.oral_surprise(["س١", "س٢"], 2)
    assert out["seconds_each"] == 60.0
    assert G.oral_surprise([])["ok"] is False


def test_incomplete_answer_lists_missing():
    out = G.incomplete_answer("الحكم كذا", ["الحكم", "الدليل"])
    assert out["missing"] == ["الدليل"]


def test_grader_instructions_extract_steps_and_marks():
    out = G.grader_instructions("خصم ٢ درجة على النقص. راجع الدليل")
    assert len(out["steps"]) == 2 and out["marks"]


def test_sheet_management_plan():
    out = G.sheet_management(4, 90)
    assert len(out["plan"]) == 3
    assert G.sheet_management(0, 90)["ok"] is False


def test_defend_answer_requires_evidence():
    out = G.defend_answer("إجابتي صح", ["لأني فاهمها"])
    assert out["supported"] == []
    out2 = G.defend_answer("إجابتي صح", ["الدليل من النص"])
    assert out2["supported"]


def test_oral_committee_matches_answers():
    assert G.oral_committee(["س١"], ["ج١"])["ok"] is True
    assert G.oral_committee(["س١"], ["ج١", "ج٢"])["ok"] is False


def test_winding_answer_flags_filler():
    long = "من المعروف أن " + "كلمة " * 100
    assert G.winding_answer(long, 80)["winding"] is True
    assert G.winding_answer("الحكم كذا", 80)["winding"] is False


def test_solution_order_detects_markers():
    assert G.solution_order(["أولًا نكتب", "ثم نحسب"])["marked"] == 2
    assert G.solution_order(["خطوة"])["ok"] is False


def test_appeal_review_records_change():
    out = G.appeal_review("الخصم غلط", 5, 7)
    assert out["changed"] is True and "السبب" in out["verdict"]
    assert G.appeal_review("الخصم غلط")["decided"] is False

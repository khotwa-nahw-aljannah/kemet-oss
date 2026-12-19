from kemet_ext import study_services as S


def test_keywords_counts_and_filters_stopwords():
    out = S.keywords("الطهارة شرط في صحة الصلاة والطهارة تسبق الصلاة")
    words = [k["word"] for k in out["keywords"]]
    assert "الطهارة" in words and "في" not in words
    assert S.keywords("")["ok"] is False


def test_trace_variables_order():
    out = S.trace_variables("x = 1\ny = x + 2")
    assert [s["var"] for s in out["steps"]] == ["x", "y"]


def test_code_change_impact_finds_users():
    out = S.code_change_impact("x = 1\nprint(x)\ny = x", "x")
    assert out["used_at"] == [2, 3]


def test_logic_errors_detects_assignment_in_condition():
    out = S.logic_errors("if x = 5:\n    pass")
    assert "مقارنة بـ = بدل ==" in out["flags"]


def test_logic_errors_clean_code():
    out = S.logic_errors("for i in range(3):\n    print(i)")
    assert out["clean"] is True


def test_text_diagram_boxes():
    out = S.text_diagram(["أول", "ثاني"])
    assert out["diagram"].count("+") == 4
    assert S.text_diagram([])["ok"] is False


def test_mobile_format_bullets():
    out = S.mobile_format("أول جملة. تاني جملة.")
    assert len(out["bullets"]) == 2
    assert S.mobile_format("نص", 10)["ok"] is False


def test_eliminate_options_marks_first_kept():
    out = S.eliminate_options("ما الحكم؟", ["أ", "ب", "ج"])
    assert out["options"][0]["action"] == "يفضل"
    assert out["options"][1]["reason"]


def test_notes_to_points():
    out = S.notes_to_points(["النية شرط", "التراب مطهر"])
    assert out["points"][0].endswith(".")
    assert S.notes_to_points([])["ok"] is False


def test_one_sentence_summary_picks_longest():
    out = S.one_sentence_summary("قصير. الجملة الأطول فيها فكرة أوضح وأكتر تفصيلا.")
    assert out["summary"].startswith("الجملة الأطول")


def test_four_stage_lesson_stages():
    out = S.four_stage_lesson("الطهارة", 40)
    assert len(out["stages"]) == 4 and out["stages"][0]["minutes"] == 10
    assert S.four_stage_lesson("الطهارة", 10)["ok"] is False

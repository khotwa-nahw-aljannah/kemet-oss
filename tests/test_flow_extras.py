from kemet_ext import flow_extras as F


def test_grading_gate_blocks_deduction_for_wording():
    out = F.grading_expression_gate("الطالب مجتهد", "التلميذ مجتهد", same_meaning=True)
    assert out["deduct"] is False and "ممنوع الخصم" in out["verdict"]
    diff = F.grading_expression_gate("الطالب مجتهد", "الطالب كسول")
    assert diff["deduct"] is None and "ما تخصمش" in diff["rule"]
    assert F.grading_expression_gate("", "شيء")["ok"] is False
    assert F.grading_expression_gate("نفس", "نفس")["deduct"] is False


def test_resume_upload_from_last_chunk():
    out = F.resume_upload(5, [1, 2])
    assert out["resume_from"] == 3 and out["remaining"] == [3, 4, 5]
    assert F.resume_upload(3, [1, 2, 3])["verdict"] == "الرفع كامل"
    assert F.resume_upload(3, [9])["ok"] is False
    assert F.resume_upload(0, [])["ok"] is False


def test_exam_series_close_pause():
    out = F.exam_series_close(5, 5, ["تعبان"])
    assert out["closed"] is True and out["pause"] and out["feelings"] == ["تعبان"]
    left = F.exam_series_close(3, 5)
    assert left["closed"] is False and left["left"] == 2
    assert F.exam_series_close("كثير", 5)["ok"] is False

from kemet_ext import exam_pressure as E


def test_grade_question_reply():
    assert E.grade_question_reply("٩٠")["reply"] == "جبت ٩٠"
    assert "بتتجمّع" in E.grade_question_reply(willing=False)["reply"]
    assert E.grade_question_reply()["ok"] is False


def test_unexpected_result():
    assert E.unexpected_result_reaction([])["handled"] == []
    out = E.unexpected_result_reaction(["شد حيلك"], "٦٠")
    assert len(out["handled"]) == 1 and "مش هي الحكم" in out["reply"]


def test_joke_as_distress():
    assert E.joke_as_distress(1)["flag"] is False
    assert E.joke_as_distress(4)["flag"] is True
    assert E.joke_as_distress("كثير")["ok"] is False


def test_minimizing():
    assert E.minimizing("أنا مكبر الموضوع")["minimizing"] is True
    assert E.minimizing("أنا زعلان")["minimizing"] is False
    urgent = E.minimizing("مش عايز أعيش")
    assert urgent["urgent"] is True and "مختص" in urgent["reply"]


def test_need_without_apology():
    out = E.need_without_apology("محتاج أرتاح ساعة")
    assert "ذنب" in out["rule"] and out["message"] == "محتاج أرتاح ساعة"
    assert E.need_without_apology("")["ok"] is False


def test_teacher_discouraging():
    out = E.teacher_discouraging("مستواك ضعيف")
    assert "مش حكم على قدرتك" in out["reply"] and out["step"]
    assert E.teacher_discouraging("")["ok"] is False


def test_focus_and_gloating():
    assert E.focus_fear()["plan"]
    assert "مش في إيدك" in E.others_gloating()["reply"]


def test_conflicting_advice():
    rows = [{"source": "مدرس", "advice": "ذاكر ٦ ساعات"},
            {"source": "أب", "advice": "ذاكر ١٠ ساعات"}]
    out = E.conflicting_advice(rows)
    assert out["conflict"] is True and set(out["by_source"]) == {"مدرس", "أب"}
    assert E.conflicting_advice([{"source": "أ", "advice": "نفس"}])["conflict"] is False
    assert E.conflicting_advice([])["ok"] is False


def test_changing_expectations():
    rows = [{"value": "٨٠"}, {"value": "٩٥"}]
    assert E.changing_expectations(rows)["changed"] is True
    assert E.changing_expectations([{"value": "٨٠"}])["changed"] is False
    assert E.changing_expectations([])["ok"] is False


def test_family_message_pressure():
    assert E.family_message_pressure(5, 30)["pressure"] is True
    assert E.family_message_pressure(1, 30)["pressure"] is False
    assert E.family_message_pressure(-1, 30)["ok"] is False


def test_success_definition():
    assert E.success_definition("")["ok"] is False
    assert E.success_definition("أفهم")["gap"] is None
    assert E.success_definition("أفهم", "أجيب ١٠٠")["gap"] is True
    assert E.success_definition("أفهم", "أفهم")["gap"] is False


def test_talking_to_teacher():
    out = E.talking_to_teacher_fear("خايف أبان غبي")
    assert "ممكن تشرحها" in out["message"]

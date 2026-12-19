from kemet_ext import memory_curve as M


def test_date_name_breaks():
    out = M.date_name_breaks("في ١٢٣٤ هجرية قال الشافعي")
    assert out["dates"] == 1 and out["names"] >= 1 and "فاصل" in out["rule"]
    assert M.date_name_breaks("")["ok"] is False


def test_equation_breaks():
    assert M.equation_breaks("2H2+O2", True, True)["ok"] is True
    bad = M.equation_breaks("2H2+O2", False, True)
    assert bad["ok"] is False and bad["missing"] == ["النواتج"]


def test_nested_memory():
    out = M.nested_memory(["أ", "ب", "ج"])
    assert len(out["pairs"]) == 2
    assert M.nested_memory(["أ"])["ok"] is False


def test_intervals():
    assert M.interval_by_length(50)["days"] == 1
    assert M.interval_by_length(300)["days"] == 3
    assert M.interval_by_length("كثير")["ok"] is False
    assert M.interval_by_density(2)["days"] == 1
    assert M.interval_by_density(10)["days"] == 1
    assert M.interval_by_retrieval_time(3)["days"] == 4
    assert M.interval_by_retrieval_time(30)["days"] == 1


def test_bedtime_review():
    items = [{"title": "أ", "effort": 5}, {"title": "ب", "effort": 20}]
    out = M.bedtime_review(items, 10)
    assert out["chosen"] == ["أ"] and out["used"] == 5
    assert M.bedtime_review([], 10)["ok"] is False


def test_recall_tests_generate():
    assert M.first_minute_test("نص")["test"]
    assert M.title_before_details("عنوان", ["تفصيل"])["order"][0] == "عنوان"
    assert "إيه السؤال" in M.reverse_question("باريس")["prompt"]
    assert "المصطلح" in M.term_from_definition("تعريف")["prompt"]
    masked = M.fill_blank_from_memory("العلم نور", ["نور"])
    assert "____" in masked["masked"]
    assert M.end_of_text_test("كلمة " * 10)["tail"]
    assert M.complete_phrase_test("العلم نور والجهل ظلام", 2)["given"] == "العلم نور"
    assert M.complete_phrase_test("نور", 2)["ok"] is False
    assert M.count_items_test(["أ", "ب"])["count"] == 2
    assert M.opposite_terms_test("الفرض", "السنة")["pair"] == ["الفرض", "السنة"]


def test_hide_answer():
    assert M.hide_answer_until_attempt(True)["reveal"] is True
    assert M.hide_answer_until_attempt(False, 3)["reveal"] is False
    assert M.hide_answer_until_attempt(False, 15)["reveal"] is True


def test_break_vs_weakness():
    out = M.break_vs_weakness(30, 0.9, 0.4)
    assert out["cause"] == "انقطاع"
    weak = M.break_vs_weakness(2, 0.9, 0.2)
    assert weak["cause"] == "ضعف حفظ"
    assert M.break_vs_weakness(2, 0.9, 0.85)["cause"] == "مستقر"


def test_recovery_and_vacation():
    assert M.recovery_curve("آية", True)["label"] == "مستعاد"
    assert M.recovery_curve("آية", False)["interval_days"] == 1
    assert M.recovery_curve("", True)["ok"] is False
    assert M.vacation_curve(0.9, 0.4)["restart"] is True
    assert M.vacation_curve(0.9, 0.85)["restart"] is False


def test_predict_next_review():
    assert M.predict_next_review(False, 0)["next_days"] == 1
    out = M.predict_next_review(True, 4)
    assert out["next_days"] == 5 and out["confidence"] == "مرتفع"
    assert M.predict_next_review(True, -1)["ok"] is False


def test_stability_compare():
    assert M.stability_compare(500, 100, 0.9, 0.5)["longer_more_stable"] is True
    assert M.stability_compare(500, 100, 0.5, 0.9)["longer_more_stable"] is False
    assert M.stability_compare(0, 100, 0.5, 0.9)["ok"] is False


def test_forgetting_and_opening_load():
    assert M.forgetting_after_recovery("آية", True)["next_days"] == 1
    assert M.forgetting_after_recovery("آية", False, 5)["next_days"] == 5
    assert M.forgetting_after_recovery("", True)["ok"] is False
    assert M.opening_task_load(5)["ok"] is True
    assert M.opening_task_load(30)["ok"] is False

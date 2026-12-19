from kemet_ext import visual_sources as V


def test_apparent_contradiction():
    assert V.apparent_contradiction("أ", "ب")["contradiction"] is None
    assert V.apparent_contradiction("أ", "ب", "سياق")["contradiction"] is False
    assert V.apparent_contradiction("أ", "أ", "سياق")["ok"] is False


def test_unstated_assumption():
    assert V.unstated_assumption("نص")["assumption"] is None
    assert V.unstated_assumption("نص", "افتراض")["assumption"] == "افتراض"
    assert V.unstated_assumption("")["ok"] is False


def test_classification_tree():
    out = V.classification_tree([{"node": "أ", "condition": "شرط"}])
    assert out["tree"]["أ"] == ["شرط"]
    assert V.classification_tree([{"node": "أ"}])["ok"] is False
    assert V.classification_tree([])["ok"] is False


def test_missing_step():
    assert V.missing_step(["أ", "ج"], ["أ", "ب", "ج"])["missing"] == ["ب"]
    assert V.missing_step(["أ", "ب"], ["أ", "ب"])["ok"] is True
    assert V.missing_step([], [])["ok"] is False


def test_title_vs_chart():
    assert V.title_vs_chart("عنوان", "محتوى", True)["ok"] is True
    assert V.title_vs_chart("عنوان", "محتوى", False)["ok"] is False
    assert V.title_vs_chart("", "محتوى")["ok"] is False


def test_reverse_question():
    out = V.reverse_table_question("سبب", "نتيجة")
    assert "النتيجة" in out["reverse"] and out["forward"]
    assert V.reverse_table_question("", "نتيجة")["ok"] is False


def test_change_one_value():
    out = V.change_one_value(10, 15)
    assert out["trend"] == "أعلى"
    assert V.change_one_value(10, 5)["trend"] == "أوطى"
    assert V.change_one_value(10, 10)["trend"] == "ثابت"
    assert V.change_one_value(10, 5, "عرضي")["ok"] is False


def test_stacked_columns():
    out = V.stacked_columns([{"value": 3}, {"value": 4}])
    assert out["total"] == 7
    assert V.stacked_columns([{"value": None}])["ok"] is False
    assert V.stacked_columns([])["ok"] is False


def test_historical_image():
    assert V.historical_image("مبنى", ["قبة", "مئذنة"])["ok"] is True
    assert V.historical_image("مبنى")["ok"] is False
    assert V.historical_image("", ["قبة"])["ok"] is False


def test_symmetry_and_before_after():
    assert V.symmetry_shortcut("شكل", True)["shortcut"] is True
    assert V.symmetry_shortcut("شكل", False)["shortcut"] is False
    out = V.before_after(["قبل", "بعد"])
    assert out["before"] == "قبل"
    assert V.before_after(["قبل"])["ok"] is False


def test_multi_branch():
    assert len(V.multi_branch_image(["نحو", "بلاغة"])["branches"]) == 2
    assert V.multi_branch_image(["نحو"])["ok"] is False


def test_image_limits():
    assert V.ask_text_instead(0.2)["ask_text"] is True
    assert V.ask_text_instead(0.9)["ask_text"] is False
    assert V.ask_text_instead(1.5)["ok"] is False
    assert V.shadow_notice([])["shadow"] is False
    assert V.shadow_notice(["الجملة التانية"])["shadow"] is True


def test_blur_vs_vague():
    assert V.blur_vs_vague(False, True)["cause"] == "الصورة"
    assert V.blur_vs_vague(True, False)["cause"] == "السؤال"
    assert V.blur_vs_vague(True, True)["cause"] is None


def test_ocr_delay_and_grading():
    assert V.ocr_delay(30)["notice"]
    assert V.ocr_delay(2)["notice"] is None
    assert V.ocr_delay(-1)["ok"] is False
    assert V.stop_grading(True)["grade"] is False
    assert V.stop_grading(False)["grade"] is True

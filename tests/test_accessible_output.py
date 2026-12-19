from kemet_ext import accessible_output as A


def test_strip_decorative():
    out = A.strip_decorative("**مهم** ★ جدا")
    assert "**" not in out["clean"] and out["removed"] > 0
    assert A.strip_decorative("")["ok"] is False


def test_early_notice():
    assert A.early_notice(500)["long"] is True
    assert "أجزاء" in A.early_notice(500)["notice"]
    assert A.early_notice(100)["long"] is False
    assert A.early_notice(-1)["ok"] is False


def test_verbal_numbers():
    out = A.verbal_numbers("50%", "درجة")
    assert "في المية" in out["spoken"] and "درجة" in out["spoken"]
    assert "على" in A.verbal_numbers("1/2")["spoken"]
    assert A.verbal_numbers("")["ok"] is False


def test_headings_and_structure():
    assert A.informative_headings(["أسباب التلوث", "حلول عملية"])["ok"] is True
    assert A.informative_headings(["مقدمة"])["ok"] is False
    assert A.informative_headings([])["ok"] is False
    assert A.answer_structure(500, True)["ok"] is True
    assert A.answer_structure(500, False)["ok"] is False


def test_sentence_and_alerts():
    assert A.sentence_length("جملة قصيرة")["ok"] is True
    assert A.sentence_length(" ".join(["كلمة"] * 30))["ok"] is False
    assert A.short_alerts("تنبيه قصير")["ok"] is True
    assert A.short_alerts(" ".join(["كلمة"] * 20))["ok"] is False


def test_labels_and_hints():
    assert A.page_question_labels("١٢", "٣")["label"] == "صفحة ١٢ — سؤال ٣"
    assert A.page_question_labels("", "")["ok"] is False
    assert A.progressive_hint(1)["hint"].startswith("تذكير")
    assert A.progressive_hint(4)["hint"].startswith("الحل")
    assert A.progressive_hint(9)["ok"] is False


def test_input_and_repeat():
    assert A.avoid_complex_input(["1"])["simple"] is True
    assert A.avoid_complex_input(["&&&"])["ok"] is False
    assert A.avoid_complex_input([])["simple"] is True
    assert A.repeat_last("سؤال")["question"] == "سؤال"
    assert A.repeat_last("")["ok"] is False


def test_welcome_shortcuts():
    assert A.welcome_shortcuts(["أعد", "تلميح"])["ok"] is True
    assert A.welcome_shortcuts(["1", "2", "3", "4", "5", "6"])["ok"] is False
    assert A.welcome_shortcuts([])["ok"] is False


def test_clean_transcript():
    out = A.clean_transcript("يعني أنا أه أه فاهم")
    assert "يعني" not in out["clean"] and out["removed_words"] >= 1
    assert A.clean_transcript("")["ok"] is False


def test_two_stage():
    assert A.two_stage_explanation("مسألة", ["مرحلة١", "مرحلة٢"])["ok"] is True
    assert A.two_stage_explanation("مسألة", ["مرحلة١"])["ok"] is False
    assert A.two_stage_explanation("", [])["ok"] is False


def test_confusable_options():
    assert A.confusable_options(["مدرسة", "مدرسون"])["ok"] is False
    assert A.confusable_options(["بيت", "شمس"])["ok"] is True
    assert A.confusable_options(["بيت"])["ok"] is False


def test_list_to_speech():
    out = A.list_to_speech(["أ", "ب"])
    assert "أولًا" in out["spoken"]
    assert A.list_to_speech([])["ok"] is False


def test_audio_symbols():
    assert A.audio_symbols("نص عادي")["ok"] is True
    assert A.audio_symbols("a & b")["ok"] is False
    assert A.audio_symbols("")["ok"] is False


def test_apparent_intended():
    assert A.apparent_vs_intended("ظاهر", "مقصود")["ok"] is True
    assert A.apparent_vs_intended("ظاهر")["ok"] is False


def test_completion_notice():
    assert "فاضل" in A.completion_notice(False, 3)["notice"]
    assert "خلص" in A.completion_notice(True, 3)["notice"]
    assert A.completion_notice(True, 0)["ok"] is False

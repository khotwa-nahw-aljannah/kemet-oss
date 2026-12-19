from kemet_ext import accessibility_safety as S


def test_talkback_sections_have_distinct_labels_and_blank_lines():
    out = S.talkback_sections([{"label": "الخلاصة", "body": "نص"}, {"label": "الدليل"}])
    assert out["distinct_labels"] is True and out["blank_line_between"] is True
    assert out["one_message_each"] is True


def test_repeated_labels_are_flagged_for_talkback():
    out = S.talkback_sections([{"label": "الخلاصة"}, {"label": "الخلاصة"}])
    assert out["distinct_labels"] is False


def test_talkback_ordering_needs_sections():
    assert S.talkback_sections([])["ok"] is False


def test_long_sentences_are_flagged_for_dyslexia():
    out = S.split_for_dyslexia("هذه جملة طويلة جدًا فيها كلمات كثيرة تحتاج تقسيمًا واضحًا.", 5)
    assert out["too_long"] and out["blank_line_between_ideas"] is True


def test_short_sentences_pass():
    out = S.split_for_dyslexia("الجملة قصيرة.", 12)
    assert out["too_long"] == []


def test_a_tiny_word_limit_is_refused():
    assert S.split_for_dyslexia("نص", 2)["ok"] is False


def test_a_crowded_button_row_is_flagged():
    out = S.tap_targets([["أ", "ب", "ج"]])
    assert out["acceptable"] is False and out["bigger_targets"] is True


def test_a_short_label_long_text_button_is_flagged():
    out = S.tap_targets([["ابدأ المراجعة الآن من هنا"]])
    assert any(p["issue"] == "نص الزر طويل" for p in out["problems"])


def test_two_short_buttons_pass():
    out = S.tap_targets([["ابدأ", "توقف"]])
    assert out["acceptable"] is True


def test_many_rows_in_one_message_are_flagged():
    out = S.tap_targets([["أ"], ["ب"], ["ج"]])
    assert any(p["issue"] == "صفوف متعددة في رسالة واحدة" for p in out["problems"])












def test_a_unified_tool_result_keeps_the_original():
    out = S.tool_result("ok", {"x": 1}, source="gmail")
    assert out["result"]["status"] == "ok" and out["keep_original"] is True


def test_an_error_result_needs_a_message():
    assert S.tool_result("error")["ok"] is False


def test_a_success_result_needs_data():
    assert S.tool_result("ok")["ok"] is False


def test_an_unknown_status_is_refused():
    assert S.tool_result("done", {})["ok"] is False


def test_an_adapter_result_missing_fields_is_rejected_but_kept():
    out = S.validate_adapter({"status": "ok"})
    assert out["accepted"] is False and out["keep_original"] is True
    assert "data" in out["missing"]


def test_a_complete_adapter_result_is_accepted():
    out = S.validate_adapter({"status": "ok", "data": 1, "error": None,
                              "source": "x", "partial": False})
    assert out["accepted"] is True

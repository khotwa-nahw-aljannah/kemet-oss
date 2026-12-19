from app.brain import initiative


def test_permission_ending_is_detected():
    assert initiative.ends_with_permission_ask("جهزت الخطة. تحب أعملك جدول؟")
    assert initiative.ends_with_permission_ask("لقيت ٣ مصادر. عايزني ألخصهم؟")


def test_receipt_ending_is_not_flagged():
    assert not initiative.ends_with_permission_ask(
        "نقلت مراجعة الفصل ٢ لبكرة ٧ وألغيت تذكير النهاردة.")
    assert not initiative.ends_with_permission_ask("خلصت. الجدول جاهز في الملف.")


def test_flag_returns_note_and_rule():
    result = initiative.flag("تحب أعملك جدول؟")
    assert result is not None
    assert "سؤال إذن" in result["note"]
    assert "فلوس" in result["rule"]


def test_empty_reply_is_safe():
    assert initiative.flag("") is None
    assert not initiative.ends_with_permission_ask("   ")

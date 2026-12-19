from kemet_ext import light_display as L


def test_plain_arabic_removes_heavy_symbols_and_diacritics():
    out = L.plain_arabic("★ الفاعلُ مرفوعٌ 🔥")
    assert out["removed_symbols"] == ["★", "🔥"] and out["plain"] is False
    assert "ُ" not in out["text"]


def test_a_clean_text_is_already_plain():
    out = L.plain_arabic("الفاعل مرفوع")
    assert out["plain"] is True


def test_plain_arabic_needs_text():
    assert L.plain_arabic("")["ok"] is False

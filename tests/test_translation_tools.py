from kemet_ext import translation_tools as T


def test_official_document_keeps_structure():
    out = T.official_document("شهادة", ["ترويسة", "متن"])
    assert "الترويسة" in out["rule"]
    assert T.official_document("", [])["ok"] is False


def test_dialect_compare_forms():
    out = T.dialect_compare("كثير", [{"dialect": "مصري", "form": "كتير"}])
    assert out["forms"][0]["form"] == "كتير"


def test_formal_foreign_letter_parts():
    out = T.formal_foreign_letter("طلب منحة", "English")
    assert len(out["parts"]) == 4


def test_cultural_term_needs_context():
    assert T.cultural_term("الكرم")["translatable"] is False
    assert T.cultural_term("الكرم", "عادات")["translatable"] is True


def test_bilingual_summary_points():
    out = T.bilingual_summary("نقطة أولى. نقطة ثانية", "English")
    assert len(out["points"]) == 2


def test_shared_roots_refuses_guess():
    assert T.shared_roots("استعمار")["known"] is False
    assert T.shared_roots("استعمار", "ع م ر")["known"] is True


def test_pronunciation_compare():
    assert T.pronunciation_compare("bank", ["عربي", "إنجليزي"])["ok"] is True
    assert T.pronunciation_compare("bank", [])["ok"] is False


def test_international_email_checklist():
    assert len(T.international_email("طلب توثيق", "ألمانيا")["checklist"]) == 3


def test_abbreviation_known_and_unknown():
    assert T.abbreviation("pdf")["meaning"].startswith("صيغة")
    assert T.abbreviation("xyz")["known"] is False


def test_creative_translation_notes_non_literal():
    out = T.creative_translation("نص", "text")
    assert "مش حرفية" in out["rule"]


def test_daily_dialogue_needs_situation():
    assert "situation" not in T.daily_dialogue_phrase("صباح الخير")
    assert T.daily_dialogue_phrase("صباح الخير", "لقاء صباحي")["ok"] is True


def test_writing_styles_compare():
    out = T.writing_styles_compare(["أكاديمي", "صحفي"])
    assert out["rows"][0]["best_for"] == "دقيق ومراجع"


def test_academic_terms():
    out = T.academic_terms([{"term": "منهج كمي", "plain": "أرقام"}])
    assert out["terms"][0]["plain"] == "أرقام"


def test_sensitive_translation_needs_audience():
    assert T.sensitive_translation("نص عن الدين")["safe"] is False
    assert T.sensitive_translation("نص عن الدين", "طلاب")["safe"] is True
    assert T.sensitive_translation("نص عادي")["safe"] is True


def test_code_switch_threshold():
    out = T.code_switch("Explain the water cycle please")
    assert out["switch"] is True
    assert T.code_switch("اشرح دورة الماء")["switch"] is False

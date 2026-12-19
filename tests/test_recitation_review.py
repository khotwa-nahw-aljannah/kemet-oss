from kemet_ext import recitation_review as R


def test_a_clean_loud_reading_passes():
    out = R.loud_reading_review({"words_per_minute": 120, "clarity": 0.9}, [])
    assert out["ok"] is True and out["notes"] == []


def test_slow_reading_is_noted():
    out = R.loud_reading_review({"words_per_minute": 40, "clarity": 0.9}, [])
    assert out["ok"] is False and any("بطيئة" in n for n in out["notes"])


def test_fast_reading_is_noted():
    out = R.loud_reading_review({"words_per_minute": 240, "clarity": 0.9}, [])
    assert any("سريعة" in n for n in out["notes"])


def test_errors_are_counted():
    out = R.loud_reading_review({"words_per_minute": 120, "clarity": 0.9}, ["خطأ1", "خطأ2"])
    assert out["errors"] == 2


def test_loud_reading_needs_meta():
    assert R.loud_reading_review({}, [])["ok"] is False


def test_accurate_poetry_reading_passes():
    out = R.poetry_reading("قفا نبك من ذكرى حبيب ومنزل", "قفا نبك من ذكرى حبيب ومنزل")
    assert out["ok"] is True and out["breaks"] == []


def test_a_poetry_break_is_located():
    out = R.poetry_reading("قفا نبك من ذكرى حبيب ومنزل", "قفا نبك من ذكرى قريب ومنزل")
    assert out["ok"] is False and out["breaks"]


def test_poetry_reading_needs_both_texts():
    assert R.poetry_reading("", "نص")["ok"] is False


def test_a_clear_sharia_text_passes():
    out = R.sharia_text_reading("الوضوء شرط لصحة الصلاة", "الوضوء شرط لصحة الصلاة")
    assert out["ok"] is True


def test_missing_words_in_a_sharia_text_are_listed():
    out = R.sharia_text_reading("الوضوء شرط لصحة الصلاة والدليل السنة",
                                "الوضوء شرط للصلاة")
    assert out["ok"] is False and out["missing"]


def test_a_perfect_verse_is_confirmed():
    out = R.quran_reading("بسم الله الرحمن الرحيم", "بسم الله الرحمن الرحيم", 0.9)
    assert out["ok"] is True and out["cause"] is None


def test_a_low_confidence_difference_is_blamed_on_the_transcript():
    out = R.quran_reading("بسم الله الرحمن الرحيم", "بسم الله الرحمن", 0.5)
    assert out["cause"] == "التفريغ"


def test_a_high_confidence_difference_is_a_recitation_error():
    out = R.quran_reading("بسم الله الرحمن الرحيم", "بسم الله الرحمن", 0.95)
    assert out["cause"] == "النطق"


def test_an_invalid_confidence_is_refused():
    assert R.quran_reading("نص", "نص", 1.5)["ok"] is False


def test_the_noon_rule_has_its_sound():
    out = R.noon_rule_sound("إقلاب")
    assert out["ok"] is True and "ميمًا" in out["sound"]


def test_an_unknown_noon_rule_is_refused():
    assert R.noon_rule_sound("شيء")["ok"] is False


def test_a_meaning_changing_stop_is_flagged():
    out = R.waqf_check("كل", "شيء", changes_meaning=True)
    assert out["ok"] is False and "يغيّر المعنى" in out["verdict"]


def test_a_safe_stop_passes():
    out = R.waqf_check("الصلاة", "والزكاة", changes_meaning=False)
    assert out["ok"] is True


def test_a_stop_needs_a_position():
    assert R.waqf_check("", "شيء", changes_meaning=False)["ok"] is False


def test_a_definition_read_with_all_terms_passes():
    out = R.definition_delivery("الوضوء", ["ماء طهور", "أعضاء مخصوصة"],
                                "استعمال ماء طهور في أعضاء مخصوصة")
    assert out["ok"] is True


def test_a_distorted_definition_term_is_caught():
    out = R.definition_delivery("الوضوء", ["ماء طهور", "أعضاء مخصوصة"], "استعمال ماء في أعضاء")
    assert out["ok"] is False and "ماء طهور" in out["missing"]


def test_a_definition_needs_reference_terms():
    assert R.definition_delivery("الوضوء", [], "كلام")["ok"] is False


def test_steps_explained_in_order_pass():
    out = R.steps_explanation(["اجمع", "اقسم", "اكتب الناتج"], "اجمع الأرقام. اقسم. اكتب الناتج")
    assert out["ok"] is True and out["ordered"] is True


def test_steps_explained_out_of_order_are_flagged():
    out = R.steps_explanation(["اجمع", "اقسم"], "اقسم. اجمع")
    assert out["ok"] is False and out["ordered"] is False


def test_missing_steps_are_named():
    out = R.steps_explanation(["اجمع", "اقسم"], "اجمع الأرقام")
    assert out["missing"] == ["اقسم"]


def test_a_contradiction_in_speech_is_caught():
    out = R.contradiction_in_speech(["الحكم جائز", "وهو محرم في بعض الحالات"])
    assert out["ok"] is False and out["contradictions"]


def test_a_consistent_explanation_passes():
    assert R.contradiction_in_speech(["الحكم جائز", "لأنه رفع للحرج"])["ok"] is True


def test_contradiction_check_needs_statements():
    assert R.contradiction_in_speech([])["ok"] is False


def test_a_complete_oral_answer_passes():
    out = R.answer_completeness(["الحكم", "الدليل"], "الحكم جائز والدليل من السنة")
    assert out["ok"] is True and out["done"] == 100.0


def test_an_incomplete_oral_answer_shows_the_percentage():
    out = R.answer_completeness(["الحكم", "الدليل"], "الحكم جائز")
    assert out["ok"] is False and out["done"] == 50.0


def test_completeness_needs_required_parts():
    assert R.answer_completeness([], "كلام")["ok"] is False


def test_the_face_of_inference_is_covered():
    out = R.daleel_explanation("النهي عن بيع الغرر يمنع الجهالة",
                               "الحديث نهى عن بيع الغرر فيمنع الجهالة")
    assert out["ok"] is True and out["ratio"] >= 0.6


def test_a_thin_face_of_inference_is_flagged():
    out = R.daleel_explanation("النهي عن بيع الغرر يمنع الجهالة", "الحديث نهى")
    assert out["ok"] is False


def test_the_face_of_inference_is_required():
    assert R.daleel_explanation("", "كلام")["ok"] is False


def test_a_usul_rule_with_its_terms_passes():
    out = R.usul_rule_explanation("اليقين لا يزول بالشك", ["اليقين", "الشك"],
                                  "اليقين ثابت والشك ما يزيلهوش")
    assert out["ok"] is True


def test_missing_usul_terms_are_named():
    out = R.usul_rule_explanation("اليقين لا يزول بالشك", ["اليقين", "الشك"], "اليقين ثابت")
    assert out["missing"] == ["الشك"]


def test_a_usul_rule_needs_reference_terms():
    assert R.usul_rule_explanation("قاعدة", [], "كلام")["ok"] is False


def test_a_matn_read_verbatim_passes():
    out = R.matn_reading("الوضوء شرط لصحة الصلاة", "الوضوء شرط لصحة الصلاة")
    assert out["ok"] is True and out["changed"] == []


def test_a_changed_matn_word_is_caught():
    out = R.matn_reading("الوضوء شرط لصحة الصلاة", "الوضوء سنة لصحة الصلاة")
    assert out["ok"] is False and out["changed"]


def test_matn_reading_needs_both_texts():
    assert R.matn_reading("", "نص")["ok"] is False


def test_a_diacritized_evidence_read_correctly_passes():
    out = R.nahw_evidence_reading("جاءَ القاضِي", "جاءَ القاضِي")
    assert out["ok"] is True


def test_a_dropped_diacritic_is_flagged():
    out = R.nahw_evidence_reading("جاءَ القاضِي", "جاء القاضي")
    assert out["ok"] is False and out["heard"] == 0


def test_an_undiacritized_evidence_cannot_be_compared():
    assert R.nahw_evidence_reading("جاء القاضي", "جاء القاضي")["ok"] is False

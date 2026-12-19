from kemet_ext import term_cards as T


def test_term_card():
    assert T.term_card("الفاعل", "من فعل")["card"] == "الفاعل: من فعل"
    assert T.term_card("الفاعل")["ok"] is False
    assert T.term_card("الفاعل", "من فعل", at_first_use=False)["card"] is None


def test_english_term():
    assert T.academic_english_term("inference", "استنتاج")["ok"] is True
    assert T.academic_english_term("inference")["ok"] is False


def test_compound_term():
    out = T.compound_term("الاسم الموصول", ["اسم", "موصول"])
    assert out["parts"] == ["اسم", "موصول"]
    assert T.compound_term("مصطلح", ["جزء"])["ok"] is False


def test_check_known():
    assert T.check_known_before_explaining("الفاعل", True)["explain"] is False
    assert T.check_known_before_explaining("الفاعل", False)["explain"] is True
    assert T.check_known_before_explaining("", True)["ok"] is False


def test_quran_term_and_two_babes():
    assert T.quran_science_term("النسخ", "الآية ١٠٦")["ok"] is True
    assert T.quran_science_term("النسخ")["ok"] is False
    assert T.term_two_babes("الأصل", "أ", "أ")["same"] is True
    assert T.term_two_babes("الأصل", "أ", "ب")["same"] is False
    assert T.term_two_babes("", "أ", "ب")["ok"] is False


def test_negation_and_abbreviation():
    assert T.explain_by_negation("القياس", "ليس التمثيل")["ok"] is True
    assert T.explain_by_negation("القياس")["ok"] is False
    assert T.abbreviation_term("ص.ل", "صلى الله عليه وسلم")["ok"] is True
    assert T.abbreviation_term("ص.ل")["ok"] is False


def test_rephrasings():
    out = T.rephrase_short_and_detailed("فكرة طويلة جدا عن الموضوع الأساسي اللي بنشرحه هنا بالتفصيل")
    assert out["short"].endswith("…") and out["detailed"]
    assert T.rephrase_short_and_detailed("")["ok"] is False
    assert T.rephrase_comparison_and_definition("الفكرة")["ok"] is False
    assert T.rephrase_comparison_and_definition("الفكرة", "المعروفة")["ok"] is True
    assert T.rephrase_q_and_a_and_report("الفكرة")["qa"]
    assert T.rephrase_applied_and_theoretical("الفكرة")["applied"]


def test_relative_nouns():
    assert T.relative_nouns_check("الذى جاء")["ok"] is False
    assert T.relative_nouns_check("الذي جاء")["ok"] is True
    assert T.relative_nouns_check("أبو وأبى")["ok"] is False
    assert T.relative_nouns_check("")["ok"] is False


def test_definition_phrasings():
    out = T.two_phrasings_of_definition("تعريف كامل", ["جزء١", "جزء٢"])
    assert out["split"] == "جزء١ + جزء٢"
    assert T.two_phrasings_of_definition("تعريف", ["جزء"])["ok"] is False


def test_ta_marbuta():
    assert T.ta_marbuta_vs_open("مدرسه ومدرسة")["ok"] is False
    assert T.ta_marbuta_vs_open("بيت كبير")["ok"] is True


def test_conjunction():
    assert T.conjunction_choice(["أ", "ب"], "ثم")["ok"] is True
    assert T.conjunction_choice(["أ", "ب", "ج"], "و")["ok"] is False
    assert T.conjunction_choice(["أ", "ب"], "ثمًا")["ok"] is False
    assert T.conjunction_choice(["أ"], "و")["ok"] is False

from kemet_ext import arabic_precision as A

BANK = [{"term": "الوضوء", "lughawi": "النظافة والصفاء",
         "istilahi": "استعمال ماء طهور في أعضاء مخصوصة على صفة مخصوصة",
         "qoyud": ["ماء طهور", "صفة مخصوصة"]}]


def test_an_alif_ending_word_has_an_estimated_ending_for_the_alif():
    out = A.estimate_iraab("الهدى")
    assert out["type"] == "مقدر" and out["reason"] == "التعذر"


def test_a_ya_ending_word_is_estimated_for_heaviness():
    out = A.estimate_iraab("القاضي")
    assert out["type"] == "مقدر" and out["reason"] == "الثقل"


def test_a_plural_present_verb_is_estimated_for_the_pronoun():
    assert A.estimate_iraab("يكتبون")["reason"] == "المناسبة"


def test_a_sound_word_has_a_visible_ending():
    out = A.estimate_iraab("محمد")
    assert out["type"] == "ظاهر" and out["reason"] == ""


def test_no_word_is_a_clear_failure():
    assert A.estimate_iraab("")["ok"] is False


def test_the_reason_text_is_available_for_the_answer():
    out = A.iraab_reason_text("الثقل")
    assert out["ok"] is True and "ثقيلتان" in out["text"]


def test_an_unknown_reason_is_refused():
    assert A.iraab_reason_text("الطول")["ok"] is False


def test_a_visible_mark_on_an_estimated_word_is_wrong():
    out = A.check_iraab_answer("الهدى", "فتحة")
    assert out["ok"] is False and "التعذر" in out["verdict"]


def test_writing_estimated_for_an_estimated_word_passes():
    assert A.check_iraab_answer("الهدى", "مقدر")["ok"] is True


def test_a_visible_word_needs_its_mark():
    assert A.check_iraab_answer("محمد", "")["ok"] is False


def test_a_visible_word_with_its_mark_passes():
    assert A.check_iraab_answer("محمد", "رفع")["ok"] is True


def test_a_relative_clause_has_no_place():
    out = A.clause_place("جاء الذي نجح", {"kind": "صلة الموصول"})
    assert out["has_place"] is False


def test_a_clause_after_a_definite_noun_is_a_hal():
    out = A.clause_place("جاء الرجل يبتسم", {"before": "معرفة"})
    assert out["has_place"] is True and out["place"] == "حال"


def test_a_clause_after_an_indefinite_noun_is_a_sifa():
    out = A.clause_place("جاء رجل يبتسم", {"before": "نكرة"})
    assert out["has_place"] is True and out["place"] == "صفة"


def test_an_explicit_kind_wins_over_the_noun_context():
    out = A.clause_place("والله لأفعلن", {"kind": "جواب القسم", "before": "نكرة"})
    assert out["has_place"] is False


def test_an_unknown_position_is_not_guessed():
    assert A.clause_place("جملة", {})["ok"] is False


def test_an_empty_clause_is_refused():
    assert A.clause_place("", {"before": "نكرة"})["ok"] is False


def test_claiming_a_place_for_a_placeless_clause_is_wrong():
    out = A.misplace_warning("خبر", {"kind": "استئنافية"})
    assert out["ok"] is False and "لا محل لها" in out["verdict"]


def test_forgetting_the_place_of_a_placed_clause_is_wrong():
    out = A.misplace_warning("", {"before": "نكرة"})
    assert out["ok"] is False and "صفة" in out["verdict"]


def test_a_correct_place_passes():
    assert A.misplace_warning("حال", {"before": "معرفة"})["ok"] is True


def test_the_two_tables_are_separate():
    out = A.tajweed_tables()
    assert "noon_and_tanween" in out and "meem" in out


def test_a_noon_before_ba_is_iqlab():
    out = A.classify_tajweed("ب", "نون ساكنة")
    assert out["rule"] == "إقلاب"


def test_a_noon_before_a_throat_letter_is_izhar():
    assert A.classify_tajweed("ح", "تنوين")["rule"] == "إظهار"


def test_a_noon_before_ya_is_idgham_with_ghunna():
    assert A.classify_tajweed("ي", "نون ساكنة")["rule"] == "إدغام بغنة"


def test_a_meem_before_ba_is_ikhfa_shafawi():
    out = A.classify_tajweed("ب", "ميم ساكنة")
    assert out["rule"] == "إخفاء شفوي"


def test_a_meem_before_meem_is_idgham_mutamathilayn():
    assert A.classify_tajweed("م", "ميم ساكنة")["rule"] == "إدغام متماثلين"


def test_the_rule_carries_its_letters():
    out = A.classify_tajweed("ن", "نون ساكنة")
    assert out["letters"] and out["note"]


def test_an_unknown_letter_is_reported():
    assert A.classify_tajweed("x", "نون ساكنة")["ok"] is False


def test_an_undefined_kind_is_refused():
    assert A.classify_tajweed("ب", "")["ok"] is False


def test_a_meem_rule_under_the_noon_table_is_a_mix():
    out = A.mixed_rule_guard("نون ساكنة", "إخفاء شفوي")
    assert out["ok"] is False and "خلط" in out["verdict"]


def test_a_noon_rule_under_the_meem_table_is_a_mix():
    out = A.mixed_rule_guard("ميم ساكنة", "إقلاب")
    assert out["ok"] is False and "خلط" in out["verdict"]


def test_a_correct_rule_under_its_own_table_passes():
    assert A.mixed_rule_guard("ميم ساكنة", "إظهار شفوي")["ok"] is True


def test_a_language_only_question_is_detected():
    assert A.wanted_definition("ما معنى الوضوء لغةً")["wanted"] == "لغة"


def test_a_term_only_question_is_detected():
    assert A.wanted_definition("عرّف الوضوء اصطلاحًا")["wanted"] == "اصطلاح"


def test_a_both_question_is_detected():
    assert A.wanted_definition("عرّف الوضوء لغة واصطلاحًا")["wanted"] == "كلاهما"


def test_an_unclear_question_is_flagged():
    assert A.wanted_definition("ما الوضوء")["ok"] is False


def test_a_complete_definition_passes():
    out = A.check_definition("اصطلاحًا: عرّف الوضوء اصطلاحًا",
                             "الوضوء اصطلاحًا استعمال ماء طهور في أعضاء مخصوصة على صفة مخصوصة",
                             BANK)
    assert out["ok"] is True


def test_a_language_only_answer_is_missing_the_term_definition():
    out = A.check_definition("الوضوء اصطلاحًا", "الوضوء النظافة والصفاء", BANK)
    assert out["ok"] is False and any("الاصطلاحي" in m for m in out["missing"])


def test_a_missing_constraint_is_named():
    out = A.check_definition("الوضوء اصطلاحًا",
                             "الوضوء اصطلاحًا استعمال ماء في أعضاء مخصوصة", BANK)
    assert out["ok"] is False and any("طهور" in m for m in out["missing"])


def test_an_unknown_term_is_not_invented():
    assert A.check_definition("التيمم", "التيمم هو المسح بالتراب", BANK)["ok"] is False


def test_an_empty_answer_is_refused():
    assert A.check_definition("الوضوء", "", BANK)["ok"] is False

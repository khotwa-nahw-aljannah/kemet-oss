from kemet_ext import domain_accuracy as D


def test_a_verse_is_compared_to_its_source_copy_ignoring_diacritics():
    out = D.quran_text("قُلْ هُوَ اللَّهُ أَحَدٌ", True, "قل هو الله أحد")
    assert out["matches_source"] is True and out["quote_exactly"] is True


def test_a_verse_is_required():
    assert D.quran_text("")["ok"] is False


def test_hadith_matn_is_separated_from_explanation_and_ruling():
    out = D.hadith_parts("إنما الأعمال بالنيات")
    assert out["separate"] is True and out["ruling_needs_scholar"] is True


def test_a_ruling_is_recorded_when_given():
    out = D.hadith_parts("متن", "شرح", "صحيح")
    assert out["ruling"] == "صحيح" and out["ruling_needs_scholar"] is False


def test_a_text_without_occasion_asks_for_context():
    out = D.text_context("نص الآية")
    assert out["ask_context"] is True and out["context_known"] is False


def test_a_known_occasion_closes_the_context():
    out = D.text_context("نص", "نزلت في صلح الحديبية")
    assert out["context_known"] is True


def test_two_opinions_show_the_difference_without_personal_tarjih():
    out = D.madhhab_difference("حكم", ["قول أول", "قول ثانٍ"])
    assert out["show_all"] is True and out["no_personal_tarjih"] is True


def test_one_opinion_is_not_a_difference():
    assert D.madhhab_difference("حكم", ["قول واحد"])["ok"] is False


def test_medical_warning_refers_to_a_doctor_without_a_reference():
    out = D.medical_warning()
    assert out["refer_to_doctor"] is True and out["no_dosing_from_memory"] is True


def test_a_referenced_professional_warning_does_not_need_referral():
    out = D.medical_warning("منشور طبي", True)
    assert out["refer_to_doctor"] is False


def test_a_scientific_constant_needs_a_verified_source():
    out = D.scientific_constant("سرعة الضوء", "299792458", "m/s")
    assert out["needs_verified_source"] is True and out["unit"] == "m/s"


def test_a_constant_needs_a_name():
    assert D.scientific_constant("")["ok"] is False


def test_a_law_needs_its_conditions_before_use():
    out = D.law_conditions("قانون أوم", ["حرارة ثابتة"])
    assert out["check_before_use"] is True


def test_a_law_without_conditions_is_refused():
    assert D.law_conditions("قانون", [])["ok"] is False


def test_attribution_records_the_source_type():
    out = D.attribution("قول", "البخاري", "حديث")
    assert out["needs_verified_attribution"] is True and out["type"] == "حديث"


def test_an_unknown_source_type_is_refused():
    assert D.attribution("قول", "كتاب", "منتدى")["ok"] is False


def test_identical_terms_are_not_a_difference():
    assert D.term_difference("الفرض", "الفرض")["ok"] is False


def test_a_term_difference_is_asked_for_when_missing():
    out = D.term_difference("الفرض", "الواجب")
    assert out["ask_difference"] is True


def test_an_amazing_claim_needs_extra_evidence():
    out = D.amazing_claim("الماء يولد طاقة مجانية", 1)
    assert out["extra_evidence_needed"] is True and out["do_not_amplify"] is True


def test_a_corroborated_claim_is_not_suppressed():
    out = D.amazing_claim("ادعاء", 3)
    assert out["do_not_amplify"] is False


def test_a_tafsir_meaning_keeps_the_text_verbatim():
    out = D.tafsir_match("نص", "معنى")
    assert out["same_text"] is False and out["keep_text_verbatim"] is True


def test_a_ruling_with_constraints_records_them():
    out = D.ruling_constraints("سفر", "رمضان", "مريض")
    assert out["apply_with_constraints"] is True and out["state"] == "مريض"


def test_a_ruling_needs_at_least_one_constraint():
    assert D.ruling_constraints()["ok"] is False


def test_a_drug_information_is_unconfirmed_without_a_source():
    out = D.herbal_or_drug("عشبة")
    assert out["confirmed"] is False and out["clarify_term"] is True


def test_a_drug_with_a_trusted_source_is_confirmed():
    out = D.herbal_or_drug("باراسيتامول", "نشرة الشركة")
    assert out["confirmed"] is True


def test_a_conversion_is_computed_when_the_factor_is_known():
    out = D.unit_conversion(2, "كم", "م", 1000)
    assert out["converted"] == 2000.0


def test_a_missing_factor_is_asked_for():
    out = D.unit_conversion(2, "كم", "ميل")
    assert out["factor_needed"] is True and out["converted"] is None


def test_a_conversion_needs_both_units():
    assert D.unit_conversion(2, "", "م", 1000)["ok"] is False


def test_two_similar_issues_are_distinguished():
    out = D.similar_issues("الفرض", "الواجب")
    assert out["ask_distinction"] is True


def test_identical_issues_are_refused():
    assert D.similar_issues("مسألة", "مسألة")["ok"] is False


def test_without_reliable_text_the_answer_stops():
    out = D.stop_without_text("مسألة فقهية")
    assert out["stop"] is True and out["state_missing_evidence"] is True


def test_with_reliable_text_the_answer_continues():
    out = D.stop_without_text("مسألة", True)
    assert out["stop"] is False


def test_an_exact_name_match_needs_no_confirmation():
    out = D.name_match("البخاري", "البخاري")
    assert out["exact"] is True and out["ask_confirmation"] is False


def test_a_near_name_match_asks_for_confirmation():
    out = D.name_match("البخاري", "البخارى")
    assert out["ask_confirmation"] is True


def test_a_known_alias_removes_the_doubt():
    out = D.name_match("ابن حجر", "أحمد بن حجر", "ابن حجر = أحمد بن حجر")
    assert out["alias_known"] is True and out["ask_confirmation"] is False


def test_a_medical_statement_asks_for_the_special_case():
    out = D.medical_context("العقار مفيد")
    assert out["special_case_warning"] is True and out["ask_for_exception"] is True


def test_a_stated_symptom_closes_the_exception_question():
    out = D.medical_context("العقار مفيد", "حساسية")
    assert out["ask_for_exception"] is False


def test_a_definition_missing_parts_is_not_precise():
    out = D.definition_precision("القوة كتلة في تسارع", ["كتلة", "تسارع", "اتجاه"])
    assert out["missing"] == ["اتجاه"] and out["precise"] is False


def test_a_complete_definition_is_precise():
    out = D.definition_precision("القوة كتلة في تسارع باتجاه", ["كتلة", "تسارع", "باتجاه"])
    assert out["precise"] is True


def test_a_definition_needs_its_parts():
    assert D.definition_precision("تعريف", [])["ok"] is False


def test_the_final_step_is_ready_only_after_every_claim_is_checked():
    out = D.final_verification_step(2, 3)
    assert out["ready"] is False and out["checklist"][0] == "المصدر"


def test_all_claims_checked_makes_it_ready():
    out = D.final_verification_step(3, 3)
    assert out["ready"] is True


def test_checking_more_claims_than_exist_is_refused():
    assert D.final_verification_step(4, 3)["ok"] is False

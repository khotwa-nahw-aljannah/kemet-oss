from kemet_ext import fatwa_sources as S


def test_a_dar_alifta_answer_keeps_its_number_and_link():
    out = S.dar_alifta("٣٤٥٦", "https://dar-alifta.org/ar/ViewFatwa.aspx?ID=3456", "٢٠١٥")
    assert out["number"] == "٣٤٥٦" and out["date"] == "٢٠١٥"


def test_a_dar_alifta_answer_without_a_link_is_refused():
    assert S.dar_alifta("٣٤٥٦", "")["ok"] is False


def test_a_majma_decision_records_session_and_number():
    out = S.majma_decision("مجمع الفقه الإسلامي", "الدورة ١٩", "١٧٨")
    assert out["session"] == "الدورة ١٩" and out["number"] == "١٧٨"


def test_a_majma_decision_needs_its_number():
    assert S.majma_decision("مجمع", "دورة", "")["ok"] is False


def test_a_members_opinion_is_not_a_collective_decision():
    out = S.collective_vs_individual("رأي عضو")
    assert out["is_decision"] is False


def test_a_collective_decision_needs_its_formula():
    assert S.collective_vs_individual("قرار جماعي", collective_formula=False)["ok"] is False


def test_a_collective_decision_with_its_formula_passes():
    assert S.collective_vs_individual("قرار جماعي", True)["is_decision"] is True


def test_an_azhari_article_records_its_entity_and_link():
    out = S.azhari_source("الأزهر الشريف", "الفتاوى", "أحمد", "https://azhar.eg/1")
    assert out["entity"] == "الأزهر الشريف" and out["url"].endswith("/1")


def test_an_azhari_article_needs_its_entity():
    assert S.azhari_source("")["ok"] is False


def test_a_book_is_classified_as_matn_sharh_or_hashiya():
    assert S.book_role("شرح")["role"] == "شرح"


def test_calling_a_book_a_reference_needs_evidence():
    out = S.book_role("متن")
    assert out["call_reference"] is False and out["evidence"] is None


def test_a_reference_claim_with_evidence_passes():
    assert S.book_role("متن", "ذكره النووي معتمدًا")["call_reference"] is True


def test_an_unknown_book_role_is_refused():
    assert S.book_role("مختصر")["ok"] is False


def test_a_page_without_an_owner_is_only_a_transmitter():
    out = S.transmitter_check("")
    assert out["transmitter_only"] is True and out["attribute_to_page"] is False


def test_an_owner_without_a_source_link_is_still_a_transmitter():
    out = S.transmitter_check("ابن حجر")
    assert out["transmitter_only"] is True


def test_an_owner_with_a_source_link_is_not_just_a_transmitter():
    out = S.transmitter_check("ابن حجر", "https://x/1")
    assert out["transmitter_only"] is False


def test_qualifications_are_never_inferred():
    out = S.qualification("")
    assert out["infer_qualifications"] is False and out["grant_title"] is False


def test_a_stated_qualification_is_recorded():
    assert S.qualification("أستاذ الفقه")["stated"] == "أستاذ الفقه"


def test_an_unstated_madhhab_stays_unknown():
    out = S.madhhab_attribution("")
    assert out["madhhab"] == "غير معلوم" and out["infer_from_nationality"] is False


def test_a_stated_madhhab_is_recorded():
    assert S.madhhab_attribution("الحنبلي")["madhhab"] == "الحنبلي"


def test_a_personal_opinion_is_not_attributed_to_the_employer():
    out = S.personal_opinion("مقال", official_capacity=False)
    assert out["attribute_to_employer"] is False


def test_an_official_capacity_allows_attribution():
    out = S.personal_opinion("فتوى", official_capacity=True)
    assert out["attribute_to_employer"] is True


def test_the_muftis_evidence_is_split_from_the_systems():
    out = S.evidence_split(["آية"], ["حديث أضافه النظام"])
    assert out["mufti_evidence"] == ["آية"] and out["label_system_evidence"] is True


def test_adding_no_evidence_needs_no_label():
    assert S.evidence_split(["آية"])["label_system_evidence"] is False


def test_caution_is_not_upgraded_to_obligation():
    out = S.caution_level("الاحتياط")
    assert out["level"] == "استحباب احتياطي" and out["upgrade_to_obligation"] is False


def test_an_obligation_keeps_its_own_rank():
    assert S.caution_level("الوجوب")["level"] == "واجب"


def test_an_unregistered_caution_word_is_refused():
    assert S.caution_level("الأفضل")["ok"] is False


def test_different_cases_are_answered_separately():
    out = S.case_scoped([{"answer": "يجوز", "conditions": ["إذا كان قادرًا"]},
                         {"answer": "لا يجوز", "conditions": ["إذا كان عاجزًا"]}])
    assert out["merge_cases"] is False and len(out["answers"]) == 2


def test_an_answer_without_conditions_is_refused():
    assert S.case_scoped([{"answer": "يجوز", "conditions": []}])["ok"] is False


def test_decisive_wording_is_recognised():
    out = S.certainty_level("هذا لا إشكال فيه")
    assert out["level"] == "جزم" and out["keep_original_strength"] is True


def test_preference_wording_is_recognised():
    assert S.certainty_level("والراجح كذا")["level"] == "ترجيح"


def test_possibility_wording_is_recognised():
    assert S.certainty_level("يحتمل كذا")["level"] == "احتمال"


def test_hesitation_wording_is_recognised():
    assert S.certainty_level("توقفت في هذه المسألة")["level"] == "توقف"


def test_certainty_level_needs_text():
    assert S.certainty_level("")["ok"] is False


def test_a_removed_constraint_is_restored_and_flagged():
    out = S.quote_context("قال", "أيضًا", "إن كان قادرًا")
    assert out["affected_meaning"] is True and out["restored_constraint"] == "إن كان قادرًا"


def test_no_removed_constraint_means_no_effect():
    assert S.quote_context("قال")["affected_meaning"] is False


def test_multiple_views_are_listed_without_invented_reconciliation():
    out = S.scholar_views([{"view": "الأول", "source": "الأم"},
                           {"view": "الثاني", "source": "المجموع"}])
    assert out["invent_reconciliation"] is False and len(out["views"]) == 2


def test_a_view_without_its_source_is_refused():
    assert S.scholar_views([{"view": "قول"}])["ok"] is False


def test_a_quoted_view_is_kept_apart_from_the_chosen_one():
    out = S.quoted_vs_chosen("قال الشافعي كذا", "واختار النووي كذا")
    assert out["separate_records"] is True and out["same"] is False


def test_an_identical_quoted_and_chosen_view_is_flagged():
    assert S.quoted_vs_chosen("قول", "قول")["same"] is True


def test_a_truncated_fatwa_page_is_not_usable():
    out = S.incomplete_fatwa("نص ناقص", complete=False)
    assert out["usable"] is False and "لم تُقرأ كاملة" in out["text"]


def test_a_complete_fatwa_page_is_usable():
    assert S.incomplete_fatwa("نص", complete=True)["usable"] is True


def test_a_case_needing_facts_stops_and_refers():
    out = S.needs_facts(["صيغة الطلاق", "عدد الطلقات"])
    assert out["stop"] is True and out["refer_to"] == "جهة إفتاء مختصة"


def test_a_case_without_missing_facts_does_not_stop():
    assert S.needs_facts([])["stop"] is False


def test_an_inheritance_question_is_high_sensitivity():
    out = S.sensitivity("ميراث الأب")
    assert out["high_sensitivity"] is True and out["refer_to_specialist"] is True


def test_a_general_worship_question_is_not_high_sensitivity():
    out = S.sensitivity("حكم الوضوء")
    assert out["high_sensitivity"] is False


def test_a_teaching_answer_does_not_issue_a_personal_directive():
    out = S.teaching_vs_iftaa("تعليم")
    assert out["personal_directive"] is False and out["formula"] == S.TEACHING_FORMULA


def test_an_iftaa_answer_may_address_the_person():
    assert S.teaching_vs_iftaa("إفتاء")["personal_directive"] is True


def test_an_unknown_mode_is_refused():
    assert S.teaching_vs_iftaa("شرح")["ok"] is False


def test_unanswered_parts_of_the_question_are_named():
    out = S.answer_coverage(["الحكم", "الدليل"], ["الحكم"])
    assert out["uncovered"] == ["الدليل"] and out["complete"] is False


def test_a_fully_answered_question_is_complete():
    out = S.answer_coverage(["الحكم", "الدليل"], ["الحكم", "الدليل"])
    assert out["complete"] is True


def test_the_agents_inference_is_labelled_as_its_own():
    out = S.text_vs_opinion("قال النووي كذا", "يعني أن الشرط يسقط")
    assert out["label"].startswith("تفسير كيميت") and out["separate_format"] is True


def test_a_quote_alone_needs_no_label():
    out = S.text_vs_opinion("قال النووي كذا")
    assert "label" not in out and out["inference"] is None

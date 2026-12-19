from kemet_ext import sharia_sources as S

BANK = [{"issue": "النية في الوضوء", "kind": "حديث",
         "text": "إنما الأعمال بالنيات", "wajh": "النية شرط في صحة العمل"}]

AYAT = [{"id": "1", "meaning": "الاستعانة بالله في كل أمر",
         "sabah": "", "sabab_nuzul": "نزلت في تعليم الدعاء",
         "balagha": "تقديم العبادة على الاستعانة"}]


def test_case_conditions_make_a_checklist():
    out = S.case_conditions({"title": "الوضوء", "conditions": ["النية", "الترتيب"],
                             "blockers": ["الحدث"], "states": ["مع وجود الماء"]})
    assert out["ok"] is True and len(out["checklist"]) == 4
    assert {c["kind"] for c in out["checklist"]} == {"شرط", "مانع", "حالة"}


def test_an_undecomposed_case_is_refused():
    assert S.case_conditions({"title": "الوضوء"})["ok"] is False


def test_no_case_is_a_clear_failure():
    assert S.case_conditions({})["ok"] is False


def test_a_broken_condition_changes_the_ruling():
    case = {"title": "الوضوء", "conditions": ["النية"], "hukm": "صحيح"}
    out = S.apply_variants(case, [{"scenario": "نسي النية", "missing": ["النية"],
                                  "hukm_when_broken": "باطل"},
                                 {"scenario": "نية موجودة"}])
    assert out["changed"] == 1
    assert out["rows"][0]["hukm"] == "باطل" and out["rows"][1]["hukm"] == "صحيح"


def test_variants_without_change_are_reported():
    out = S.apply_variants({"conditions": ["النية"], "hukm": "صحيح"},
                           [{"scenario": "أ"}])
    assert "ثابت" in out["verdict"]


def test_no_variants_is_a_clear_failure():
    assert S.apply_variants({"conditions": []}, [])["ok"] is False


def test_a_stored_daleel_is_returned_with_its_wajh():
    out = S.daleel_for("النية في الوضوء", BANK)
    assert out["ok"] is True and out["kind"] == "حديث" and out["wajh"]


def test_a_missing_issue_is_blocked_and_never_invented():
    out = S.daleel_for("مسألة غير مخزنة", BANK)
    assert out["ok"] is False and out["blocked"] is True and "مفيش اختراع" in out["verdict"]


def test_an_empty_daleel_bank_blocks_the_answer():
    out = S.daleel_for("النية في الوضوء", [])
    assert out["blocked"] is True and "بنك أدلة" in out["reason"]


def test_a_daleel_row_without_text_is_blocked():
    out = S.daleel_for("النية في الوضوء", [{"issue": "النية في الوضوء", "text": ""}])
    assert out["blocked"] is True


def test_an_answer_with_daleel_and_wajh_passes():
    out = S.answer_has_daleel("إنما الأعمال بالنيات، والنية شرط في صحة العمل", "النية في الوضوء", BANK)
    assert out["ok"] is True


def test_an_answer_with_only_the_ruling_is_missing_the_daleel():
    out = S.answer_has_daleel("الوضوء صحيح", "النية في الوضوء", BANK)
    assert out["ok"] is False and "نص الدليل" in out["missing"]


def test_the_four_attribute_divisions_are_listed():
    out = S.attribute_division()
    assert set(out["divisions"]) == {"نفسية", "سلبية", "معاني", "معنوية"}


def test_a_nafsiyya_attribute_is_classified():
    assert S.classify_attribute("العلم")["division"] == "نفسية"


def test_a_salbiyya_attribute_is_classified():
    assert S.classify_attribute("القدم")["division"] == "سلبية"


def test_an_unknown_attribute_is_not_guessed():
    assert S.classify_attribute("صفة مخترعة")["ok"] is False


def test_an_impossible_ruling_is_recognised():
    out = S.classify_ruling("الشريك مستحيل في حق الله")
    assert out["ok"] is True and out["ruling"] == "مستحيل"


def test_an_unclear_statement_gets_no_ruling():
    assert S.classify_ruling("كلام عام")["ok"] is False


def test_tafseer_elements_come_from_the_bank():
    out = S.tafseer_elements("1", AYAT)
    assert out["ok"] is True and "balagha" in out["elements"]


def test_an_unknown_ayah_is_blocked():
    assert S.tafseer_elements("99", AYAT)["blocked"] is True


def test_no_tafseer_bank_blocks_the_answer():
    assert S.tafseer_elements("1", [])["blocked"] is True


def test_an_ayah_without_elements_is_blocked():
    assert S.tafseer_elements("1", [{"id": "1"}])["blocked"] is True


def test_a_word_is_linked_to_its_stored_meaning():
    assert S.tafseer_link("الاستعانة", "1", AYAT)["ok"] is True


def test_a_word_outside_the_curriculum_is_not_expanded():
    assert S.tafseer_link("الرحمة", "1", AYAT)["ok"] is False


def test_a_modern_case_is_placed_in_its_branch():
    out = S.modern_case_verdict("ما حكم بيع التقسيط بزيادة في السعر", [])
    assert out["branch"] == "المعاملات"


def test_a_case_without_a_stored_rule_is_blocked():
    out = S.modern_case_verdict("ما حكم بيع التقسيط", [])
    assert out["blocked"] is True and "مش مخزنة" in out["verdict"]


def test_a_case_with_a_matching_rule_is_answered():
    curriculum = [{"branch": "المعاملات", "keywords": ["تقسيط"],
                   "rule": "بيع التقسيط جائز بشرط بيان الأجل", "reason": "لأنه بيع بثمن مؤجل معلوم"}]
    out = S.modern_case_verdict("ما حكم بيع التقسيط", curriculum)
    assert out["ok"] is True and "بيان الأجل" in out["rule"]


def test_a_case_outside_every_branch_is_blocked():
    out = S.modern_case_verdict("سؤال في الفلك", [])
    assert out["blocked"] is True and out["branch"] == ""


def test_an_empty_case_text_is_refused():
    assert S.modern_case_verdict("", [])["ok"] is False


def test_the_five_hukm_terms_are_defined():
    assert set(S.hukm_terms()["terms"]) == {"فرض", "واجب", "ندب", "كراهة", "إباحة"}


def test_fard_and_wajib_are_differentiated_by_the_daleel():
    out = S.differentiate_hukm("فرض", "واجب")
    assert out["ok"] is True and any("قاطع" in p for p in out["points"])


def test_wajib_and_mandub_are_differentiated_by_the_penalty():
    out = S.differentiate_hukm("واجب", "ندب")
    assert out["ok"] is True and any("العقاب" in p for p in out["points"])


def test_the_same_term_has_no_difference():
    assert S.differentiate_hukm("ندب", "ندب")["ok"] is False


def test_a_non_hukm_term_is_refused():
    assert S.differentiate_hukm("ندب", "واجب جدًا")["ok"] is False


def test_a_ruling_that_changes_with_an_arid_names_both():
    out = S.hukm_changes_with_arid("كراهة", "الضرورة")
    assert out["ok"] is True and out["base"] == "كراهة" and "الضرورة" in out["verdict"]


def test_a_ruling_without_an_arid_stays_on_its_origin():
    assert S.hukm_changes_with_arid("ندب", "")["ok"] is False


def test_an_unknown_term_cannot_change():
    assert S.hukm_changes_with_arid("مباح جدًا", "الضرورة")["ok"] is False

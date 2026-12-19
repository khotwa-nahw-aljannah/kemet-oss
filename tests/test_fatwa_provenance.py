from kemet_ext import fatwa_provenance as F


def test_a_fatwa_is_linked_to_its_institution_and_page():
    out = F.institution_record("دار الإفتاء المصرية", "dar-alifta.org", "https://x/1")
    assert out["linked"] is True and out["institution"] == "دار الإفتاء المصرية"


def test_a_fatwa_without_a_read_page_is_refused():
    assert F.institution_record("دار الإفتاء", "", "")["ok"] is False


def test_a_writers_opinion_is_not_the_institutions():
    out = F.author_vs_institution("أحمد", "دار الإفتاء", stated_as_decision=False)
    assert out["institution_decision"] is False and out["attribute_to_institution"] is False


def test_a_stated_decision_belongs_to_the_institution():
    out = F.author_vs_institution("أحمد", "دار الإفتاء", stated_as_decision=True)
    assert out["institution_decision"] is True


def test_a_publication_needs_its_institution():
    assert F.author_vs_institution("أحمد", "", True)["ok"] is False


def test_an_unsigned_fatwa_says_so():
    out = F.mufti_signature("")
    assert out["signature"] == "غير مذكور" and out["known"] is False


def test_a_signed_fatwa_names_its_mufti():
    assert F.mufti_signature("علي جمعة")["known"] is True


def test_issue_and_update_dates_are_kept_apart():
    out = F.fatwa_dates("٢٠١٠", "٢٠٢٠")
    assert out["issued"] == "٢٠١٠" and out["updated"] == "٢٠٢٠" and out["separate"] is True


def test_a_missing_date_is_flagged():
    assert F.fatwa_dates()["missing_date"] is True


def test_a_withdrawn_fatwa_is_not_shown_as_current():
    out = F.withdrawn_notice("سحبت لخطأ في النقل", "مسحوبة")
    assert out["show_as_current"] is False


def test_a_current_fatwa_may_be_shown():
    assert F.withdrawn_notice("", "سارية")["show_as_current"] is True


def test_an_unknown_fatwa_status_is_refused():
    assert F.withdrawn_notice("", "قديمة")["ok"] is False


def test_an_unstated_madhhab_stays_unstated():
    out = F.madhhab_field("", "النووي")
    assert out["madhhab"] == F.UNKNOWN_MADHHAB and out["inferred_from_name"] is False


def test_a_stated_madhhab_is_recorded():
    assert F.madhhab_field("الشافعي")["madhhab"] == "الشافعي"


def test_a_statement_cannot_be_called_mutamad_without_a_reference():
    assert F.shafii_attribution("النووي", True, "")["ok"] is False


def test_a_statement_with_its_reference_may_be_called_mutamad():
    out = F.shafii_attribution("النووي", True, "المجموع ١/٢٠")
    assert out["mutamad"] is True and out["reference"] == "المجموع ١/٢٠"


def test_attribution_needs_the_statements_owner():
    assert F.shafii_attribution("", False)["ok"] is False


def test_a_rank_term_needs_the_one_who_used_it():
    assert F.rank_term("المعتمد", "")["ok"] is False


def test_a_rank_term_with_its_source_is_recorded():
    out = F.rank_term("الراجح", "ابن حجر")
    assert out["rank"] == "الراجح" and out["source"] == "ابن حجر"


def test_an_unknown_rank_term_is_refused():
    assert F.rank_term("الأصح", "الكتاب")["ok"] is False


def test_a_rank_is_kept_as_the_reference_worded_it():
    out = F.statement_rank("الوجه", "قال: وهذا وجه ضعيف")
    assert out["auto_ordering"] is False and out["wording"]


def test_a_rank_needs_the_reference_wording():
    assert F.statement_rank("الوجه", "")["ok"] is False


def test_a_ruling_is_refused_in_a_mismatched_chapter():
    out = F.book_chapter("المجموع", "١", "باب الصلاة", "حكم الوضوء", chapter_matches=False)
    assert out["ok"] is False


def test_a_ruling_in_its_chapter_is_recorded():
    out = F.book_chapter("المجموع", "١", "باب الوضوء", "شروط الوضوء")
    assert out["chapter"] == "باب الوضوء" and out["book"] == "المجموع"


def test_a_reference_needs_a_book():
    assert F.book_chapter("")["ok"] is False


def test_a_secondary_source_is_declared_as_such():
    out = F.source_originality("المجموع", "مقال ملخص")
    assert out["via_secondary"] is True and "منقول بواسطة" in out["note"]


def test_an_original_source_needs_no_note():
    out = F.source_originality("المجموع")
    assert out["via_secondary"] is False and out["note"] is None


def test_an_unstated_ijma_says_it_is_not_established():
    out = F.ijma_claim()
    assert out["ijma"] is False and out["text"] == "لم يثبت لدي الإجماع"


def test_an_ijma_with_its_transmitter_is_recorded():
    out = F.ijma_claim("ابن المنذر", "الإجماع", "١/٢")
    assert out["ijma"] is True and out["place"] == "١/٢"


def test_an_ijma_needs_both_transmitter_and_book():
    assert F.ijma_claim("ابن المنذر", "")["ijma"] is False


def test_a_khilaf_claim_needs_two_documented_opinions():
    out = F.khilaf_claim([{"owner": "الشافعي", "source": "الأم"}])
    assert out["ok"] is False and out["documented"] == 1


def test_two_documented_opinions_establish_the_khilaf():
    out = F.khilaf_claim([{"owner": "الشافعي", "source": "الأم"},
                          {"owner": "أبو حنيفة", "source": "الأصل"}])
    assert out["documented_khilaf"] is True and len(out["opinions"]) == 2


def test_scope_conditions_are_shown_beside_the_ruling():
    out = F.scope_limits(["إذا كان قادرًا", "في غير وقت الضرورة"])
    assert out["restricted"] is True and out["generalize"] is False


def test_a_ruling_without_conditions_is_not_generalised_automatically():
    out = F.scope_limits([])
    assert out["restricted"] is False and out["generalize"] is False


def test_a_fatwa_is_not_a_binding_judgement():
    out = F.act_type("فتوى")
    assert out["binding"] is False and "إلزام" in out["difference"]


def test_a_court_ruling_is_binding():
    assert F.act_type("قضاء")["binding"] is True


def test_an_unknown_act_type_is_refused():
    assert F.act_type("وصية")["ok"] is False


def test_a_sermon_is_not_a_fatwa():
    out = F.source_type("موعظة")
    assert out["may_extract_binding_ruling"] is False


def test_a_fatwa_source_may_yield_a_ruling():
    assert F.source_type("فتوى")["may_extract_binding_ruling"] is True


def test_an_unknown_source_type_is_refused():
    assert F.source_type("منشور")["ok"] is False

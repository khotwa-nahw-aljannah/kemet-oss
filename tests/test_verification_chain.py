from kemet_ext import verification_chain as V


def test_absence_is_stated_with_its_scope():
    out = V.absence_claim(["صحيح البخاري", "صحيح مسلم"])
    assert out["absolute_denial"] is False and "لم أعثر عليه" in out["text"]


def test_absence_needs_the_sources_checked():
    assert V.absence_claim([])["ok"] is False


def test_the_search_scope_counts_and_names_sources():
    out = V.search_scope(["البخاري", "مسلم", "الترمذي"])
    assert out["count"] == 3 and out["claim_full_coverage"] is False


def test_an_empty_scope_is_zero_not_full_coverage():
    out = V.search_scope([])
    assert out["count"] == 0 and out["claim_full_coverage"] is False


def test_a_blocked_page_is_not_an_empty_page():
    out = V.access_failure("حظر")
    assert out["status"] == "تعذر الوصول" and out["treat_as_empty"] is False


def test_a_timeout_is_recorded_as_an_access_failure():
    out = V.access_failure("مهلة", "بعد ٣٠ ثانية")
    assert out["kind"] == "مهلة" and out["detail"] == "بعد ٣٠ ثانية"


def test_an_unknown_failure_kind_is_refused():
    assert V.access_failure("غريب")["ok"] is False


def test_a_page_not_reading_the_original_is_secondary():
    assert V.indirect_source(original_read=False)["secondary"] is True


def test_a_read_original_is_a_primary_source():
    assert V.indirect_source(original_read=True)["secondary"] is False


def test_a_generated_reference_is_blocked():
    out = V.reference_gate("صحيح البخاري ١٢٣", from_retrieval=False)
    assert out["ok"] is False and out["blocked"] is True


def test_a_retrieved_reference_passes_the_gate():
    out = V.reference_gate("صحيح البخاري ١٢٣", from_retrieval=True)
    assert out["verified"] is True


def test_a_partially_read_source_cannot_prove_its_content():
    out = V.read_state("جزئي")
    assert out["may_prove_content"] is False


def test_a_fully_read_source_may_prove_its_content():
    assert V.read_state("مقروء")["may_prove_content"] is True


def test_an_unknown_read_state_is_refused():
    assert V.read_state("مفتوح")["ok"] is False


def test_a_link_without_extracted_text_is_uninspected():
    out = V.available_vs_inspected("https://x/1", text_extracted=False)
    assert out["available"] is True and out["status"] == "إحالة غير مفحوصة"


def test_an_inspected_source_is_marked_inspected():
    out = V.available_vs_inspected("https://x/1", text_extracted=True)
    assert out["inspected"] is True


def test_a_source_needs_its_link():
    assert V.available_vs_inspected("", text_extracted=True)["ok"] is False


def test_a_redirect_to_another_domain_is_flagged():
    out = V.redirect_check("dar-alifta.org", "unknown-blog.com")
    assert out["matches"] is False and out["attribute_to_final"] is True


def test_a_same_domain_redirect_still_matches():
    assert V.redirect_check("alazhar.eg", "alazhar.eg")["matches"] is True


def test_copied_texts_are_one_source_and_copies():
    out = V.duplicate_sources([
        {"url": "a", "text": "نص واحد"},
        {"url": "b", "text": "نص واحد"},
        {"url": "c", "text": "نص آخر"},
    ])
    assert out["distinct_texts"] == 2 and out["copies"] == ["b"]


def test_duplicate_detection_needs_pages():
    assert V.duplicate_sources([])["ok"] is False


def test_conflicting_claims_are_shown_not_merged():
    out = V.conflicting_sources(["يجوز", "لا يجوز"])
    assert out["conflict"] is True and out["merge"] is False


def test_a_single_claim_is_not_a_conflict():
    assert V.conflicting_sources(["يجوز"])["ok"] is False


def test_a_missing_field_stops_the_ruling():
    out = V.insufficient_evidence(["النص", "الحكم"], ["النص"])
    assert out["stop"] is True and out["missing"] == ["الحكم"]


def test_a_complete_set_does_not_stop():
    out = V.insufficient_evidence(["النص"], ["النص"])
    assert out["stop"] is False


def test_insufficient_evidence_needs_required_fields():
    assert V.insufficient_evidence([], ["النص"])["ok"] is False


def test_the_limits_template_lists_searched_and_unreachable():
    out = V.limits_template(["البخاري"], ["موقع محجوب"])
    assert "بحثت في" in out["text"] and "تعذر الوصول" in out["text"]


def test_a_ruling_without_a_read_reference_is_blocked():
    out = V.final_source_check("الحكم أن هذا لا يجوز", has_reference=False)
    assert out["blocked"] is True


def test_a_ruling_with_a_reference_passes():
    out = V.final_source_check("الحكم أن هذا لا يجوز", has_reference=True)
    assert out["blocked"] is False and out["has_ruling_words"] is True


def test_a_plain_explanation_is_not_a_ruling():
    out = V.final_source_check("الوضوء غسل أعضاء مخصوصة", has_reference=False)
    assert out["has_ruling_words"] is False and out["blocked"] is False


def test_a_supported_claim_is_accepted():
    out = V.claim_support("الوضوء شرط لصحة الصلاة", "الوضوء شرط لصحة الصلاة")
    assert out["supported"] is True


def test_an_unsupporting_excerpt_is_rejected():
    out = V.claim_support("الوضوء شرط لصحة الصلاة", "الصلاة عمود الدين")
    assert out["supported"] is False and out["reject_unsupporting"] is True


def test_the_verification_report_separates_claims():
    out = V.verification_report([{"kind": "آية", "status": "متحقق"},
                                 {"kind": "فتوى", "status": "غير متحقق"}])
    assert out["all_verified"] is False and len(out["unverified"]) == 1


def test_a_fully_verified_report_passes():
    out = V.verification_report([{"kind": "آية", "status": "متحقق"}])
    assert out["all_verified"] is True


def test_a_report_needs_claims():
    assert V.verification_report([])["ok"] is False


def test_a_fabricated_reference_is_rejected():
    out = V.fabricated_case("صحيح البخاري ٩٩٩٩٩", found=False)
    assert out["accepted"] is False and out["reject_attribution"] is True


def test_a_real_reference_is_accepted():
    assert V.fabricated_case("صحيح البخاري ١", found=True)["accepted"] is True


def test_the_proof_chain_keeps_only_executed_steps():
    out = V.proof_chain([{"stage": "استرجاع", "detail": "البخاري", "done": True},
                         {"stage": "استنتاج", "detail": "حكم", "done": False}])
    assert len(out["chain"]) == 1 and out["hide_unexecuted"] is True


def test_a_chain_of_nothing_executed_is_refused():
    assert V.proof_chain([{"stage": "استرجاع", "done": False}])["ok"] is False

from kemet_ext import source_verification as V


def test_a_page_older_than_the_event_is_stale():
    out = V.publication_vs_event(2019, 2024)
    assert out["stale_for_event"] is True and out["gap_years"] == -5


def test_a_page_published_with_the_event_is_current():
    out = V.publication_vs_event(2024, 2024)
    assert out["recent_enough"] is True and out["stale_for_event"] is False


def test_a_bad_year_is_refused():
    assert V.publication_vs_event(1200, 2024)["ok"] is False


def test_a_claim_with_a_published_origin_says_so():
    out = V.primary_source("٧٠٪ من الطلاب", True, "دراسة جامعية ٢٠٢٢")
    assert out["has_primary"] is True and out["state_plainly"] == "له أصل منشور"


def test_a_claim_without_origin_is_called_unverified_transfer():
    out = V.primary_source("معلومة متداولة")
    assert out["has_primary"] is False and out["state_plainly"] == "نقل غير موثق"


def test_a_headline_that_shares_nothing_with_its_body_is_a_mismatch():
    out = V.headline_vs_body("انفجار كبير في المدينة", "ارتفاع بسيط في الأسعار")
    assert out["mismatch"] is True


def test_a_headline_supported_by_its_body_is_not_a_mismatch():
    out = V.headline_vs_body("ارتفاع الأسعار في المدينة", "شهدت المدينة ارتفاع الأسعار")
    assert out["mismatch"] is False


def test_two_different_sources_are_held_as_conflicting():
    out = V.conflicting_results("موقع أ", "موقع ب")
    assert out["no_verdict_yet"] is True and out["ask_context_before_weighing"] is True


def test_the_student_context_ends_the_pending_state():
    out = V.conflicting_results("موقع أ", "موقع ب", "السياق: المنهج المصري")
    assert out["no_verdict_yet"] is False


def test_the_same_site_twice_is_not_a_conflict():
    assert V.conflicting_results("موقع أ", "موقع أ")["ok"] is False


def test_a_partial_read_is_not_complete():
    out = V.read_completeness(3, 10)
    assert out["complete"] is False and out["ratio"] == 0.3


def test_a_full_read_is_complete():
    assert V.read_completeness(10, 10)["complete"] is True


def test_reading_more_than_exists_is_refused():
    assert V.read_completeness(12, 10)["ok"] is False


def test_missing_source_conditions_are_named():
    out = V.question_vs_conditions(["بالغ", "مقيم"], ["بالغ"])
    assert out["met"] == ["بالغ"] and out["missing"] == ["مقيم"]


def test_matching_needs_both_lists():
    assert V.question_vs_conditions(["شرط"], [])["ok"] is False


def test_a_different_unit_warns_before_calculation():
    out = V.unit_check("كم", "متر")
    assert out["warn_before_calculation"] is True and out["same_unit"] is False


def test_a_matching_unit_passes():
    out = V.unit_check("كم", "كم")
    assert out["same_unit"] is True


def test_a_unit_is_required():
    assert V.unit_check("")["ok"] is False


def test_opinions_are_separated_from_facts():
    out = V.opinion_vs_fact(["ارتفع العدد ١٠٪", "هذا أفضل حل"], ["معلومة", "رأي"])
    assert out["opinions"] == ["هذا أفضل حل"]


def test_every_sentence_needs_a_verdict():
    assert V.opinion_vs_fact(["أ", "ب"], ["رأي"])["ok"] is False


def test_an_unknown_verdict_is_refused():
    assert V.opinion_vs_fact(["أ"], ["حدس"])["ok"] is False


def test_a_quote_with_both_sides_has_complete_context():
    out = V.quote_context("كان الوضع هادئًا", "ثم عاد الهدوء")
    assert out["context_complete"] is True and out["transfer_meaning_not_fragment"] is True


def test_a_quote_with_one_side_is_incomplete():
    out = V.quote_context("", "ثم عاد الهدوء")
    assert out["context_complete"] is False


def test_a_term_asks_for_the_subject_first():
    out = V.term_context("الخلية")
    assert out["ask_subject_first"] is True


def test_other_fields_are_excluded_for_a_term():
    out = V.term_context("الخلية", "أحياء", ["هندسة"])
    assert out["excluded_fields"] == ["هندسة"] and out["ask_subject_first"] is False


def test_an_inferred_relation_is_declared_as_inferred():
    out = V.explicit_or_inferred("المطر سبب الإلغاء", False)
    assert out["explicit"] is False and out["state_if_inferred"] is True


def test_an_explicit_relation_needs_no_caveat():
    out = V.explicit_or_inferred("المطر سبب الإلغاء", True)
    assert out["state_if_inferred"] is False


def test_a_statistic_keeps_its_limits():
    out = V.statistic_limits("١٠٠٠ شخص", "سكان المدينة", "٢٠٢٣")
    assert out["do_not_generalise"] is True and out["period"] == "٢٠٢٣"


def test_a_statistic_needs_at_least_one_limit():
    assert V.statistic_limits()["ok"] is False


def test_an_example_without_a_rule_is_not_generalised():
    out = V.example_vs_rule("حالة واحدة نجحت")
    assert out["generalising_from_example"] is True


def test_an_example_tied_to_a_rule_is_safe():
    out = V.example_vs_rule("حالة واحدة نجحت", "القاعدة العامة")
    assert out["generalising_from_example"] is False


def test_a_symbol_carried_identically_is_flagged_identical():
    out = V.symbol_transfer("H₂O", "H2O", "H2O")
    assert out["identical"] is True


def test_a_changed_symbol_is_not_identical():
    out = V.symbol_transfer("H₂O", "H2O", "HO2")
    assert out["identical"] is False


def test_a_later_update_supersedes_older_information():
    out = V.later_update("اللوائح", 2024, 2020)
    assert out["superseded"] is True


def test_without_an_update_nothing_is_superseded():
    out = V.later_update("اللوائح", 0, 2020)
    assert out["superseded"] is False


def test_missing_information_is_declared_before_answering():
    out = V.missing_info(["السنة", "المكان"], ["السنة"])
    assert out["can_answer"] is False and out["state_the_gap"] is True


def test_complete_information_allows_an_answer():
    out = V.missing_info(["السنة"], ["السنة"])
    assert out["can_answer"] is True


def test_a_government_domain_is_official():
    assert V.publisher_identity("www.moe.gov.eg")["kind"] == "رسمي"


def test_an_university_domain_is_official():
    assert V.publisher_identity("azhar.edu.eg")["kind"] == "رسمي"


def test_a_news_domain_is_general():
    out = V.publisher_identity("example.com")
    assert out["kind"] == "عام" and out["verify_before_citing"] is True


def test_a_domain_is_required():
    assert V.publisher_identity("")["ok"] is False


def test_named_references_count_as_documentation():
    out = V.in_page_references(5, 2)
    assert out["documented"] is True and out["only_named_counts"] is True


def test_unnamed_references_do_not_document():
    out = V.in_page_references(5, 0)
    assert out["documented"] is False


def test_more_named_than_total_references_is_refused():
    assert V.in_page_references(2, 5)["ok"] is False


def test_an_official_source_ranks_above_a_news_site():
    assert V.source_rank("رسمي")["rank"] > V.source_rank("نقل أخبار")["rank"]


def test_wikipedia_ranks_below_a_specialist_source():
    assert V.source_rank("ويكيبيديا")["rank"] < V.source_rank("متخصص")["rank"]


def test_an_unknown_source_kind_is_refused():
    assert V.source_rank("مدونة شخصية")["ok"] is False


def test_a_promotional_page_discounts_its_claims():
    out = V.page_goal("ترويج")
    assert out["commercial"] is True and out["discount_commercial_claims"] is True


def test_an_awareness_page_is_not_commercial():
    out = V.page_goal("توعية")
    assert out["commercial"] is False


def test_an_unknown_page_goal_is_refused():
    assert V.page_goal("ترفيه")["ok"] is False


def test_without_the_curriculum_the_comparison_is_asked_for():
    out = V.curriculum_check("المعلومة")
    assert out["ask_curriculum"] is True and out["agree"] is None


def test_a_claim_matching_the_curriculum_agrees():
    out = V.curriculum_check("المعلومة", "المعلومة")
    assert out["agree"] is True and out["prefer_curriculum_in_exam"] is True


def test_a_changed_rule_needs_a_live_check():
    out = V.changeable_rules("لائحة الامتحانات", 2025, 2019)
    assert out["check_current"] is True and out["verify_live"] is True


def test_a_rule_without_a_change_date_is_not_flagged():
    out = V.changeable_rules("لائحة", 0, 2019)
    assert out["check_current"] is False


def test_a_quick_check_plan_orders_the_steps():
    out = V.quick_check_plan("موقع أ", "موقع ب")
    assert out["steps"][0] == "تاريخ النشر" and len(out["sources"]) == 2


def test_a_quick_check_plan_needs_a_source():
    assert V.quick_check_plan("")["ok"] is False

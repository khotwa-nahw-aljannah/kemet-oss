from kemet_ext import rumor_and_limits as R


def test_alarm_language_is_detected_and_a_source_is_asked_for():
    out = R.alarm_language("انشر بسرعة قبل الحذف!!", ["بسرعة", "قبل الحذف"])
    assert out["alarming"] is True and out["ask_source"] is True


def test_a_calm_message_is_not_alarming():
    out = R.alarm_language("أعلنت الوزارة النتيجة", ["بسرعة"])
    assert out["alarming"] is False


def test_alarm_markers_are_required():
    assert R.alarm_language("نص", [])["ok"] is False


def test_a_long_forward_chain_is_anonymous():
    out = R.forwarded_origin("رسالة محوّلة", 4)
    assert out["anonymous"] is True and out["ask_original_author"] is True


def test_a_short_chain_is_not_anonymous():
    out = R.forwarded_origin("رسالة", 1)
    assert out["anonymous"] is False


def test_a_negative_chain_length_is_refused():
    assert R.forwarded_origin("رسالة", -1)["ok"] is False


def test_an_exam_rumor_is_confirmed_only_by_an_official_announcement():
    out = R.seasonal_exam_rumor("تأجيل الامتحانات")
    assert out["confirmed"] is False and out["check_official_channel"] is True


def test_a_medical_claim_without_reference_needs_professional_review():
    out = R.medical_claim("عشبة تعالج السكري")
    assert out["professional_review"] is True and out["no_personal_treatment_advice"] is True


def test_a_medical_claim_with_a_reference_passes_review():
    out = R.medical_claim("جرعة", "منشور وزارة الصحة")
    assert out["professional_review"] is False


def test_an_image_alone_cannot_confirm_a_claim():
    out = R.circulated_media("صورة")
    assert out["cannot_confirm_from_image_alone"] is True


def test_media_with_context_is_recorded():
    out = R.circulated_media("فيديو", True)
    assert out["context"] is True


def test_an_unknown_media_kind_is_refused():
    assert R.circulated_media("ملصق")["ok"] is False


def test_a_changed_year_marks_a_recycled_message():
    out = R.date_number_tampering(2022, 2024, 10, 10)
    assert out["recycled"] is True and out["year_changed"] is True


def test_a_changed_number_marks_a_recycled_message():
    out = R.date_number_tampering(2024, 2024, 10, 15)
    assert out["number_changed"] is True


def test_identical_dates_and_numbers_are_not_recycled():
    out = R.date_number_tampering(2024, 2024, 10, 10)
    assert out["recycled"] is False


def test_an_unverified_religious_claim_is_not_attributed():
    out = R.religious_claim("حديث منتشر")
    assert out["verified"] is False and out["do_not_attribute_unverified"] is True


def test_a_verified_religious_claim_records_its_source():
    out = R.religious_claim("حديث", "صحيح البخاري")
    assert out["verified"] is True


def test_a_shortened_link_is_suspicious():
    out = R.suspicious_link("https://bit.ly/abc")
    assert out["shortened"] is True and out["suspicious"] is True


def test_a_link_on_another_domain_is_suspicious():
    out = R.suspicious_link("https://evil.example/x", "moe.gov.eg")
    assert out["suspicious"] is True


def test_a_plain_link_without_a_known_domain_is_not_flagged():
    out = R.suspicious_link("https://example.org/page")
    assert out["suspicious"] is False


def test_a_clipped_line_needs_the_full_context():
    out = R.clipped_line("ارتفاع الأسعار بنسبة ٥٪", "الأسعار ارتفعت")
    assert out["needs_full_context"] is True


def test_a_clipped_line_with_context_is_complete():
    out = R.clipped_line("خبر", "اقتطاع", "السياق الكامل")
    assert out["needs_full_context"] is False


def test_two_different_accounts_are_both_shown_without_a_single_verdict():
    out = R.two_accounts("رواية أولى", "رواية ثانية")
    assert out["show_both"] is True and out["no_single_verdict"] is True


def test_two_identical_accounts_are_not_a_contradiction():
    out = R.two_accounts("رواية", "رواية")
    assert out["contradict"] is False


def test_breaking_news_waits_for_an_official_statement():
    out = R.breaking_news("خبر عن مؤسسة")
    assert out["wait_for_official"] is True


def test_a_bundled_rumour_list_is_checked_item_by_item():
    out = R.bundled_rumors(["شائعة أولى", "شائعة ثانية"])
    assert out["check_each_separately"] is True and out["count"] == 2


def test_a_bundle_needs_two_items():
    assert R.bundled_rumors(["واحدة"])["ok"] is False


def test_forwarding_is_blocked_until_verified():
    out = R.forward_rule("رسالة متداولة")
    assert out["rule"] == "توقف قبل إعادة التوجيه" and out["forward_allowed"] is False


def test_forwarding_is_allowed_after_verification():
    out = R.forward_rule("رسالة", "بعد التحقق")
    assert out["forward_allowed"] is True


def test_an_unverified_danger_is_not_spread():
    out = R.imminent_danger("خطر وشيك")
    assert out["unverified_danger"] is True and out["do_not_spread"] is True


def test_danger_with_a_competent_authority_is_recorded():
    out = R.imminent_danger("خطر", "الدفاع المدني")
    assert out["unverified_danger"] is False


def test_a_data_request_is_a_phishing_pattern():
    out = R.data_request("أرسل بياناتك للتحقق", ["الرقم القومي", "كلمة المرور"])
    assert out["phishing_pattern"] is True and out["never_share"] == ["الرقم القومي", "كلمة المرور"]


def test_a_data_request_needs_fields():
    assert R.data_request("رسالة", [])["ok"] is False


def test_a_result_is_documented_in_two_sentences():
    out = R.document_result("الخبر", "غير موجود في المصدر", "لا ذكر له في الصفحة")
    assert out["two_sentences_max"] == 2


def test_an_unknown_verdict_is_refused():
    assert R.document_result("خبر", "ربما")["ok"] is False


def test_no_readable_source_is_stated_without_guessing():
    out = R.no_readable_source("قانون جديد")
    assert out["say_no_source"] is True and out["guess"] is False


def test_absence_is_distinguished_from_falsehood():
    out = R.absence_vs_falsehood("غير موجود في المصدر")
    assert out["means_absent"] is True and out["means_wrong"] is False


def test_falsehood_is_distinguished_from_absence():
    out = R.absence_vs_falsehood("غير صحيح")
    assert out["means_wrong"] is True and out["distinguish"] is True


def test_an_unknown_absence_verdict_is_refused():
    assert R.absence_vs_falsehood("مشكوك")["ok"] is False


def test_ambiguity_in_the_question_is_named_before_answering():
    out = R.question_ambiguity("اشرح القانون", ["أي قانون؟"])
    assert out["clear"] is False and out["ask_before_answering"] is True


def test_a_clear_question_needs_no_question_back():
    out = R.question_ambiguity("اشرح قانون نيوتن الأول")
    assert out["clear"] is True


def test_conflicting_evidence_lowers_confidence():
    out = R.confidence("متضاربة", 2)
    assert out["confidence"] == "منخفضة" and out["state_it"] is True


def test_strong_evidence_from_two_sources_gives_high_confidence():
    out = R.confidence("قوية", 2)
    assert out["confidence"] == "عالية" and out["state_it"] is False


def test_an_unknown_evidence_quality_is_refused():
    assert R.confidence("ممتازة", 2)["ok"] is False


def test_no_search_result_explains_the_tool_limit():
    out = R.search_tool_limit("قانون ٢٠٢٥", 0)
    assert out["no_precise_result"] is True and out["explain_tool_limit"] is True


def test_a_found_result_does_not_trigger_the_limit_note():
    out = R.search_tool_limit("قانون", 3)
    assert out["explain_tool_limit"] is False


def test_estimates_are_labelled_separately_from_proven_facts():
    out = R.proven_vs_estimated(["النص يذكر الرقم"], ["السبب محتمل"])
    assert out["label_estimates"] is True and out["estimated"] == ["السبب محتمل"]


def test_a_question_on_a_false_premise_is_corrected_first():
    out = R.wrong_premise("لماذا حُذف القانون؟", "القانون حُذف")
    assert out["correct_before_answering"] is True


def test_a_true_premise_needs_no_correction():
    out = R.wrong_premise("لماذا؟", "القانون موجود", True)
    assert out["correct_before_answering"] is False


def test_a_figure_dependent_question_states_the_text_limit():
    out = R.text_only_limits(True)
    assert out["state_limit"] is True and out["ask_for_image_or_description"] is True


def test_a_textual_question_needs_no_limit():
    out = R.text_only_limits(False)
    assert out["state_limit"] is False


def test_referring_to_the_teacher_requires_a_reason():
    out = R.refer_to_teacher("مسألة خلافية في المذهب")
    assert out["refer"] is True and out["targets"] == ["الأستاذ", "الكتاب المقرر"]


def test_referring_without_a_reason_is_refused():
    assert R.refer_to_teacher("")["ok"] is False


def test_safe_and_uncertain_conclusions_are_separated():
    out = R.safe_conclusion(["النص يذكر الحكم"], ["تفصيل غير مذكور"])
    assert out["safe"] == ["النص يذكر الحكم"] and out["stop"] == ["تفصيل غير مذكور"]
    assert out["stop_where_evidence_ends"] is True

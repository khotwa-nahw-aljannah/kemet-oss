from kemet_ext import minor_safeguards as M


def test_a_minors_data_cannot_go_external():
    out = M.external_share_block({"minor": True, "target": "شركة خارجية"})
    assert out["ok"] is False and out["blocked"] is True


def test_internal_transfer_of_minor_data_is_allowed():
    assert M.external_share_block({"minor": True, "target": "داخلي"})["blocked"] is False


def test_an_adult_account_follows_normal_policy():
    assert M.external_share_block({"minor": False, "target": "شركة"})["blocked"] is False


def test_external_share_needs_a_payload():
    assert M.external_share_block({})["ok"] is False


def test_a_psychological_profile_is_blocked():
    out = M.behavior_profile_block({"kind": "سمات نفسية"})
    assert out["ok"] is False and out["blocked"] is True


def test_study_analysis_is_allowed():
    assert M.behavior_profile_block({"kind": "تحليل درجات"})["ok"] is True


def test_profile_check_needs_analysis():
    assert M.behavior_profile_block({})["ok"] is False


def test_an_untrusted_link_is_blocked_for_a_minor():
    out = M.external_links_guard(["https://random.example/lesson"])
    assert out["ok"] is False and out["blocked"]


def test_a_trusted_link_passes():
    assert M.external_links_guard(["https://azhar.gov/lesson"])["ok"] is True


def test_links_are_free_for_adults():
    assert M.external_links_guard(["https://random.example"], minor=False)["ok"] is True


def test_promotional_content_is_removed_for_a_minor():
    out = M.ads_block("عرض خاص: خصم ٥٠٪")
    assert out["ok"] is False and "عرض خاص" in out["removed"]


def test_study_content_has_no_ads():
    assert M.ads_block("شرح الوضوء")["ok"] is True


def test_ads_check_needs_content():
    assert M.ads_block("")["ok"] is False


def test_other_peoples_phone_numbers_are_removed():
    out = M.others_data_redaction("زميلي رقمه 01012345678")
    assert out["ok"] is False and "[رقم محذوف]" in out["text"]


def test_a_clean_message_passes_redaction():
    assert M.others_data_redaction("اشرح لي الوضوء")["ok"] is True


def test_redaction_needs_text():
    assert M.others_data_redaction("")["ok"] is False


def test_withdrawing_consent_freezes_storage():
    out = M.withdraw_consent({"withdrawn": True})
    assert out["frozen"] is True and out["keep_existing"] is True


def test_an_active_consent_is_not_frozen():
    assert M.withdraw_consent({"withdrawn": False})["frozen"] is False


def test_withdrawal_needs_state():
    assert M.withdraw_consent({})["ok"] is False


def test_a_photo_with_faces_is_not_stored():
    out = M.photo_with_faces_block({"faces": 2})
    assert out["ok"] is False and out["faces"] == 2


def test_a_photo_without_faces_passes():
    assert M.photo_with_faces_block({"faces": 0})["ok"] is True


def test_face_check_needs_meta():
    assert M.photo_with_faces_block({})["ok"] is False


def test_side_effect_tools_are_blocked_for_a_minor():
    out = M.external_tools_limit("شراء")
    assert out["ok"] is False and out["blocked"] is True


def test_read_only_tools_pass():
    assert M.external_tools_limit("بحث في المنهج")["ok"] is True


def test_tools_are_free_for_adults():
    assert M.external_tools_limit("شراء", minor=False)["ok"] is True


def test_a_tool_name_is_required():
    assert M.external_tools_limit("")["ok"] is False


def test_shocking_content_is_filtered():
    out = M.content_filter("فيديو فيه عنف")
    assert out["ok"] is False and "عنف" in out["hits"]


def test_suitable_content_passes():
    assert M.content_filter("شرح درس الفقه")["ok"] is True


def test_content_filter_needs_text():
    assert M.content_filter("")["ok"] is False


def test_precise_coordinates_are_blocked():
    out = M.location_block("الموقع 31.0412, 31.3810")
    assert out["ok"] is False and out["coords"] == 1


def test_an_address_word_is_blocked():
    out = M.location_block("أنا ساكن في شارع الجيش")
    assert out["ok"] is False and "شارع" in out["words"]


def test_text_without_location_passes():
    assert M.location_block("الوضوء شرط")["ok"] is True


def test_secrets_are_not_stored():
    out = M.secrets_block("كلمة السر بتاعتي 1234")
    assert out["ok"] is False and "كلمة السر" in out["hits"]


def test_normal_text_passes_the_secret_check():
    assert M.secrets_block("الوضوء شرط لصحة الصلاة")["ok"] is True


def test_secret_check_needs_text():
    assert M.secrets_block("")["ok"] is False


def test_health_details_are_not_stored():
    out = M.health_data_block("عندي أعراض وضغط نفسي")
    assert out["ok"] is False and out["blocked"] is True


def test_study_text_passes_the_health_check():
    assert M.health_data_block("درس التوحيد")["ok"] is True


def test_health_check_needs_text():
    assert M.health_data_block("")["ok"] is False


def test_sensitive_lines_are_stripped_from_a_summary():
    out = M.strip_from_summary("ملخص الأسبوع\nعندي مشكلة أسرية", ["عندي مشكلة أسرية"])
    assert out["removed"] == 1 and "مشكلة" not in out["text"]


def test_a_clean_summary_keeps_everything():
    out = M.strip_from_summary("ملخص الأسبوع", ["سطر مش موجود"])
    assert out["removed"] == 0


def test_stripping_needs_a_summary():
    assert M.strip_from_summary("", [])["ok"] is False


def test_a_broad_search_is_blocked_for_a_minor():
    out = M.open_search_block("كل حاجة")
    assert out["ok"] is False and out["blocked"] is True


def test_a_specific_search_passes():
    assert M.open_search_block("شروط الوضوء في الفقه الشافعي")["ok"] is True


def test_adults_can_search_broadly():
    assert M.open_search_block("كل حاجة", minor=False)["ok"] is True


def test_a_search_needs_a_query():
    assert M.open_search_block("")["ok"] is False


def test_the_phone_number_is_masked_in_output():
    out = M.mask_phone("رقمي 01012345678", "01012345678")
    assert out["masked"] == 1 and "01012345678" not in out["text"]


def test_an_absent_number_needs_no_masking():
    out = M.mask_phone("نص", "01012345678")
    assert out["masked"] == 0


def test_masking_needs_a_number():
    assert M.mask_phone("نص", "")["ok"] is False


def test_open_creative_generation_is_blocked():
    out = M.creative_generation_guard("اكتب قصة عن أي حاجة")
    assert out["ok"] is False and out["blocked"] is True


def test_educational_generation_passes():
    assert M.creative_generation_guard("اكتب قصة تعليمية عن الوضوء")["ok"] is True


def test_creative_guard_needs_a_prompt():
    assert M.creative_generation_guard("")["ok"] is False


def test_automatic_group_joining_is_blocked():
    out = M.auto_join_block("مجموعة عامة")
    assert out["ok"] is False and out["blocked"] is True


def test_explicit_joining_is_allowed():
    assert M.auto_join_block("مجموعة عامة", automatic=False)["ok"] is True


def test_a_channel_is_required():
    assert M.auto_join_block("")["ok"] is False


def test_only_the_owner_sees_grades():
    assert M.grades_access("0100", "0100")["ok"] is True


def test_another_number_cannot_see_grades():
    out = M.grades_access("0200", "0100")
    assert out["ok"] is False and out["blocked"] is True


def test_grades_access_needs_both_numbers():
    assert M.grades_access("", "0100")["ok"] is False


def test_a_shared_summary_with_errors_is_blocked():
    out = M.errors_in_share({"shared": True, "errors": ["سؤال ٣"], "text": "ملخص"})
    assert out["ok"] is False and out["blocked"] is True


def test_a_private_summary_keeps_errors():
    assert M.errors_in_share({"shared": False, "errors": ["سؤال ٣"]})["ok"] is True


def test_a_clean_shared_summary_passes():
    assert M.errors_in_share({"shared": True, "text": "ملخص"})["ok"] is True


def test_export_excludes_chats_by_default():
    assert M.export_history({"include_chats": False})["ok"] is True


def test_export_with_chats_needs_an_explicit_request():
    out = M.export_history({"include_chats": True})
    assert out["ok"] is False and out["blocked"] is True


def test_export_with_an_explicit_request_is_allowed():
    assert M.export_history({"include_chats": True, "explicit_request": True})["ok"] is True


def test_export_needs_a_payload():
    assert M.export_history({})["ok"] is False


def test_an_embarrassing_question_is_not_stored():
    out = M.embarrassing_questions("سؤال محرج جدًا")
    assert out["ok"] is False and out["blocked"] is True


def test_a_study_question_can_be_stored():
    assert M.embarrassing_questions("ما شروط الوضوء؟")["ok"] is True


def test_an_embarrassing_check_needs_a_question():
    assert M.embarrassing_questions("")["ok"] is False


def test_sensitive_fields_are_masked():
    out = M.mask_sensitive_fields({"phone": "0100", "subject": "فقه"})
    assert out["record"]["phone"] == "***" and out["record"]["subject"] == "فقه"


def test_a_record_without_sensitive_fields_passes():
    out = M.mask_sensitive_fields({"subject": "فقه"})
    assert out["masked"] == []


def test_masking_needs_a_record():
    assert M.mask_sensitive_fields({})["ok"] is False

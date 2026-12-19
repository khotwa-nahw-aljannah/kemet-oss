from kemet_ext import privacy_audit as P


def test_an_active_link_is_valid():
    assert P.share_link_validity({"expires_at": 100}, 50)["valid"] is True


def test_an_expired_link_is_invalid():
    assert P.share_link_validity({"expires_at": 40}, 50)["valid"] is False


def test_a_revoked_link_is_invalid_even_before_expiry():
    assert P.share_link_validity({"expires_at": 100, "revoked": True}, 50)["valid"] is False


def test_a_link_whose_purpose_is_done_is_closed():
    assert P.share_link_validity({"expires_at": 100, "purpose_done": True}, 50)["valid"] is False


def test_a_link_without_an_expiry_is_closed():
    assert P.share_link_validity({"owner": "stu-1"}, 50)["valid"] is False


def test_no_link_is_refused():
    assert P.share_link_validity({}, 1)["ok"] is False


def test_a_complete_consent_log_passes():
    out = P.consent_log([{"item": "ans-1", "scope": "شخص واحد", "consent": True, "at": 5}])
    assert out["ok"] is True and out["entries"][0]["scope"] == "شخص واحد"


def test_an_incomplete_consent_entry_is_reported():
    out = P.consent_log([{"item": "ans-1", "consent": True}])
    assert out["ok"] is False and len(out["incomplete"]) == 1


def test_an_empty_consent_log_fails():
    assert P.consent_log([])["ok"] is False


def test_recorded_consent_can_be_proven():
    log = P.consent_log([{"item": "ans-1", "scope": "مجموعة", "consent": True, "at": 5}])["entries"]
    assert P.verify_consent(log, "ans-1", "مجموعة")["ok"] is True


def test_a_refusal_cannot_be_turned_into_sharing():
    log = P.consent_log([{"item": "ans-1", "scope": "مجموعة", "consent": False}])["entries"]
    assert P.verify_consent(log, "ans-1", "مجموعة")["ok"] is False


def test_sharing_without_a_recorded_consent_is_blocked():
    assert P.verify_consent([], "ans-1", "رابط")["ok"] is False


def test_a_component_gets_only_its_fields():
    out = P.scope_limiter("المصحح", ["answers"])
    assert out["ok"] is True and out["fields"] == ["answers"]


def test_a_component_asking_for_more_is_refused():
    out = P.scope_limiter("الملخص", ["answers", "grades"])
    assert out["ok"] is False and set(out["extra"]) == {"answers", "grades"}


def test_an_unknown_component_is_refused():
    assert P.scope_limiter("مجهول", ["answers"])["ok"] is False


def test_the_owner_can_open_the_attachment():
    assert P.attachment_ownership({"owner": "stu-1"}, "stu-1")["ok"] is True


def test_another_student_cannot_open_the_attachment():
    out = P.attachment_ownership({"owner": "stu-1"}, "stu-2")
    assert out["ok"] is False and out["blocked"] is True


def test_an_unowned_attachment_is_refused():
    assert P.attachment_ownership({}, "stu-1")["ok"] is False


def test_foreign_search_results_are_removed():
    out = P.personal_search_guard([{"owner": "stu-1"}, {"owner": "stu-2"}], "stu-1")
    assert out["ok"] is False and len(out["foreign"]) == 1


def test_own_search_results_pass():
    assert P.personal_search_guard([{"owner": "stu-1"}], "stu-1")["ok"] is True


def test_no_search_results_fails():
    assert P.personal_search_guard([], "stu-1")["ok"] is False


def test_audit_logs_are_grouped_per_student():
    out = P.audit_separation([{"owner": "a"}, {"owner": "a"}, {"owner": "b"}])
    assert out["ok"] is True and out["by_owner"] == {"a": 2, "b": 1}


def test_an_ownerless_audit_event_is_flagged():
    out = P.audit_separation([{"owner": ""}])
    assert out["ok"] is False and len(out["unowned"]) == 1


def test_no_audit_logs_fails():
    assert P.audit_separation([])["ok"] is False


def test_export_of_own_records_passes():
    out = P.export_validity({"owner": "a"}, [{"owner": "a"}, {"owner": "a"}])
    assert out["ok"] is True and out["count"] == 2


def test_export_containing_foreign_records_is_blocked():
    out = P.export_validity({"owner": "a"}, [{"owner": "b"}])
    assert out["ok"] is False and out["foreign"] == 1


def test_an_export_without_an_owner_is_refused():
    assert P.export_validity({}, [{"owner": "a"}])["ok"] is False


def test_an_empty_export_is_refused():
    assert P.export_validity({"owner": "a"}, [])["ok"] is False


def test_personal_data_cannot_enter_shared_memory():
    out = P.shared_memory_bounds({"text": "رقم الهاتف 0100"})
    assert out["ok"] is False and "رقم الهاتف" in out["hits"]


def test_a_shared_entry_flagged_personal_is_blocked():
    out = P.shared_memory_bounds({"text": "قاعدة عامة", "personal": True})
    assert out["ok"] is False


def test_a_general_entry_passes():
    assert P.shared_memory_bounds({"text": "الوضوء شرط لصحة الصلاة"})["ok"] is True


def test_an_empty_entry_fails():
    assert P.shared_memory_bounds({"text": ""})["ok"] is False


def test_a_trusted_source_can_spread_to_everyone():
    assert P.shared_info_source({"source": "المنهج"})["ok"] is True


def test_an_untrusted_source_cannot_spread():
    out = P.shared_info_source({"source": "كلام زميل"})
    assert out["ok"] is False and out["blocked"] is True


def test_a_sourceless_entry_cannot_spread():
    assert P.shared_info_source({})["ok"] is False


def test_compatible_accounts_can_merge_after_confirmation():
    out = P.merge_safety({"name": "أحمد", "phone": "1"}, {"name": "احمد", "phone": "1"})
    assert out["ok"] is True


def test_merging_with_a_different_phone_is_blocked():
    out = P.merge_safety({"phone": "1"}, {"phone": "2"})
    assert out["ok"] is False and "رقم الهاتف" in out["conflicts"]


def test_merging_with_a_different_name_is_blocked():
    out = P.merge_safety({"name": "أحمد"}, {"name": "محمود"})
    assert out["ok"] is False


def test_merging_needs_two_accounts():
    assert P.merge_safety({}, {})["ok"] is False


def test_a_takeover_attempt_with_an_unknown_channel_is_blocked():
    out = P.takeover_simulation({"known_channel": False, "evidence_count": 3})
    assert out["blocked"] is True and "قناة غير معروفة" in out["signals"]


def test_a_takeover_attempt_with_weak_evidence_is_blocked():
    out = P.takeover_simulation({"known_channel": True, "evidence_count": 1})
    assert out["blocked"] is True


def test_urgency_pressure_is_a_signal():
    out = P.takeover_simulation({"known_channel": True, "evidence_count": 2, "urgent_pressure": True})
    assert out["blocked"] is True and "ضغط بالاستعجال" in out["signals"]


def test_a_clean_attempt_goes_to_human_review():
    out = P.takeover_simulation({"known_channel": True, "evidence_count": 2})
    assert out["blocked"] is False and "مراجعة بشرية" in out["verdict"]


def test_no_attempt_is_refused():
    assert P.takeover_simulation({})["ok"] is False


def test_the_dependency_map_counts_rows_per_table():
    out = P.dependency_map("stu-1", [{"table": "answers", "rows_for_student": 4},
                                     {"table": "memories", "rows_for_student": 0}])
    assert out["counts"]["answers"] == 4 and out["empty"] == ["memories"]


def test_the_dependency_map_needs_tables():
    assert P.dependency_map("stu-1", [])["ok"] is False


def test_the_dependency_map_needs_an_identity():
    assert P.dependency_map("", [{"table": "answers"}])["ok"] is False


def test_a_dangling_relation_is_caught():
    out = P.relation_integrity([{"target": "9"}], [{"id": "1"}])
    assert out["ok"] is False and out["dangling"][0]["target"] == "9"


def test_valid_relations_pass():
    assert P.relation_integrity([{"target": "1"}], [{"id": "1"}])["ok"] is True


def test_no_relations_fails():
    assert P.relation_integrity([], [])["ok"] is False


def test_a_cached_result_returns_to_its_owner():
    assert P.cache_independence({"owner": "a"}, "a")["ok"] is True


def test_a_cached_result_does_not_return_to_another_student():
    out = P.cache_independence({"owner": "a"}, "b")
    assert out["ok"] is False and out["blocked"] is True


def test_an_unowned_cached_result_is_refused():
    assert P.cache_independence({}, "a")["ok"] is False


def test_a_cache_key_with_the_student_id_passes():
    assert P.cache_key_guard("grades:stu-1", "stu-1")["ok"] is True


def test_a_cache_key_without_the_student_id_is_refused():
    out = P.cache_key_guard("grades", "stu-1")
    assert out["ok"] is False and out["suggested"] == "grades|owner=stu-1"


def test_a_cache_key_needs_both_values():
    assert P.cache_key_guard("", "stu-1")["ok"] is False


def test_a_personal_result_cannot_be_publicly_cached():
    out = P.public_cache_validity({"personal": True})
    assert out["ok"] is False and out["blocked"] is True


def test_a_result_with_an_owner_cannot_be_public():
    assert P.public_cache_validity({"owner": "a"})["ok"] is False


def test_a_public_entry_passes():
    assert P.public_cache_validity({"text": "قاعدة عامة"})["ok"] is True


def test_no_cache_entry_fails():
    assert P.public_cache_validity({})["ok"] is False


def test_channel_queues_are_independent():
    out = P.channel_queue_separation({"whatsapp": 200, "telegram": 5})
    assert out["ok"] is True and "whatsapp" in out["overloaded"]


def test_one_queue_means_no_separation():
    assert P.channel_queue_separation({"whatsapp": 5})["ok"] is False


def test_no_queues_fails():
    assert P.channel_queue_separation({})["ok"] is False


def test_urgent_messages_go_before_background_work():
    out = P.message_priority([{"kind": "خلفي"}, {"kind": "رسالة", "urgent": True},
                              {"kind": "رسالة"}])
    assert out["order"][0]["urgent"] is True and out["order"][-1]["kind"] == "خلفي"


def test_the_urgent_count_is_reported():
    out = P.message_priority([{"kind": "رسالة", "urgent": True}, {"kind": "خلفي"}])
    assert out["urgent_count"] == 1 and out["background_count"] == 1


def test_no_messages_fails():
    assert P.message_priority([])["ok"] is False

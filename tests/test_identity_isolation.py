from kemet_ext import identity_isolation as I


def test_a_stable_id_is_created_and_channels_linked():
    out = I.stable_identity("", ["whatsapp", "telegram"])
    assert out["ok"] is True and out["student_id"].startswith("stu-") and len(out["channels"]) == 2


def test_the_same_channels_give_the_same_id():
    a = I.stable_identity("", ["whatsapp", "telegram"])["student_id"]
    b = I.stable_identity("", ["telegram", "whatsapp"])["student_id"]
    assert a == b


def test_a_phone_change_is_logged():
    out = I.stable_identity("stu-1", ["whatsapp"], phone_change="+201000000000")
    assert out["student_id"] == "stu-1" and out["log"][0]["event"] == "phone_change"


def test_identity_needs_a_channel():
    assert I.stable_identity("", [])["ok"] is False


def test_a_duplicate_account_is_flagged_with_signals():
    out = I.duplicate_detector([{"id": "a", "phone": "1", "name": "أحمد"},
                                {"id": "b", "phone": "1", "name": "احمد"}])
    assert out["likely"] and out["likely"][0]["signals"][0] == "نفس رقم الهاتف"


def test_merging_always_needs_confirmation():
    out = I.duplicate_detector([{"id": "a", "phone": "1"}, {"id": "b", "phone": "1"}])
    assert out["requires_confirmation"] is True


def test_unrelated_accounts_are_not_flagged():
    out = I.duplicate_detector([{"id": "a", "phone": "1"}, {"id": "b", "phone": "2"}])
    assert out["likely"] == []


def test_one_account_cannot_be_compared():
    assert I.duplicate_detector([{"id": "a"}])["ok"] is False


def test_the_owner_can_write_their_record():
    out = I.transaction_guard({"id": 1, "owner_id": "stu-1"}, "stu-1")
    assert out["ok"] is True


def test_another_student_cannot_write_it():
    out = I.transaction_guard({"id": 1, "owner_id": "stu-1"}, "stu-2")
    assert out["ok"] is False and out["scope"] == "مرفوض"


def test_a_record_without_an_owner_cannot_be_written():
    assert I.transaction_guard({"id": 1}, "stu-1")["ok"] is False


def test_an_empty_record_is_refused():
    assert I.transaction_guard({}, "stu-1")["ok"] is False


def test_a_current_version_write_is_allowed():
    out = I.versioned_write({"version": 3}, 3, "قيمة")
    assert out["ok"] is True and out["next_version"] == 4


def test_a_stale_write_is_rejected_and_reread_required():
    out = I.versioned_write({"version": 4}, 3, "قيمة")
    assert out["ok"] is False and out["stale"] is True and out["action"] == "re-read"


def test_a_record_without_a_version_cannot_be_written():
    assert I.versioned_write({"id": 1}, 1, "قيمة")["ok"] is False


def test_weak_evidence_blocks_recovery():
    out = I.recovery_assess([{"kind": "آخر درس", "passed": True}])
    assert out["ok"] is False and out["score"] == 0.1


def test_strong_evidence_allows_a_protected_recovery():
    out = I.recovery_assess([{"kind": "رقم الهاتف", "passed": True},
                             {"kind": "كود على القناة", "passed": True}])
    assert out["ok"] is True and out["protection_hours"] == 24


def test_failed_evidence_does_not_count():
    out = I.recovery_assess([{"kind": "رقم الهاتف", "passed": False},
                             {"kind": "كود على القناة", "passed": True}])
    assert out["ok"] is False


def test_no_evidence_means_no_recovery():
    assert I.recovery_assess([])["ok"] is False


def test_erasure_covers_related_tables_and_cache():
    out = I.erasure_plan("stu-1")
    assert len(out["steps"]) == len(I.RELATED_TABLES) and len(out["surfaces"]) == len(I.CACHE_SURFACES)


def test_a_missing_table_is_reported():
    out = I.erasure_plan("stu-1", ["answers"])
    assert "progress" in out["missing_tables"]


def test_erasure_needs_an_identity():
    assert I.erasure_plan("")["ok"] is False


def test_leftover_rows_fail_the_erasure_check():
    out = I.verify_erasure([{"where": "answers", "rows_found": 2}])
    assert out["ok"] is False and "answers" in out["verdict"]


def test_a_clean_audit_passes():
    assert I.verify_erasure([{"where": "answers", "rows_found": 0}])["ok"] is True


def test_a_hog_is_flagged_in_the_resource_balance():
    out = I.resource_balance([{"id": "a", "units": 90}, {"id": "b", "units": 10}], 0.4)
    assert out["hogs"][0]["id"] == "a"


def test_a_fair_split_has_no_hogs():
    out = I.resource_balance([{"id": "a", "units": 10}, {"id": "b", "units": 10}], 0.4)
    assert out["hogs"] == []


def test_no_usage_means_no_balance():
    assert I.resource_balance([])["ok"] is False


def test_a_cheap_request_gets_a_bigger_quota():
    assert I.adaptive_quota("سؤال", 100)["quota"] == 100


def test_a_heavy_request_gets_a_smaller_quota():
    assert I.adaptive_quota("تصحيح دفعة", 100)["quota"] == 5


def test_an_uncosted_request_is_refused():
    assert I.adaptive_quota("طلب غريب")["ok"] is False


def test_the_fair_queue_rotates_between_classes():
    out = I.fair_queue({"صغير": ["s1", "s2"], "ثقيل": ["h1"]})
    assert [r["class"] for r in out["order"]][:2] == ["ثقيل", "صغير"] or \
           [r["class"] for r in out["order"]][:2] == ["صغير", "ثقيل"]
    assert out["order"][0]["request"] in ("s1", "h1")


def test_a_small_request_is_not_stuck_behind_the_heavy_queue():
    out = I.fair_queue({"ثقيل": ["h1", "h2", "h3"], "صغير": ["s1"]})
    positions = {r["request"]: i for i, r in enumerate(out["order"])}
    assert positions["s1"] <= 1


def test_no_queues_fails():
    assert I.fair_queue({})["ok"] is False


def test_a_burst_is_detected():
    out = I.burst_detect([5, 60, 5], 20)
    assert out["burst"] is True and len(out["throttle"]) == 3


def test_a_normal_rate_is_quiet():
    assert I.burst_detect([5, 6, 7], 20)["burst"] is False


def test_no_rates_fails():
    assert I.burst_detect([])["ok"] is False


def test_a_failure_is_confined_to_its_owner():
    out = I.fault_isolation([{"owner": "stu-1"}], "stu-1")
    assert out["affected"] is True and out["contained"] is True and "stu-1" in out["verdict"]


def test_other_requests_keep_going():
    out = I.fault_isolation([{"owner": "stu-1"}], "stu-2")
    assert out["affected"] is False and "باقي الطلبات مكملة" in out["verdict"]


def test_no_failures_is_a_clear_failure():
    assert I.fault_isolation([])["ok"] is False


def test_a_big_attachment_is_split_into_separate_jobs():
    out = I.attachment_balance([{"name": "big.pdf", "mb": 12}, {"name": "small.pdf", "mb": 1}], 5)
    assert len(out["split"]) == 1 and len(out["now"]) == 1


def test_small_attachments_go_now():
    out = I.attachment_balance([{"name": "a.pdf", "mb": 1}], 5)
    assert out["split"] == [] and "مفيش تعطيل" in out["verdict"]


def test_no_attachments_fails():
    assert I.attachment_balance([])["ok"] is False


def test_public_and_student_stores_are_separate():
    out = I.public_vs_private([{"name": "curriculum", "kind": "public_knowledge"},
                               {"name": "students", "kind": "student_data"}])
    assert out["ok"] is True and out["rules"]["student_data"]["read"] == "المالك بس"


def test_a_mixed_store_is_rejected():
    out = I.public_vs_private([{"name": "all", "kind": "public_knowledge", "mixed": True}])
    assert out["ok"] is False


def test_an_unknown_store_kind_is_rejected():
    assert I.public_vs_private([{"name": "x", "kind": "random"}])["ok"] is False


def test_no_stores_fails():
    assert I.public_vs_private([])["ok"] is False


def test_a_marker_from_another_student_is_a_leak():
    out = I.cross_context_check([{"owner": "a", "text": "الجواب M-B"}], {"a": "M-A", "b": "M-B"})
    assert out["ok"] is False and out["leaks"][0]["leaked_from"] == "b"


def test_each_student_sees_only_their_marker():
    out = I.cross_context_check([{"owner": "a", "text": "M-A"}, {"owner": "b", "text": "M-B"}],
                                {"a": "M-A", "b": "M-B"})
    assert out["ok"] is True


def test_a_leak_test_needs_planted_markers():
    assert I.cross_context_check([{"owner": "a", "text": "x"}], {})["ok"] is False


def test_foreign_memories_are_detected():
    out = I.memory_independence([{"owner": "b"}], "a")
    assert out["ok"] is False and out["foreign"] == [{"owner": "b"}]


def test_own_memories_pass():
    assert I.memory_independence([{"owner": "a"}], "a")["ok"] is True


def test_no_memories_fails():
    assert I.memory_independence([], "a")["ok"] is False


def test_sharing_without_consent_is_blocked():
    out = I.share_gate({"id": "ans-1"}, "مجموعة", consent=False)
    assert out["ok"] is False and out["needs_consent"] is True


def test_sharing_with_consent_is_recorded():
    out = I.share_gate({"id": "ans-1"}, "شخص واحد", consent=True)
    assert out["ok"] is True and out["record"]["consent"] is True


def test_sharing_needs_a_scope():
    assert I.share_gate({"id": "ans-1"}, "", consent=True)["ok"] is False


def test_sharing_needs_an_item():
    assert I.share_gate({}, "رابط", consent=True)["ok"] is False

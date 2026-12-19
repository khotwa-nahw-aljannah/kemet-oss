from kemet_ext import delivery_consistency as C


def test_matching_counters_pass():
    out = C.counter_mismatch({"answers": 10}, {"answers": 10})
    assert out["ok"] is True


def test_a_counter_difference_is_flagged():
    out = C.counter_mismatch({"answers": 12}, {"answers": 10})
    assert out["ok"] is False and out["diffs"][0]["diff"] == 2


def test_a_counter_missing_from_the_database_is_flagged():
    out = C.counter_mismatch({"answers": 1}, {})
    assert out["ok"] is False and out["diffs"][0]["db"] is None


def test_a_tolerance_can_be_set():
    assert C.counter_mismatch({"answers": 11}, {"answers": 10}, tolerance=1)["ok"] is True


def test_counters_need_both_sides():
    assert C.counter_mismatch({}, {"answers": 1})["ok"] is False


def test_a_tiny_group_cannot_be_published():
    out = C.aggregate_report({"count": 2}, 5)
    assert out["ok"] is False and out["blocked"] is True


def test_a_large_enough_group_can_be_published():
    assert C.aggregate_report({"count": 6}, 5)["ok"] is True


def test_an_empty_group_fails():
    assert C.aggregate_report({"count": 0})["ok"] is False


def test_comparing_other_students_needs_consent():
    out = C.individual_comparison({"uses_other_students": True})
    assert out["ok"] is False and out["blocked"] is True


def test_naming_a_student_needs_consent():
    out = C.individual_comparison({"names_student": True})
    assert out["ok"] is False


def test_a_self_comparison_is_allowed():
    assert C.individual_comparison({"self": True})["ok"] is True


def test_a_group_result_with_a_name_is_blocked():
    out = C.group_result_publish({"count": 10, "name": "أحمد"})
    assert out["ok"] is False and out["blocked"] is True


def test_a_group_result_with_a_small_count_is_blocked():
    assert C.group_result_publish({"count": 2})["ok"] is False


def test_a_clean_group_result_publishes():
    assert C.group_result_publish({"count": 8})["ok"] is True


def test_a_completed_request_is_replayed_from_the_saved_result():
    out = C.replay_guard("r1", ["r1"])
    assert out["replay"] is True and "النتيجة المحفوظة" in out["action"]


def test_a_new_request_runs_once():
    out = C.replay_guard("r2", ["r1"])
    assert out["replay"] is False and out["action"] == "تنفيذ"


def test_a_request_without_an_id_cannot_be_deduped():
    assert C.replay_guard("", [])["ok"] is False


def test_a_sent_message_is_not_reported_as_delivered():
    out = C.delivery_state({"state": "sent"})
    assert out["final"] is False and "ما نقولش" in out["verdict"]


def test_a_delivered_message_is_final():
    assert C.delivery_state({"state": "delivered"})["final"] is True


def test_a_failed_message_is_retried():
    out = C.delivery_state({"state": "failed"})
    assert out["retry"] is True


def test_an_unknown_delivery_state_is_refused():
    assert C.delivery_state({"state": "ممكن"})["ok"] is False


def test_no_message_fails():
    assert C.delivery_state({})["ok"] is False


def test_two_different_replies_are_a_conflict():
    out = C.reply_conflict([{"text": "جائز"}, {"text": "غير جائز"}])
    assert out["ok"] is False and out["variants"] == 2


def test_identical_replies_are_fine():
    assert C.reply_conflict([{"text": "جائز"}, {"text": "جائز "}])["ok"] is True


def test_no_replies_fails():
    assert C.reply_conflict([])["ok"] is False


def test_the_message_order_is_checked():
    out = C.order_check(["1", "2", "3"], ["2", "1", "3"])
    assert out["ok"] is False and out["reordered_at"] == [0, 1]


def test_a_lost_message_is_caught():
    out = C.order_check(["1", "2"], ["1"])
    assert out["ok"] is False and out["missing"] == ["2"]


def test_a_preserved_order_passes():
    assert C.order_check(["1", "2"], ["1", "2"])["ok"] is True


def test_ordering_needs_both_sequences():
    assert C.order_check([], ["1"])["ok"] is False


def test_a_shared_context_between_sessions_is_caught():
    out = C.session_isolation([{"id": "s1", "context_id": "c"}, {"id": "s2", "context_id": "c"}])
    assert out["ok"] is False and out["shared"][0]["sessions"] == ["s1", "s2"]


def test_separate_contexts_pass():
    out = C.session_isolation([{"id": "s1", "context_id": "c1"}, {"id": "s2", "context_id": "c2"}])
    assert out["ok"] is True


def test_no_sessions_fails():
    assert C.session_isolation([])["ok"] is False


def test_an_expired_session_is_closed():
    out = C.session_expiry([{"created_at": 0, "ttl": 10}], now=100)
    assert len(out["expired"]) == 1


def test_a_live_session_stays():
    out = C.session_expiry([{"created_at": 95, "ttl": 10}], now=100)
    assert len(out["live"]) == 1


def test_expiry_needs_timed_sessions():
    assert C.session_expiry([{}], 100)["ok"] is False


def test_a_session_transfers_with_its_owner():
    out = C.session_transfer({"context_id": "c1", "owner": "stu-1"}, "telegram")
    assert out["ok"] is True and out["owner"] == "stu-1"


def test_a_transfer_needs_a_target_channel():
    assert C.session_transfer({"context_id": "c1", "owner": "stu-1"}, "")["ok"] is False


def test_a_transfer_needs_a_context_and_owner():
    assert C.session_transfer({"context_id": "c1"}, "telegram")["ok"] is False


def test_different_privacy_levels_are_flagged():
    out = C.privacy_consistency([{"part": "web", "level": "عالي"}, {"part": "bot", "level": "منخفض"}])
    assert out["ok"] is False and len(out["levels"]) == 2


def test_one_privacy_level_passes():
    out = C.privacy_consistency([{"part": "web", "level": "عالي"}, {"part": "bot", "level": "عالي"}])
    assert out["ok"] is True


def test_one_part_is_not_a_comparison():
    assert C.privacy_consistency([{"part": "web", "level": "عالي"}])["ok"] is False


def test_a_failed_signup_step_rolls_back_the_rest():
    out = C.atomic_signup([{"step": "identity", "ok": True}, {"step": "profile", "ok": False}])
    assert out["ok"] is False and out["rollback"] == ["identity"]


def test_a_complete_signup_passes():
    assert C.atomic_signup([{"step": "identity", "ok": True}])["ok"] is True


def test_no_signup_steps_fails():
    assert C.atomic_signup([])["ok"] is False


def test_two_concurrent_signups_for_one_phone_conflict():
    out = C.concurrent_signup({"phone": "1"}, {"phone": "1"})
    assert out["ok"] is False and out["blocked"] is True


def test_different_phones_can_sign_up_together():
    assert C.concurrent_signup({"phone": "1"}, {"phone": "2"})["ok"] is True


def test_concurrent_signup_needs_two_requests():
    assert C.concurrent_signup({}, {"phone": "1"})["ok"] is False


def test_a_write_during_delete_is_blocked():
    out = C.delete_write_race({"write_in_progress": True, "delete_requested": True})
    assert out["ok"] is False and out["blocked"] is True


def test_no_race_passes():
    assert C.delete_write_race({"delete_requested": True})["ok"] is True


def test_an_active_account_needs_no_reactivation():
    out = C.reactivation_guard({"state": "active"}, [])
    assert out["reactivate"] is False


def test_a_deleted_account_is_not_reactivated():
    out = C.reactivation_guard({"state": "deleted"}, [{"kind": "a", "passed": True},
                                                      {"kind": "b", "passed": True}])
    assert out["ok"] is False and out["blocked"] is True


def test_a_frozen_account_needs_two_evidence():
    out = C.reactivation_guard({"state": "frozen"}, [{"kind": "a", "passed": True}])
    assert out["ok"] is False


def test_a_frozen_account_reactivates_with_two_evidence():
    out = C.reactivation_guard({"state": "frozen"}, [{"kind": "a", "passed": True},
                                                     {"kind": "b", "passed": True}])
    assert out["reactivate"] is True


def test_an_unknown_account_state_is_refused():
    assert C.reactivation_guard({"state": "غريب"}, [])["ok"] is False

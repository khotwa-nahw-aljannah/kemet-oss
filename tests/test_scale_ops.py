from kemet_ext import scale_ops as S


def test_the_cost_of_each_student_is_computed():
    out = S.student_cost([{"id": "a", "counts": {"سؤال": 100}}, {"id": "b", "counts": {"سؤال": 10}}])
    assert out["per_student"][0]["id"] == "a" and out["per_student"][0]["cost"] == 0.2


def test_the_total_cost_is_summed():
    out = S.student_cost([{"id": "a", "counts": {"سؤال": 100}}, {"id": "b", "counts": {"سؤال": 100}}])
    assert out["total"] == 0.4


def test_an_unknown_command_is_kept_aside():
    out = S.student_cost([{"id": "a", "counts": {"طلب غريب": 5}}])
    assert out["per_student"][0]["unknown"] == ["طلب غريب"]


def test_prices_can_be_overridden():
    out = S.student_cost([{"id": "a", "counts": {"سؤال": 10}}], {"سؤال": 1.0})
    assert out["per_student"][0]["cost"] == 10.0


def test_no_usage_means_no_cost():
    assert S.student_cost([])["ok"] is False


def test_the_simulation_counts_all_requests():
    out = S.load_simulation(4, 5, 20)
    assert out["total_requests"] == 20 and out["waves"] == 1


def test_every_simulated_request_appears_exactly_once():
    out = S.load_simulation(3, 4, 5)
    assert out["ok"] is True and out["duplicates"] == [] and out["missing"] == []
    assert sum(out["per_wave"]) == 12


def test_more_requests_than_capacity_makes_more_waves():
    out = S.load_simulation(10, 10, 20)
    assert out["waves"] == 5


def test_zero_identities_is_refused():
    assert S.load_simulation(0)["ok"] is False


def test_zero_capacity_is_refused():
    assert S.load_simulation(2, 2, 0)["ok"] is False


def test_three_affected_students_mean_group_degradation():
    metrics = [{"student": "a", "latency_s": 9}, {"student": "b", "latency_s": 9},
               {"student": "c", "latency_s": 9}]
    out = S.degradation_detect(metrics)
    assert out["group_wide"] is True and out["affected_students"] == 3


def test_one_slow_student_is_not_group_wide():
    metrics = [{"student": "a", "latency_s": 9}, {"student": "b", "latency_s": 1}]
    assert S.degradation_detect(metrics)["group_wide"] is False


def test_a_high_error_rate_counts_as_degradation():
    out = S.degradation_detect([{"student": "a", "error_rate": 0.4}])
    assert out["affected_students"] == 1


def test_no_metrics_fails():
    assert S.degradation_detect([])["ok"] is False


def test_a_clean_migration_passes():
    before = [{"owner": "a", "value": 1}, {"owner": "b", "value": 2}]
    after = [{"owner": "a", "value": 1}, {"owner": "b", "value": 2}]
    assert S.migration_check(before, after, ["a", "b"])["ok"] is True


def test_a_lost_identity_is_caught():
    out = S.migration_check([{"owner": "a", "value": 1}], [], ["a"])
    assert out["ok"] is False and out["lost"] == ["a"]


def test_a_mixed_value_is_caught():
    out = S.migration_check([{"owner": "a", "value": 1}], [{"owner": "a", "value": 2}], ["a"])
    assert out["ok"] is False and out["mixed"] == ["a"]


def test_migration_needs_identities():
    assert S.migration_check([], [], [])["ok"] is False


def test_only_the_broken_feature_is_disabled():
    out = S.feature_switch({"أسئلة": True, "صور": True}, ["صور"])
    assert out["disabled"] == ["صور"] and out["still_on"] == ["أسئلة"]


def test_an_unknown_feature_is_refused():
    assert S.feature_switch({"أسئلة": True}, ["صوت"])["ok"] is False


def test_no_features_fails():
    assert S.feature_switch({}, [])["ok"] is False


def test_each_identity_restores_its_own_data():
    exp = [{"owner": "a", "value": 1}, {"owner": "b", "value": 2}]
    got = [{"owner": "a", "value": 1}, {"owner": "b", "value": 2}]
    assert S.restore_check(got, exp)["ok"] is True


def test_data_restored_to_the_wrong_account_is_caught():
    out = S.restore_check([{"owner": "b", "value": 1}], [{"owner": "a", "value": 1}])
    assert out["ok"] is False and out["missing"] == ["a"]


def test_a_restore_to_an_unknown_account_is_caught():
    out = S.restore_check([{"owner": "z", "value": 1}], [{"owner": "a", "value": 1}])
    assert out["ok"] is False and out["wrong"][0]["owner"] == "z"


def test_restore_check_needs_expectations():
    assert S.restore_check([], [])["ok"] is False


def test_a_record_with_two_owners_is_a_conflict():
    out = S.ownership_conflict([{"record_id": 1, "owner": "a"}, {"record_id": 1, "owner": "b"}])
    assert out["ok"] is False and out["conflicts"][0]["owners"] == ["a", "b"]


def test_a_single_owner_record_passes():
    assert S.ownership_conflict([{"record_id": 1, "owner": "a"}])["ok"] is True


def test_no_records_fails():
    assert S.ownership_conflict([])["ok"] is False


def test_the_fingerprint_is_deterministic():
    a = S.ownership_fingerprint({"record_id": 1, "owner": "a"})["fingerprint"]
    b = S.ownership_fingerprint({"record_id": 1, "owner": "a"})["fingerprint"]
    assert a == b and len(a) == 16


def test_a_different_owner_changes_the_fingerprint():
    a = S.ownership_fingerprint({"record_id": 1, "owner": "a"})["fingerprint"]
    b = S.ownership_fingerprint({"record_id": 1, "owner": "b"})["fingerprint"]
    assert a != b


def test_a_fingerprint_needs_both_fields():
    assert S.ownership_fingerprint({"owner": "a"})["ok"] is False


def test_a_matching_fingerprint_is_confirmed():
    rec = {"record_id": 1, "owner": "a"}
    fp = S.ownership_fingerprint(rec)["fingerprint"]
    assert S.verify_fingerprint(rec, fp)["ok"] is True


def test_a_tampered_fingerprint_is_rejected():
    rec = {"record_id": 1, "owner": "a"}
    assert S.verify_fingerprint(rec, "deadbeefdeadbeef")["ok"] is False


def test_switching_to_a_linked_channel_keeps_the_identity():
    out = S.channel_switch({"student_id": "stu-1", "channels": ["whatsapp", "telegram"]},
                           "telegram")
    assert out["ok"] is True and out["student_id"] == "stu-1"


def test_switching_to_an_unlinked_channel_is_refused():
    out = S.channel_switch({"student_id": "stu-1", "channels": ["whatsapp"]}, "telegram")
    assert out["ok"] is False


def test_a_channel_owned_by_another_student_cannot_be_linked():
    out = S.link_channel_guard("whatsapp", "stu-2", {"whatsapp": "stu-1"})
    assert out["ok"] is False and out["held_by"] == "stu-1"


def test_a_free_channel_can_be_linked():
    assert S.link_channel_guard("telegram", "stu-1", {"whatsapp": "stu-1"})["ok"] is True


def test_relinking_your_own_channel_is_fine():
    assert S.link_channel_guard("whatsapp", "stu-1", {"whatsapp": "stu-1"})["ok"] is True


def test_linking_needs_both_values():
    assert S.link_channel_guard("", "stu-1", {})["ok"] is False


def test_an_identity_change_sends_a_notice():
    out = S.identity_change_notice({"kind": "ربط قناة"})
    assert out["ok"] is True and "لو مش إنت" in out["message"]


def test_an_unknown_change_kind_is_refused():
    assert S.identity_change_notice({"kind": "شيء غريب"})["ok"] is False


def test_old_sessions_are_invalidated_after_an_account_change():
    out = S.session_validity([{"created_at": 5}, {"created_at": 15}], 10)
    assert len(out["expired"]) == 1 and len(out["valid"]) == 1


def test_a_session_without_a_time_is_treated_as_old():
    out = S.session_validity([{}], 10)
    assert len(out["expired"]) == 1


def test_sessions_cannot_be_judged_without_the_change_time():
    assert S.session_validity([{"created_at": 5}], None)["ok"] is False


def test_no_sessions_fails():
    assert S.session_validity([], 10)["ok"] is False


def test_a_session_from_another_identity_is_refused():
    out = S.session_context_check({"owner": "stu-1"}, "stu-2")
    assert out["ok"] is False and out["blocked"] is True


def test_your_own_session_passes():
    assert S.session_context_check({"owner": "stu-1"}, "stu-1")["ok"] is True


def test_a_session_without_an_owner_is_refused():
    assert S.session_context_check({}, "stu-1")["ok"] is False

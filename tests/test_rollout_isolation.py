from kemet_ext import rollout_isolation as R

ALL_CHECKS = [{"name": c, "passed": True} for c in R.READINESS_CHECKS]


def test_full_readiness_passes():
    out = R.readiness(ALL_CHECKS)
    assert out["ok"] is True and out["score"] == 100.0


def test_a_missing_check_lowers_readiness():
    out = R.readiness(ALL_CHECKS[:-1])
    assert out["ok"] is False and out["missing"] == ["شهادة الاستقلال"]


def test_no_checks_means_no_readiness():
    out = R.readiness([])
    assert out["ok"] is False and out["score"] == 0.0


def test_a_small_rollout_step_is_allowed():
    out = R.gradual_rollout(10, 100, 25)
    assert out["ok"] is True and out["exposed"] == 10


def test_a_big_rollout_step_is_blocked():
    out = R.gradual_rollout(80, 100, 25)
    assert out["ok"] is False and out["blocked"] is True


def test_an_invalid_rollout_percent_is_refused():
    assert R.gradual_rollout(0, 100)["ok"] is False


def test_a_kill_switch_affects_one_account():
    out = R.kill_switch("stu-1", "إيقاف")
    assert out["ok"] is True and out["others_affected"] == 0


def test_the_kill_switch_needs_an_account():
    assert R.kill_switch("", "إيقاف")["ok"] is False


def test_an_unknown_switch_action_is_refused():
    assert R.kill_switch("stu-1", "حذف")["ok"] is False


def test_recovery_is_blocked_while_the_cause_remains():
    out = R.recovery_check({"cause_fixed": False, "verified": True})
    assert out["ok"] is False and out["blocked"] is True


def test_recovery_needs_verification():
    assert R.recovery_check({"cause_fixed": True})["ok"] is False


def test_a_fixed_and_verified_cause_allows_recovery():
    assert R.recovery_check({"cause_fixed": True, "verified": True})["ok"] is True


def test_the_incident_scope_counts_students():
    out = R.incident_scope([{"student": "a", "reason": "بطء"}, {"student": "a", "reason": "بطء"},
                            {"student": "b", "reason": "خطأ"}])
    assert out["students"] == 2 and out["events"] == 3


def test_the_incident_reasons_are_grouped():
    out = R.incident_scope([{"student": "a", "reason": "بطء"}, {"student": "b", "reason": "بطء"}])
    assert out["reasons"]["بطء"] == 2


def test_no_affected_data_fails():
    assert R.incident_scope([])["ok"] is False


def test_a_block_without_a_reason_is_refused():
    assert R.isolation_reason({})["ok"] is False


def test_a_short_clear_reason_passes():
    out = R.isolation_reason({"reason": "تجاوز حد الطلبات"})
    assert out["ok"] is True and "تجاوز" in out["verdict"]


def test_an_overlong_reason_is_refused():
    assert R.isolation_reason({"reason": "ط" * 300})["ok"] is False


def test_a_wide_update_impact_raises_the_alert():
    out = R.update_impact({}, {}, [{"student": "a", "before": 1, "after": 2},
                                   {"student": "b", "before": 1, "after": 2},
                                   {"student": "c", "before": 1, "after": 1}])
    assert out["alert"] is True and out["changed"] == 2


def test_a_narrow_update_impact_stays_quiet():
    cohort = [{"student": f"s{i}", "before": 1, "after": 1} for i in range(9)]
    cohort.append({"student": "s9", "before": 1, "after": 2})
    out = R.update_impact({}, {}, cohort)
    assert out["changed"] == 1 and out["alert"] is False


def test_update_impact_needs_a_cohort():
    assert R.update_impact({}, {}, [])["ok"] is False


def test_a_personal_change_does_not_affect_the_default():
    out = R.personalization_scope({"scope": "طالب"})
    assert out["affects_default"] is False


def test_a_global_change_needs_review():
    out = R.personalization_scope({"scope": "عام"})
    assert out["affects_default"] is True and out["needs_review"] is True


def test_an_unknown_personalization_scope_is_refused():
    assert R.personalization_scope({"scope": "؟"})["ok"] is False


def test_a_new_account_with_inherited_data_is_blocked():
    out = R.inherited_settings({"settings": {"saver": True}})
    assert out["ok"] is False and out["inherited"] == ["settings"]


def test_a_clean_new_account_passes():
    assert R.inherited_settings({"name": "أحمد"})["ok"] is True


def test_a_stateful_component_is_blocked_for_reuse():
    out = R.reuse_privacy({"keeps_state": True})
    assert out["ok"] is False and out["blocked"] is True


def test_a_stateless_component_is_safe():
    assert R.reuse_privacy({"keeps_state": False})["ok"] is True


def test_a_worker_holding_an_old_context_is_blocked():
    out = R.worker_isolation({"last_student": "stu-1"})
    assert out["ok"] is False and out["leftover"] == ["last_student"]


def test_a_clean_worker_passes():
    assert R.worker_isolation({"id": "w1"})["ok"] is True


def test_a_tool_result_returns_to_its_requester():
    assert R.tool_result_owner({"requester": "stu-1"}, "stu-1")["ok"] is True


def test_a_tool_result_for_another_student_is_blocked():
    out = R.tool_result_owner({"requester": "stu-1"}, "stu-2")
    assert out["ok"] is False and out["blocked"] is True


def test_a_tool_result_without_an_owner_is_blocked():
    assert R.tool_result_owner({}, "stu-1")["ok"] is False


def test_a_scheduled_task_runs_in_its_owners_conversation():
    assert R.scheduled_task_owner({"owner": "stu-1"}, "stu-1")["ok"] is True


def test_a_scheduled_task_in_another_conversation_is_blocked():
    out = R.scheduled_task_owner({"owner": "stu-1"}, "stu-2")
    assert out["ok"] is False and out["blocked"] is True


def test_a_scheduled_task_without_an_owner_is_blocked():
    assert R.scheduled_task_owner({}, "stu-1")["ok"] is False


def test_a_group_message_to_the_wrong_recipient_is_caught():
    out = R.group_message_check(["a", "b", "z"], ["a", "b"])
    assert out["ok"] is False and out["extra"] == ["z"]


def test_a_missing_group_recipient_is_caught():
    out = R.group_message_check(["a"], ["a", "b"])
    assert out["ok"] is False and out["missing"] == ["b"]


def test_a_correct_group_message_passes():
    assert R.group_message_check(["a", "b"], ["a", "b"])["ok"] is True


def test_a_group_message_needs_an_audience():
    assert R.group_message_check(["a"], [])["ok"] is False


def test_the_isolation_certificate_is_issued_when_all_checks_pass():
    out = R.isolation_certificate([{"name": "جلسات", "passed": True},
                                   {"name": "ذاكرة", "passed": True}])
    assert out["issued"] is True and out["passed"] == 2


def test_a_failed_check_withholds_the_certificate():
    out = R.isolation_certificate([{"name": "جلسات", "passed": False}])
    assert out["issued"] is False and out["failed"] == ["جلسات"]


def test_no_checks_means_no_certificate():
    assert R.isolation_certificate([])["ok"] is False

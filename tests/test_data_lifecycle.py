from kemet_ext import data_lifecycle as D


def test_each_data_kind_has_its_own_retention():
    assert D.retention_policy("sessions")["days"] == 30
    assert D.retention_policy("answers")["days"] == 365


def test_an_unknown_kind_has_no_policy():
    assert D.retention_policy("شيء")["ok"] is False


def test_expired_records_are_listed():
    out = D.retention_sweep([{"kind": "cache", "created_days": 0}], now_days=5)
    assert out["ok"] is True and len(out["expired"]) == 1


def test_fresh_records_are_kept():
    out = D.retention_sweep([{"kind": "answers", "created_days": 0}], now_days=10)
    assert out["expired"] == []


def test_a_sweep_with_an_unknown_kind_fails():
    assert D.retention_sweep([{"kind": "x", "created_days": 0}], 5)["ok"] is False


def test_an_empty_sweep_fails():
    assert D.retention_sweep([], 5)["ok"] is False


def test_a_successful_command_with_leftover_rows_is_not_proof():
    out = D.deletion_proof({"command_ok": True, "rows_found_after": 2, "checked_surfaces": True})
    assert out["ok"] is False and out["blocked"] is True


def test_a_failed_command_is_not_proof():
    assert D.deletion_proof({"command_ok": False})["ok"] is False


def test_no_surface_check_means_no_proof():
    assert D.deletion_proof({"command_ok": True, "rows_found_after": 0})["ok"] is False


def test_a_complete_deletion_is_proven():
    out = D.deletion_proof({"command_ok": True, "rows_found_after": 0, "checked_surfaces": True})
    assert out["ok"] is True


def test_an_empty_attempt_fails():
    assert D.deletion_proof({})["ok"] is False


def test_a_short_backup_is_caught():
    out = D.backup_consistency({"expected_rows": 10, "actual_rows": 7, "checksum_ok": True})
    assert out["ok"] is False and "ناقصة" in out["verdict"]


def test_a_bad_checksum_is_caught():
    out = D.backup_consistency({"expected_rows": 10, "actual_rows": 10, "checksum_ok": False})
    assert out["ok"] is False


def test_a_complete_backup_passes():
    out = D.backup_consistency({"expected_rows": 10, "actual_rows": 10, "checksum_ok": True})
    assert out["ok"] is True


def test_a_backup_without_expectations_fails():
    assert D.backup_consistency({"actual_rows": 10})["ok"] is False


def test_test_data_cannot_flow_into_production():
    out = D.environment_guard("test", "production")
    assert out["ok"] is False and out["blocked"] is True


def test_same_environment_passes():
    assert D.environment_guard("production", "production")["ok"] is True


def test_an_unknown_environment_is_refused():
    assert D.environment_guard("staging", "production")["ok"] is False


def test_an_unguarded_path_is_a_hole():
    out = D.random_ownership_probe([{"owner_checked": True}, {"owner_checked": False}], 2)
    assert out["ok"] is False and len(out["unguarded"]) == 1


def test_all_sampled_paths_guarded_passes():
    out = D.random_ownership_probe([{"owner_checked": True}, {"owner_checked": True}], 2)
    assert out["ok"] is True and out["sampled"] == 2


def test_a_probe_needs_records():
    assert D.random_ownership_probe([])["ok"] is False


def test_the_owner_travels_with_the_payload():
    out = D.transfer_scope({"owner": "stu-1"}, "a", "b")
    assert out["ok"] is True and out["owner"] == "stu-1"


def test_a_payload_without_an_owner_is_blocked():
    out = D.transfer_scope({"data": 1}, "a", "b")
    assert out["ok"] is False and out["blocked"] is True


def test_a_transfer_needs_both_service_names():
    assert D.transfer_scope({"owner": "a"}, "", "b")["ok"] is False


def test_an_internal_call_without_identity_is_blocked():
    out = D.internal_boundary({"service": "المصحح"})
    assert out["ok"] is False and out["blocked"] is True


def test_an_internal_call_with_identity_passes():
    out = D.internal_boundary({"service": "المصحح", "student_identity": "stu-1"})
    assert out["ok"] is True


def test_an_unknown_internal_service_is_refused():
    assert D.internal_boundary({"service": "خدمة سرية", "student_identity": "s"})["ok"] is False


def test_a_settings_conflict_is_detected():
    out = D.settings_conflict([{"channel": "whatsapp", "settings": {"saver": True}},
                               {"channel": "telegram", "settings": {"saver": False}}])
    assert out["ok"] is False and out["conflicts"] == ["saver"]


def test_consistent_settings_pass():
    out = D.settings_conflict([{"channel": "whatsapp", "settings": {"saver": True}},
                               {"channel": "telegram", "settings": {"saver": True}}])
    assert out["ok"] is True


def test_one_copy_is_not_a_comparison():
    assert D.settings_conflict([{"channel": "whatsapp"}])["ok"] is False


def test_stale_channels_are_named_after_a_sync():
    out = D.settings_sync([{"channel": "whatsapp", "settings": {"saver": True}},
                           {"channel": "telegram", "settings": {"saver": False}}], "whatsapp")
    assert out["ok"] is False and out["stale"] == ["telegram"]


def test_a_full_sync_passes():
    out = D.settings_sync([{"channel": "whatsapp", "settings": {"saver": True}},
                           {"channel": "telegram", "settings": {"saver": True}}], "whatsapp")
    assert out["ok"] is True


def test_a_sync_from_an_unknown_channel_fails():
    assert D.settings_sync([{"channel": "whatsapp"}], "telegram")["ok"] is False


def test_too_many_questions_before_value_are_refused():
    out = D.staged_onboarding({"name": "أ", "school": "ب", "grade": "ج", "system": "د"})
    assert out["ok"] is False and out["asked"] == 4


def test_a_short_onboarding_passes():
    out = D.staged_onboarding({"name": "أحمد"})
    assert out["ok"] is True and out["first_value"] is True


def test_an_empty_profile_is_refused():
    assert D.staged_onboarding({})["ok"] is False


def test_inconsistent_identity_across_tables_is_caught():
    out = D.identity_consistency([{"table": "answers", "student_id": "a"},
                                  {"table": "answers", "student_id": "b"}])
    assert out["ok"] is False and out["inconsistent"] == ["answers"]


def test_consistent_identity_passes():
    out = D.identity_consistency([{"table": "answers", "student_id": "a"},
                                  {"table": "progress", "student_id": "a"}])
    assert out["ok"] is True


def test_no_identity_records_fail():
    assert D.identity_consistency([])["ok"] is False


def test_a_retired_id_cannot_be_reused():
    out = D.id_reuse_guard({"student_id": "stu-1"}, ["stu-1"])
    assert out["ok"] is False and out["blocked"] is True


def test_a_fresh_id_passes():
    assert D.id_reuse_guard({"student_id": "stu-9"}, ["stu-1"])["ok"] is True


def test_an_id_is_required():
    assert D.id_reuse_guard({}, [])["ok"] is False


def test_stale_temp_files_are_caught():
    out = D.temp_files_sweep([{"name": "a.tmp", "expires_at": 5}], now=10)
    assert out["ok"] is False and len(out["stale"]) == 1


def test_fresh_temp_files_pass():
    out = D.temp_files_sweep([{"name": "a.tmp", "expires_at": 50}], now=10)
    assert out["ok"] is True


def test_no_temp_files_fails():
    assert D.temp_files_sweep([], 10)["ok"] is False


def test_a_shared_file_needs_a_scope():
    out = D.file_share_scope({"name": "a.pdf"})
    assert out["ok"] is False and out["blocked"] is True


def test_a_scoped_share_passes():
    out = D.file_share_scope({"name": "a.pdf", "scope": "معالجة فقط"})
    assert out["ok"] is True


def test_an_unknown_scope_is_refused():
    assert D.file_share_scope({"name": "a", "scope": "للأبد"})["ok"] is False


def test_the_same_filename_for_two_students_is_a_clash():
    out = D.filename_collision([{"name": "ملزمة.pdf", "owner": "a"},
                                {"name": "ملزمة.pdf", "owner": "b"}])
    assert out["ok"] is False and out["clashes"][0]["owners"] == ["a", "b"]


def test_the_same_name_for_one_student_is_fine():
    out = D.filename_collision([{"name": "ملزمة.pdf", "owner": "a"},
                                {"name": "ملزمة.pdf", "owner": "a"}])
    assert out["ok"] is True


def test_no_files_fails():
    assert D.filename_collision([])["ok"] is False


def test_a_restored_attachment_without_metadata_fails():
    out = D.restore_attachment_check({"owner": "a"})
    assert out["ok"] is False and "mime_type" in out["verdict"]


def test_a_zero_size_restore_is_corrupt():
    out = D.restore_attachment_check({"owner": "a", "mime_type": "pdf", "byte_size": 0})
    assert out["ok"] is False


def test_a_complete_restore_passes():
    out = D.restore_attachment_check({"owner": "a", "mime_type": "pdf", "byte_size": 100})
    assert out["ok"] is True


def test_an_empty_restore_fails():
    assert D.restore_attachment_check({})["ok"] is False

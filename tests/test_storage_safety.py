from kemet_ext import storage_safety as S


def test_an_incomplete_snapshot_is_not_valid():
    out = S.snapshot_validity(files_ok=True, content_complete=False)
    assert out["valid"] is False and out["excluded_from_restore"] is True
    assert out["alert_maintenance"] is True


def test_a_complete_snapshot_is_valid():
    assert S.snapshot_validity(True, True)["valid"] is True


def test_todays_plan_is_restored_after_a_crash():
    out = S.today_plan_restore({"tasks": [{"title": "مراجعة النحو", "done": True},
                                          {"title": "حل أسئلة", "done": False}]})
    assert out["done"] == ["مراجعة النحو"] and out["restored_on_reopen"] is True


def test_restoring_a_plan_needs_saved_tasks():
    assert S.today_plan_restore({})["ok"] is False


def test_a_transfer_code_reveals_no_records():
    out = S.transfer_security(code_reveals_records=False, failed_attempts=1)
    assert out["reveals_records"] is False and out["locked"] is False


def test_repeated_failed_attempts_lock_the_transfer():
    out = S.transfer_security(False, 6, 5)
    assert out["locked"] is True and out["guessable"] is True


def test_an_invalid_attempt_count_is_refused():
    assert S.transfer_security(False, -1)["ok"] is False


def test_diagnostic_keys_are_kept_out_of_the_archive():
    out = S.diagnostics_excluded(["grades", "stack_trace", "server_log"])
    assert out["leaked"] == ["stack_trace", "server_log"] and out["clean"] is False


def test_a_clean_archive_passes_the_diagnostics_check():
    assert S.diagnostics_excluded(["grades", "errors"])["clean"] is True


def test_an_oversized_archive_gets_a_text_export_option():
    out = S.archive_size_limit(30, 3)
    assert out["over_limit"] is True and out["suggest_text_export"] is True


def test_too_many_attachments_also_breaks_the_limit():
    assert S.archive_size_limit(5, 15)["over_limit"] is True


def test_a_small_archive_is_within_limits():
    assert S.archive_size_limit(4, 2)["over_limit"] is False


def test_data_only_in_cache_does_not_survive_a_restart():
    out = S.persistence_check(stored_in_db=False, cached_only=True)
    assert out["ok"] is False and out["survives_restart"] is False


def test_data_in_the_database_survives_a_restart():
    assert S.persistence_check(True, False)["survives_restart"] is True


def test_a_share_copy_removes_private_notes_and_explains():
    out = S.share_copy(["المادة", "الدرجة", "ملاحظة خاصة"], ["ملاحظة خاصة"])
    assert out["removed"] == ["ملاحظة خاصة"] and out["explain_removed"] is True
    assert out["kept"] == ["المادة", "الدرجة"]


def test_text_export_is_the_default_and_images_optional():
    out = S.archive_cost(text_only=True, with_images=False)
    assert out["text_default"] is True and out["images_default"] is False


def test_both_options_together_are_refused():
    assert S.archive_cost(True, True)["ok"] is False


def test_traffic_does_not_resume_after_a_failed_deploy_with_broken_tables():
    out = S.post_deploy_integrity(tables_ok=False, deploy_failed=True)
    assert out["resume_traffic"] is False and out["data_independent"] is True


def test_traffic_resumes_when_tables_are_sound():
    assert S.post_deploy_integrity(True, True)["resume_traffic"] is True


def test_all_grade_records_must_move():
    out = S.grades_transfer(10, 8)
    assert out["complete"] is False and out["show_count"] is True


def test_a_full_transfer_is_complete():
    assert S.grades_transfer(10, 10)["complete"] is True


def test_unnecessary_sensitive_fields_are_flagged():
    out = S.sensitive_fields_audit(["grades", "phone", "national_id"])
    assert out["study_only"] is False
    assert out["unnecessary_sensitive"] == ["phone", "national_id"]


def test_study_only_fields_pass_the_audit():
    assert S.sensitive_fields_audit(["grades", "notes"])["study_only"] is True


def test_a_light_archive_excludes_heavy_attachments():
    assert S.light_archive(3, 5, attachments=2)["ok"] is False


def test_a_light_archive_shows_its_size_first():
    out = S.light_archive(3, 5)
    assert out["show_size_before_send"] is True and out["under_limit"] is True


def test_notes_survive_a_crash():
    out = S.notes_restore(["ملاحظة أولى", "ملاحظة أخيرة"])
    assert out["last"] == "ملاحظة أخيرة" and out["draft_only"] is False


def test_restoring_notes_needs_saved_notes():
    assert S.notes_restore([])["ok"] is False


def test_attachment_storage_stays_within_the_free_tier():
    out = S.attachment_budget(30, 50)
    assert out["within_free_tier"] is True and out["auto_controls"] is True


def test_an_over_budget_attachment_store_is_flagged():
    assert S.attachment_budget(80, 50)["over_budget"] is True

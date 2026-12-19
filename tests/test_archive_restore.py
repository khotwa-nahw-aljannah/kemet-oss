from kemet_ext import archive_restore as A


def test_a_backup_request_needs_a_verified_session():
    assert A.backup_request(False)["ok"] is False


def test_a_backup_link_is_temporary_with_a_one_time_code():
    out = A.backup_request(True, 24)
    assert out["link_ttl_hours"] == 24 and out["one_time_code"] is True


def test_a_backup_ttl_must_be_positive():
    assert A.backup_request(True, 0)["ok"] is False


def test_automatic_backups_keep_the_newest_only():
    out = A.auto_backup(3, "الأحد")
    assert out["keep"] == 3 and out["delete_older"] is True


def test_an_invalid_keep_count_is_refused():
    assert A.auto_backup(0)["ok"] is False


def test_a_snapshot_precedes_bulk_deletion():
    out = A.pre_change_snapshot("حذف جماعي", 48)
    assert out["snapshot"] is True and out["undo_hours"] == 48


def test_an_unknown_change_kind_is_refused():
    assert A.pre_change_snapshot("تعديل بسيط")["ok"] is False


def test_attachments_are_named_by_their_index_id():
    out = A.attach_index([{"id": "f1", "name": "صورة.jpg"}])
    assert out["files"][0]["name"] == "f1_صورة.jpg" and out["index_rows"] == 1


def test_an_attachment_needs_an_id():
    assert A.attach_index([{"name": "صورة"}])["ok"] is False


def test_a_large_archive_is_split_into_ordered_parts():
    out = A.split_archive(45, 20)
    assert out["parts"] == 3 and out["ordered"] == [1, 2, 3] and out["index_file"] is True


def test_a_zero_size_archive_is_refused():
    assert A.split_archive(0)["ok"] is False


def test_csv_needs_a_bom_to_open_correctly():
    out = A.encoding_check(True, False, True)
    assert out["ready"] is False and out["bom_for_csv"] is False


def test_utf8_text_with_bom_is_ready():
    assert A.encoding_check(True, True, True)["ready"] is True


def test_the_archive_has_separate_folders_and_an_index():
    out = A.folder_layout()
    assert set(out["folders"]) == set(A.ARCHIVE_FOLDERS) and out["index_file"] is True


def test_both_channels_work_with_the_same_identity():
    out = A.channel_parity("تيليجرام", same_identity=True)
    assert out["deliver_on_current"] is True


def test_a_different_identity_blocks_the_other_channel():
    assert A.channel_parity("واتساب", same_identity=False)["ok"] is False


def test_an_unknown_channel_is_refused():
    assert A.channel_parity("سيجنال", same_identity=True)["ok"] is False


def test_an_unverified_session_is_blocked_from_the_archive():
    out = A.ownership_check(False, unusual=False)
    assert out["blocked"] is True


def test_unusual_archive_requests_are_logged():
    out = A.ownership_check(True, unusual=True)
    assert out["logged_unusual"] is True and out["short_ttl"] is True


def test_error_export_carries_every_required_field():
    out = A.error_export([{"subject": "فقه", "lesson": "الطهارة", "kind": "استثناء",
                           "date": "١٠/١٠", "count": 2, "note": "تجاهل الشرط"}])
    assert out["rows"][0]["count"] == 2 and out["rows"][0]["note"] == "تجاهل الشرط"


def test_an_incomplete_error_record_is_refused():
    out = A.error_export([{"subject": "فقه"}])
    assert out["ok"] is False and out["missing"]


def test_a_failed_restore_rolls_back_entirely():
    out = A.restore_atomic(10, failure_at=4)
    assert out["rolled_back"] is True and out["committed"] == 0
    assert out["partial_saved"] is False


def test_a_clean_restore_commits_every_record():
    out = A.restore_atomic(10)
    assert out["committed"] == 10 and out["rolled_back"] is False


def test_an_empty_restore_is_refused():
    assert A.restore_atomic(0)["ok"] is False


def test_a_soft_deleted_account_can_be_restored_in_the_grace_period():
    out = A.grace_delete(7)
    assert out["can_restore"] is True and out["soft_deleted"] is True


def test_after_the_grace_period_restore_is_closed():
    assert A.grace_delete(0)["can_restore"] is False


def test_negative_grace_days_are_refused():
    assert A.grace_delete(-1)["ok"] is False


def test_repeating_a_restore_does_not_duplicate_records():
    out = A.idempotent_restore(["1", "2"], ["2", "3"])
    assert out["insert"] == ["3"] and out["skipped"] == 1


def test_an_empty_incoming_restore_is_refused():
    assert A.idempotent_restore(["1"], [])["ok"] is False


def test_an_integrity_test_passes_when_all_tables_read():
    out = A.integrity_test(["grades", "errors"], ["grades", "errors"])
    assert out["passed"] is True and out["alert_maintenance"] is False


def test_a_missing_table_fails_the_integrity_test():
    out = A.integrity_test(["grades"], ["grades", "errors"])
    assert out["passed"] is False and out["missing"] == ["errors"]


def test_a_corrupt_archive_is_not_written():
    out = A.corrupt_archive(False, "errors.json")
    assert out["safe_to_write"] is False and "errors.json" in out["report"]


def test_a_sound_archive_is_written():
    assert A.corrupt_archive(True)["safe_to_write"] is True


def test_records_bind_to_an_internal_identity_not_the_phone():
    out = A.phone_decoupled("stu-123")
    assert out["phone_changeable"] is True and out["records_kept"] is True


def test_an_identity_is_required_for_decoupling():
    assert A.phone_decoupled("")["ok"] is False


def test_a_transfer_code_is_short_lived_and_single_use():
    out = A.transfer_code(24, True, True)
    assert out["ttl_hours"] == 24 and out["single_use"] is True
    assert out["notify_old_channel"] is True and out["reveals_records"] is False


def test_a_long_lived_transfer_code_is_refused():
    assert A.transfer_code(72)["ok"] is False


def test_a_csv_export_is_excel_ready():
    out = A.csv_export([{"المادة": "فقه", "الدرجة": "٨"}], ["المادة", "الدرجة"])
    assert out["excel_ready"] is True and out["utf8_bom"] is True


def test_a_csv_export_with_a_missing_column_is_refused():
    out = A.csv_export([{"المادة": "فقه"}], ["المادة", "الدرجة"])
    assert out["ok"] is False and out["missing"] == ["الدرجة"]


def test_secrets_are_blocked_from_the_archive():
    out = A.secrets_filter("المفتاح sk-live-123")
    assert out["blocked"] is True and out["clean"] is False


def test_a_clean_payload_passes_the_secret_filter():
    out = A.secrets_filter("درجات الفقه ٨ من ١٠")
    assert out["clean"] is True


def test_private_fields_are_dropped_from_a_general_export():
    out = A.private_fields(["المادة", "رقم الهاتف"], "عام")
    assert out["blocked"] == ["رقم الهاتف"] and out["exportable"] == ["المادة"]


def test_a_private_export_keeps_its_fields():
    out = A.private_fields(["المادة", "رقم الهاتف"], "خاص")
    assert len(out["exportable"]) == 2


def test_an_unknown_export_mode_is_refused():
    assert A.private_fields(["المادة"], "مشاركة")["ok"] is False


def test_storage_usage_warns_near_the_cap():
    out = A.storage_cap(85, 100)
    assert out["percent"] == 85 and out["advise_cleanup"] is True


def test_usage_over_the_cap_is_flagged():
    assert A.storage_cap(120, 100)["over_cap"] is True


def test_study_records_are_kept_permanently():
    assert A.retention("درجات")["auto_delete"] is False


def test_temporary_files_are_deleted_after_their_purpose():
    assert A.retention("أرشيف مؤقت")["auto_delete"] is True


def test_an_unknown_data_kind_is_refused():
    assert A.retention("سجلات عشوائية")["ok"] is False


def test_repeated_archive_requests_are_rate_limited():
    out = A.rate_limit(3, 3, 24)
    assert out["blocked"] is True and out["retry_after_hours"] == 24


def test_a_first_request_is_allowed():
    out = A.rate_limit(1, 3, 24)
    assert out["allowed"] is True and out["retry_after_hours"] == 0


def test_other_students_records_are_dropped():
    out = A.other_students_filter("stu-1", [{"student_id": "stu-1"},
                                            {"student_id": "stu-2"}])
    assert out["kept"] == 1 and out["dropped_other_students"] == 1


def test_filtering_needs_the_student_identity():
    assert A.other_students_filter("", [])["ok"] is False


def test_final_deletion_needs_explicit_confirmation():
    assert A.final_deletion(False, True)["ok"] is False


def test_final_deletion_offers_a_last_copy_first():
    out = A.final_deletion(True, copy_offered=True)
    assert out["deleted"] is True and out["copy_offered_before"] is True

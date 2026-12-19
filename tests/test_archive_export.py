from kemet_ext import archive_export as A


def test_integrity():
    assert A.archive_integrity(100, True)["ok"] is True
    assert A.archive_integrity(100, False)["ok"] is False
    assert A.archive_integrity(0, True)["ok"] is False
    assert A.archive_integrity("كبير", True)["ok"] is False


def test_scope_and_preview():
    assert A.archive_scope()["scope"] == "الكل"
    assert A.archive_scope("نحو", "أكتوبر")["scope"]["subject"] == "نحو"
    assert len(A.archive_preview(["أ", "ب", "ج", "د"])["sample"]) == 3
    assert A.archive_preview([])["ok"] is False


def test_compare_and_compress():
    out = A.compare_with_last_archive(["أ", "ب"], ["أ"])
    assert out["added"] == ["ب"] and out["removed"] == []
    assert A.compare_with_last_archive([], [])["ok"] is False
    assert A.compress_archive("json", 20)["ok"] is False
    assert A.compress_archive("zip", 20)["ok"] is True
    assert A.compress_archive("json", 2)["ok"] is True


def test_drafts_and_timestamps():
    out = A.exclude_drafts([{"draft": True}, {"draft": False}, {"welcome": True}])
    assert out["keep"] == 1 and out["dropped"] == 2
    assert A.exclude_drafts([])["ok"] is False
    assert A.timestamp_each([{"at": "1"}, {"at": ""}])["missing"] == [2]
    assert A.timestamp_each([{"at": "1"}])["ok"] is True


def test_retention_and_json():
    assert A.temp_retention_hours(12)["ok"] is True
    assert A.temp_retention_hours(48)["ok"] is False
    out = A.json_pretty({"a": 1})
    assert "\n" in out["text"] and out["lines"] == 3
    assert A.json_pretty(object())["ok"] is False


def test_report_and_maintenance():
    assert A.archive_report(True)["ok"] is True
    assert A.archive_report(False, "")["ok"] is False
    assert "سبب" in A.archive_report(False, "")["verdict"]
    assert A.archive_report(False, "مساحة ممتلئة")["ok"] is False
    assert "صيانة" in A.maintenance_mode(True)["reply"]
    assert A.maintenance_mode(False)["reply"] is None


def test_verify_restore():
    assert A.verify_restore({"a": 1}, {"a": 1})["ok"] is True
    bad = A.verify_restore({"a": 1, "b": 2}, {"a": 9})
    assert bad["missing"] == ["b"] and bad["changed"] == ["a"]
    assert A.verify_restore("x", {})["ok"] is False


def test_context_and_transfer():
    assert A.restore_last_context("كنت في التسميع")["ok"] is True
    assert A.restore_last_context("")["ok"] is False
    assert A.transfer_all(True, True, True)["ok"] is True
    assert A.transfer_all(True, False, True)["missing"] == ["الدرجات"]


def test_platform_compat():
    assert A.platform_compat("واتساب", "تيليجرام")["compatible"] is True
    assert A.platform_compat("واتساب", "واتساب")["ok"] is True
    assert A.platform_compat("", "تيليجرام")["ok"] is False


def test_exports():
    assert A.export_notes(["ملاحظة"])["printable"] is True
    assert A.export_notes([])["ok"] is False
    assert A.export_terms(["مصطلح"])["count"] == 1
    assert A.export_terms([])["ok"] is False
    assert A.choose_format("درجات")["format"] == "CSV"
    assert A.choose_format("غرض")["ok"] is False
    assert A.final_review_pack(["أ", "ب"])["count"] == 2
    assert A.final_review_pack([])["ok"] is False


def test_sources_and_lessons():
    assert A.include_sources([{"source": "كتاب"}])["ok"] is True
    assert A.include_sources([{"source": ""}])["missing"] == [1]
    assert A.export_lessons_homework(["حصة"])["count"] == 1
    assert A.export_lessons_homework([])["ok"] is False


def test_copy_footer():
    out = A.copy_ready_summary(" ".join(["كلمة"] * 10), 5)
    assert out["truncated"] is True and len(out["text"].split()) == 5
    assert A.copy_ready_summary("")["ok"] is False
    assert A.footer("١٢/١", "آخر ٣٠ يوم")["ok"] is True
    assert A.footer("١٢/١", "")["ok"] is False


def test_attachments():
    rows = [{"name": "صغير", "size_mb": 2}, {"name": "ضخم", "size_mb": 50},
            {"name": "غير دراسي", "size_mb": 1, "unrelated": True}]
    out = A.exclude_large_attachments(rows)
    assert out["kept"] == ["صغير"] and len(out["skipped"]) == 2
    assert A.exclude_large_attachments([])["kept"] == []
    assert A.exclude_large_attachments([{"name": "x", "size_mb": "كبير"}])["ok"] is False


def test_cleanup_and_storage():
    assert A.cleanup_failed_exports([])["cleaned"] == 0
    assert A.cleanup_failed_exports(["a", "b"])["cleaned"] == 2
    assert A.storage_warning(90, 100)["ok"] is False
    assert A.storage_warning(10, 100)["ok"] is True
    assert A.storage_warning(10, 0)["ok"] is False


def test_transparency_and_unlink():
    assert "بيتأرشف" in A.transparency_message()["message"]
    assert A.unlink_deleted_attachments(["أ"], ["أ"])["ok"] is False
    assert A.unlink_deleted_attachments(["أ"], ["ب"])["ok"] is True


def test_differential_mastery_grades():
    out = A.differential_archive(["أ", "ب"], ["أ"])
    assert out["fresh"] == ["ب"] and out["skipped"] == 1
    assert A.include_mastery([{"mastered": True}])["ok"] is True
    assert A.include_mastery([{"mastered": None}])["missing"] == [1]
    assert A.include_mastery([])["ok"] is False
    ok = A.restore_grades([{"original": 5, "current": 7}])
    assert ok["changed"] == 1
    assert A.restore_grades([{"original": None}])["ok"] is False


def test_phone_and_notice():
    assert A.phone_change_plan(True)["ok"] is True
    assert "أرشيف" in A.phone_change_plan(False)["steps"][0]
    assert "اكتمل" in A.transfer_complete_notice(True)["notice"]
    assert "شغال" in A.transfer_complete_notice(False, 2)["notice"]


def test_table_and_text():
    assert A.comparison_table([{"a": 1}])["rows"] == 1
    assert A.comparison_table([])["ok"] is False
    out = A.plain_text_export(["أ", "ب"])
    assert out["text"].startswith("- أ")
    assert A.plain_text_export([])["ok"] is False


def test_strip_errors():
    assert A.strip_internal_errors("Traceback: ...")["ok"] is False
    assert A.strip_internal_errors("ملاحظة عادية")["ok"] is True
    assert A.strip_internal_errors("")["ok"] is False


def test_privacy_and_paths():
    assert "بياناتك" in A.privacy_notice()["notice"]
    assert A.separate_archive_path(30, 2)["ok"] is True
    assert A.separate_archive_path(1, 2)["ok"] is False
    assert A.restore_after_wipe(True)["restorable"] is True
    assert A.restore_after_wipe(False)["ok"] is False


def test_errors_sheet_and_beta():
    out = A.frequent_errors_sheet([{"error": "أ", "count": 5}, {"error": "ب", "count": 2}], 1)
    assert out["sheet"] == ["أ"]
    assert A.frequent_errors_sheet([])["ok"] is False
    assert A.archive_before_beta(True)["archived"] is True
    assert A.archive_before_beta(False)["ok"] is False


def test_prefs_and_totals():
    assert A.transfer_preferences(["تذكير ٨م"])["count"] == 1
    assert A.transfer_preferences([])["ok"] is False
    out = A.grades_table_with_total([{"score": 40, "max": 50}, {"score": 10, "max": 50}])
    assert out["percent"] == 50.0
    assert A.grades_table_with_total([{"score": 1, "max": 0}])["ok"] is False


def test_sort_and_confidence():
    assert A.error_sort("الأحدث")["ok"] is True
    assert A.error_sort("بالحجم")["ok"] is False
    assert A.confidence_flag(True)["label"] == "مؤكدة"
    assert A.confidence_flag(False)["label"] == "تحتاج مراجعة"

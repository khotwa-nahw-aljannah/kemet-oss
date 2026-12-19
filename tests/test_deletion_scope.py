from kemet_ext import deletion_scope as D


def test_a_full_erase_covers_every_area():
    out = D.full_erase("stu-1")
    assert out["ok"] is True and len(out["areas"]) == len(D.DATA_AREAS)


def test_a_full_erase_needs_an_identity():
    assert D.full_erase("")["ok"] is False


def test_a_subject_delete_keeps_the_other_subjects():
    out = D.partial_by_subject("stu-1", "فقه")
    assert out["subject"] == "فقه" and "grades" in out["keep"]


def test_a_subject_delete_needs_both_values():
    assert D.partial_by_subject("stu-1", "")["ok"] is False


def test_a_period_delete_uses_the_range():
    out = D.partial_by_period(1, 30)
    assert out["start"] == 1.0 and out["end"] == 30.0


def test_a_reversed_period_is_refused():
    assert D.partial_by_period(30, 1)["ok"] is False


def test_a_negative_period_is_refused():
    assert D.partial_by_period(-1, 5)["ok"] is False


def test_selective_delete_keeps_the_rest():
    out = D.selective_delete(["errors", "grades"])
    assert out["delete"] == ["errors", "grades"] and "summaries" in out["keep"]


def test_selective_delete_needs_kinds():
    assert D.selective_delete([])["ok"] is False


def test_an_unknown_data_kind_is_refused():
    assert D.selective_delete(["everything"])["ok"] is False


def test_the_first_confirmation_is_required():
    out = D.double_confirm(False, False)
    assert out["proceed"] is False and out["stage"] == 1


def test_the_second_confirmation_is_required():
    out = D.double_confirm(True, False)
    assert out["proceed"] is False and out["stage"] == 2


def test_both_confirmations_allow_deletion():
    assert D.double_confirm(True, True)["proceed"] is True


def test_a_complete_receipt_lists_the_deleted_items():
    out = D.deletion_receipt({"deleted": {"answers": 5, "memories": 3}})
    assert out["ok"] is True and out["total"] == 8


def test_a_receipt_with_a_failure_is_not_ok():
    out = D.deletion_receipt({"deleted": {"answers": 5}, "failed": ["files"]})
    assert out["ok"] is False and out["failed"] == ["files"]


def test_a_receipt_needs_a_report():
    assert D.deletion_receipt({})["ok"] is False


def test_no_ghost_recall_after_deletion():
    out = D.memory_purge_check([{"where": "memories", "recalled": 0}])
    assert out["ok"] is True


def test_a_ghost_recall_is_caught():
    out = D.memory_purge_check([{"where": "memories", "recalled": 2}])
    assert out["ok"] is False and out["ghosts"]


def test_purge_check_needs_an_audit():
    assert D.memory_purge_check([])["ok"] is False


def test_all_files_deleted_passes():
    assert D.files_purge([{"name": "a.pdf", "deleted": True}])["ok"] is True


def test_a_leftover_file_is_caught():
    out = D.files_purge([{"name": "a.pdf", "deleted": False}])
    assert out["ok"] is False and out["left"] == 1


def test_files_purge_needs_files():
    assert D.files_purge([])["ok"] is False


def test_reminders_for_deleted_data_are_stopped():
    out = D.scheduled_stop([{"id": "t1", "data_deleted": True}, {"id": "t2"}])
    assert out["stopped"] == 1 and out["keep"] == 1


def test_no_affected_reminders_is_reported():
    out = D.scheduled_stop([{"id": "t1"}])
    assert out["stopped"] == 0


def test_scheduled_stop_needs_tasks():
    assert D.scheduled_stop([])["ok"] is False


def test_an_automatic_restore_is_blocked():
    out = D.no_auto_restore({"automatic": True})
    assert out["ok"] is False and out["blocked"] is True


def test_a_restore_without_an_explicit_request_is_blocked():
    out = D.no_auto_restore({"automatic": False})
    assert out["ok"] is False


def test_an_explicit_restore_is_allowed():
    assert D.no_auto_restore({"explicit_request": True})["allowed"] is True


def test_restore_check_needs_an_attempt():
    assert D.no_auto_restore({})["ok"] is False


def test_deleting_memory_only_keeps_grades():
    out = D.memory_only_delete("الذاكرة فقط")
    assert out["delete"] == ["memories"] and "grades" in out["keep"]


def test_deleting_grades_only_keeps_memory():
    out = D.memory_only_delete("الدرجات فقط")
    assert out["delete"] == ["grades"] and "memories" in out["keep"]


def test_an_unknown_memory_scope_is_refused():
    assert D.memory_only_delete("كل حاجة")["ok"] is False


def test_only_sensitive_items_are_deleted():
    out = D.sensitive_only_delete([{"text": "أ", "kind": "أسري"},
                                   {"text": "ب", "kind": "دراسي"}])
    assert out["count"] == 1


def test_no_sensitive_items_is_a_valid_answer():
    out = D.sensitive_only_delete([{"text": "ب", "kind": "دراسي"}])
    assert out["count"] == 0


def test_sensitive_delete_needs_items():
    assert D.sensitive_only_delete([])["ok"] is False

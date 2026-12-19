from kemet_ext import minor_privacy as M


def test_notification_preview():
    assert M.hide_notification_preview(True, True)["preview"] is False
    assert M.hide_notification_preview(True, False)["ok"] is False
    assert M.hide_notification_preview(False, False)["preview"] is True


def test_quiet_hours():
    assert M.quiet_hours(21)["quiet"] is True
    assert M.quiet_hours(10)["quiet"] is False
    assert M.quiet_hours(25)["ok"] is False


def test_one_line_reply():
    out = M.one_line_reply(True, "شرح طويل. تفصيل تاني.")
    assert out["truncated"] is True and "." not in out["reply"]
    assert M.one_line_reply(False, "شرح")["reply"] == "شرح"
    assert M.one_line_reply(True, "")["ok"] is False


def test_block_export():
    assert M.block_export(True)["allowed"] is False
    assert M.block_export(False)["allowed"] is True


def test_hide_attempts():
    assert M.hide_attempt_count(True, 6)["shown"] is False
    assert M.hide_attempt_count(False, 6)["attempts"] == 6
    assert M.hide_attempt_count(True, -1)["ok"] is False


def test_redact():
    out = M.redact_sensitive("الدرجة ٩٠", ["٩٠"])
    assert "▮▮▮" in out["redacted"] and out["count"] == 1
    assert M.redact_sensitive("نص", [])["count"] == 0


def test_delay_grade():
    assert M.delay_final_grade(False, "ضعيف")["shown"] is False
    assert M.delay_final_grade(True, "جيد")["shown"] is True
    assert M.delay_final_grade(True, "")["ok"] is False


def test_questions_only():
    out = M.questions_only_mode(True)
    assert out["show_answers"] is False and out["show_grade"] is False
    assert M.questions_only_mode(False)["show_answers"] is True


def test_retention():
    assert M.retention_days(True, 90)["ok"] is False
    assert M.retention_days(True, 10)["ok"] is True
    assert M.retention_days(False, 365)["ok"] is True


def test_blocked_feature():
    assert M.notify_blocked_feature("التصدير", "قيود العمر")["ok"] is True
    assert M.notify_blocked_feature("التصدير", "")["ok"] is False


def test_cap_and_log():
    assert M.cap_saved_messages(100)["ok"] is True
    assert M.cap_saved_messages(900)["ok"] is False
    assert M.log_settings_change("تغيير", immutable=True)["immutable"] is True
    assert M.log_settings_change("تغيير", immutable=False)["ok"] is False


def test_close_session():
    assert M.close_session_on_scope_violation(2)["closed"] is True
    assert M.close_session_on_scope_violation(1)["closed"] is False
    assert M.close_session_on_scope_violation(0)["closed"] is False


def test_voice_note_protection():
    assert M.protect_voice_note("أحمد", "أحمد")["blocked"] is False
    assert M.protect_voice_note("أحمد", "غيره")["blocked"] is True


def test_no_ranking():
    assert M.no_ranking("تقرير", False)["ok"] is True
    assert M.no_ranking("تقرير فيه ترتيب", True)["ok"] is False


def test_hide_struggles_and_failed():
    assert M.hide_past_struggles("نحو", ["تعثر"])["hidden"] == ["تعثر"]
    assert M.exclude_failed_questions("نشاط", ["س١"])["excluded"] == ["س١"]


def test_separate_logs():
    assert M.separate_private_logs(["أ"], ["ب"])["ok"] is True
    assert M.separate_private_logs(["أ"], ["أ"])["ok"] is False


def test_progress_notice():
    assert M.progress_notice_neutral("متأخر في النحو")["ok"] is False
    assert M.progress_notice_neutral("خلصت درس النهاردة")["ok"] is True


def test_history_and_jokes():
    assert M.hide_from_history("سؤال", True)["visible"] is False
    assert M.hide_from_history("سؤال", False)["visible"] is True
    assert M.joke_fact_storage("مزحة", True)["stored"] is False
    assert M.joke_fact_storage("معلومة", False)["stored"] is True


def test_exam_notes_scope():
    assert M.exam_notes_not_in_reminders("ملاحظة", "عام")["ok"] is False
    assert M.exam_notes_not_in_reminders("ملاحظة", "خاص")["ok"] is True


def test_cleanup_refs():
    out = M.cleanup_broken_refs(["أ", "ب"], ["أ"])
    assert out["broken"] == ["أ"] and out["kept"] == ["ب"]
    assert M.cleanup_broken_refs(["أ"], [])["ok"] is True


def test_delete_helpers():
    out = M.delete_notes_tags(["ن١", "ن٢"], ["و١"])
    assert out["deleted_notes"] == 2 and out["deleted_tags"] == 1
    assert M.undo_window(30)["ok"] is True
    assert M.undo_window(2)["ok"] is False
    assert M.post_delete_summary(["درس"])["ok"] is True
    assert M.post_delete_summary([])["ok"] is False


def test_pending_and_derived():
    tasks = [{"title": "مهمة", "ref": "د١"}, {"title": "تانية", "ref": "د٢"}]
    out = M.pending_tasks_cleanup(tasks, ["د١"])
    assert out["orphan"] == ["مهمة"]
    assert M.pending_tasks_cleanup([{"title": "ت", "ref": "د٣"}], ["د١"])["ok"] is True
    assert M.text_backup_before_delete()["available"] is True
    assert M.delete_derived(["ملخص"], ["ملخص"])["ok"] is False
    assert M.delete_derived(["ملخص"], [])["ok"] is True


def test_explain_modes():
    out = M.explain_delete_modes(True, True)
    assert out["partial"] and out["full"]
    assert M.explain_delete_modes(False, False)["ok"] is False


def test_parent_reports():
    assert M.parent_schedule("أسبوعي")["ok"] is True
    assert M.parent_schedule("كل شوية")["ok"] is False
    assert M.hide_book_names("الطالب بيتعثر في «المغني»")["ok"] is False
    assert M.hide_book_names("الطالب بيتقدم كويس")["ok"] is True
    assert M.monthly_summary(["إشعار"])["count"] == 1
    assert M.monthly_summary([])["count"] == 0

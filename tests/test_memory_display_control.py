from kemet_ext import memory_display_control as M


def test_sensitive_memories_are_excluded_from_a_study_question():
    out = M.recall_filter("سؤال دراسي", [{"text": "درس", "kind": "دراسي"},
                                          {"text": "مشكلة", "kind": "أسري"}])
    assert out["used"][0]["kind"] == "دراسي" and out["excluded"] == 1


def test_no_sensitive_memories_means_nothing_excluded():
    out = M.recall_filter("سؤال دراسي", [{"text": "درس", "kind": "دراسي"}])
    assert out["excluded"] == 0


def test_help_requests_keep_full_memory():
    out = M.recall_filter("طلب مساعدة", [{"text": "مشكلة", "kind": "أسري"}])
    assert len(out["used"]) == 1


def test_an_unknown_question_kind_is_refused():
    assert M.recall_filter("شيء", [{"text": "x"}])["ok"] is False


def test_recall_needs_memories():
    assert M.recall_filter("سؤال دراسي", [])["ok"] is False


def test_the_student_id_is_removed_from_a_tool_link():
    out = M.sanitize_tool_link("https://x.test/r?sid=stu-1", "stu-1")
    assert "stu-1" not in out["link"] and out["removed"]


def test_account_fields_are_removed_from_a_link():
    out = M.sanitize_tool_link("https://x.test/r?رقم الهاتف=0100")
    assert "0100" not in out["link"]


def test_a_clean_link_passes():
    out = M.sanitize_tool_link("https://x.test/lesson", "stu-1")
    assert out["removed"] == []


def test_a_link_is_required():
    assert M.sanitize_tool_link("")["ok"] is False


def test_a_deleted_message_is_not_stored():
    out = M.deleted_message_guard({"deleted": True})
    assert out["store"] is False and out["purge"] is True


def test_an_edited_message_keeps_only_the_new_version():
    out = M.deleted_message_guard({"edited": True})
    assert out["store"] is True and out["use"] == "النسخة المعدّلة"


def test_a_normal_message_is_stored():
    assert M.deleted_message_guard({"id": "m1"})["store"] is True


def test_deleted_message_guard_needs_a_message():
    assert M.deleted_message_guard({})["ok"] is False


def test_full_exam_error_detail_needs_confirmation():
    out = M.exam_error_detail_scope("تفصيل كامل")
    assert out["ok"] is False and out["needs_confirmation"] is True


def test_the_error_summary_is_shown_by_default():
    assert M.exam_error_detail_scope("ملخص")["ok"] is True


def test_an_unknown_scope_is_refused():
    assert M.exam_error_detail_scope("كل حاجة")["ok"] is False


def test_account_data_is_stripped_from_error_messages():
    out = M.sanitize_error_message("فشل الطلب للطالب 0100", {"phone": "0100"})
    assert "0100" not in out["text"] and out["removed"]


def test_a_clean_error_message_passes():
    out = M.sanitize_error_message("فشل الاتصال بالخدمة")
    assert out["removed"] == []


def test_error_sanitizing_needs_text():
    assert M.sanitize_error_message("")["ok"] is False


def test_sensitive_data_needs_confirmation_before_showing():
    out = M.confirm_before_sensitive(True)
    assert out["shown"] is False and out["needs_confirmation"] is True


def test_confirmed_sensitive_data_is_shown():
    assert M.confirm_before_sensitive(True, confirmed=True)["shown"] is True


def test_nothing_is_shown_when_not_requested():
    assert M.confirm_before_sensitive(False)["shown"] is False


def test_embarrassing_non_study_text_is_not_stored():
    out = M.non_study_storage("أنا غبي ومحرج")
    assert out["ok"] is False and out["blocked"] is True


def test_study_text_is_stored():
    assert M.non_study_storage("اشرح درس الوضوء")["ok"] is True


def test_storage_check_needs_text():
    assert M.non_study_storage("")["ok"] is False


def test_a_matching_session_can_show_the_full_log():
    out = M.session_identity_check({"student_id": "stu-1", "platform": "telegram"},
                                   {"student_id": "stu-1"})
    assert out["ok"] is True


def test_a_mismatched_session_cannot_show_the_full_log():
    out = M.session_identity_check({"student_id": "stu-2", "platform": "telegram"},
                                   {"student_id": "stu-1"})
    assert out["ok"] is False and out["blocked"] is True


def test_an_incomplete_session_is_refused():
    assert M.session_identity_check({"student_id": "stu-1"}, {"student_id": "stu-1"})["ok"] is False


def test_sensitive_tool_data_is_quarantined():
    out = M.quarantine_tool_data({"sensitive": True})
    assert out["quarantined"] is True and out["merge"] is False


def test_general_tool_data_can_be_merged():
    assert M.quarantine_tool_data({"sensitive": False})["merge"] is True


def test_tool_quarantine_needs_a_result():
    assert M.quarantine_tool_data({})["ok"] is False


def test_private_chats_are_excluded_from_aggregation():
    out = M.aggregate_scope([{"id": "c1", "private": True}, {"id": "c2"}])
    assert out["excluded"] == 1 and out["included"] == 1


def test_all_public_chats_can_be_aggregated():
    out = M.aggregate_scope([{"id": "c1"}])
    assert out["excluded"] == 0


def test_aggregation_needs_chats():
    assert M.aggregate_scope([])["ok"] is False


def test_hiding_the_last_reply_needs_confirmation():
    out = M.hide_last_reply(False)
    assert out["hidden"] is False and "إخفاء" in out["prompt"]


def test_a_confirmed_hide_removes_the_reply_from_memory():
    out = M.hide_last_reply(True)
    assert out["hidden"] is True and out["kept_in_memory"] is False


def test_family_details_are_not_stored():
    out = M.family_details_block("أبويا وأمي بيتكلموا في بيتنا")
    assert out["ok"] is False and out["hits"]


def test_study_text_has_no_family_details():
    assert M.family_details_block("الوضوء شرط لصحة الصلاة")["ok"] is True


def test_family_check_needs_text():
    assert M.family_details_block("")["ok"] is False

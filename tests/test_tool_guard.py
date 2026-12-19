from kemet_ext import tool_guard as g


def test_disabling_certificate_check_is_refused():
    out = g.tls_settings({"verify": False})
    assert out["ok"] is False and "مرفوض" in out["verdict"]


def test_default_settings_keep_verification():
    assert g.tls_settings({})["ok"] is True


def test_headers_are_built_per_request():
    base = {"Accept": "json"}
    headers = g.build_headers(base, {"Authorization": "Bearer x"})
    assert headers["Authorization"] == "Bearer x" and "Authorization" not in base


def test_shared_auth_between_services_is_caught():
    a = {"Authorization": "Bearer same", "_service": "gmail"}
    b = {"Authorization": "Bearer same", "_service": "drive"}
    out = g.header_isolation(a, b)
    assert out["ok"] is False and out["leaked"] == ["Authorization"]


def test_separate_auth_passes():
    a = {"Authorization": "Bearer a", "_service": "gmail"}
    b = {"Authorization": "Bearer b", "_service": "drive"}
    assert g.header_isolation(a, b)["ok"] is True


def test_a_token_in_an_error_text_is_masked():
    out = g.redact("failed: Authorization: Bearer abcdef1234567890")
    assert "abcdef1234567890" not in out["text"] and out["redacted"] >= 1


def test_an_api_key_and_a_telegram_token_are_masked():
    out = g.redact("api_key=sk-abcdefghijklmnop and 123456789:AAExampleTokenValueHere")
    assert "sk-abcdefghijklmnop" not in out["text"]
    assert "AAExampleTokenValueHere" not in out["text"]


def test_clean_error_text_is_unchanged():
    out = g.redact("timeout after 20s")
    assert out["redacted"] == 0 and out["text"] == "timeout after 20s"


def test_a_path_in_a_filename_is_stripped_for_display():
    out = g.safe_filename("../../etc/passwd")
    assert out["display"] == "passwd" and out["internal_id"].startswith("file-")


def test_the_original_filename_is_kept_as_metadata():
    out = g.safe_filename("تقرير/المنهج.pdf")
    assert out["original"] == "تقرير/المنهج.pdf" and "/" not in out["display"]


def test_an_empty_filename_gets_a_placeholder():
    assert g.safe_filename("   ")["display"] == "ملف"


def test_a_write_action_needs_write_permission():
    assert g.permission_level("write", "read")["ok"] is False


def test_an_admin_action_needs_admin():
    assert g.permission_level("admin", "write")["ok"] is False
    assert g.permission_level("admin", "admin")["ok"] is True


def test_a_read_action_passes_with_read():
    assert g.permission_level("read", "read")["ok"] is True


def test_an_action_outside_the_allowlist_is_refused():
    out = g.allowlisted("delete_everything", ["list_messages", "get_message"])
    assert out["ok"] is False and "ممنوع التنفيذ" in out["verdict"]


def test_an_allowlisted_action_runs():
    assert g.allowlisted("list_messages", ["list_messages"])["ok"] is True


def test_a_user_cannot_run_an_admin_action():
    out = g.role_gate("user", "admin")
    assert out["ok"] is False and "مفيش تفاصيل إضافية" in out["verdict"]


def test_the_owner_can_run_an_owner_action():
    assert g.role_gate("owner", "owner")["ok"] is True


def test_an_approval_is_bound_to_the_exact_request():
    rec = g.approval_record("gmail", "send", "a@b.c", {"body": "سلام"})
    assert g.approval_valid(rec, {"body": "سلام"})["ok"] is True


def test_changing_a_field_after_approval_voids_it():
    rec = g.approval_record("gmail", "send", "a@b.c", {"body": "سلام"})
    out = g.approval_valid(rec, {"body": "سلام عليكم"})
    assert out["ok"] is False and "باطلة" in out["verdict"]


def test_the_preview_shows_recipient_and_content_before_sending():
    out = g.preview("gmail", "send", {"to": "a@b.c", "subject": "مراجعة", "body": "نص"})
    assert out["needs_approval"] is True
    assert any("a@b.c" in line for line in out["preview"])


def test_the_preview_lists_the_fields_that_will_change():
    out = g.preview("calendar", "update", {"to": "x", "when": "غدًا", "attendees": []})
    assert "attendees" in out["affected"]


def test_write_tools_are_off_by_default():
    out = g.write_enabled({})
    assert out["write"] is False and out["read"] is True


def test_write_tools_can_be_enabled():
    assert g.write_enabled({"WRITE_TOOLS_ENABLED": "1"})["write"] is True


def test_a_payment_action_is_classified_as_financial():
    out = g.impact_of("charge_card")
    assert out["impact"] == "أثر مالي" and "موافقة صريحة" in out["confirm"]


def test_a_send_action_needs_a_preview_and_approval():
    assert g.impact_of("send_message")["confirm"] == "معاينة + موافقة"


def test_a_local_action_needs_no_extra_confirmation():
    assert g.impact_of("format_text")["confirm"] == "مفيش تأكيد إضافي"


def test_a_read_action_is_read_only():
    assert g.impact_of("list_messages")["impact"] == "قراءة"


def test_repeating_the_same_operation_returns_the_first_result():
    store = {}
    calls = {"n": 0}

    def run():
        calls["n"] += 1
        return {"event_id": "e1"}

    first = g.idempotent(store, "create-event-1", run)
    second = g.idempotent(store, "create-event-1", run)
    assert first["reused"] is False and second["reused"] is True
    assert calls["n"] == 1 and second["result"] == {"event_id": "e1"}


def test_a_cancelled_request_is_not_sent():
    assert g.stale_send({"version": 1, "cancelled": True}, 1)["send"] is False


def test_a_changed_request_version_blocks_the_send():
    out = g.stale_send({"version": 1}, 2)
    assert out["send"] is False and "اتغيرت" in out["verdict"]


def test_an_unchanged_request_is_sent():
    assert g.stale_send({"version": 3}, 3)["send"] is True


def test_a_permanent_delete_is_redirected_to_the_archive():
    out = g.delete_guard({"title": "تقرير"}, permanent=True, archived=False)
    assert out["ok"] is False and out["action"] == "archive"


def test_a_permanent_delete_needs_its_own_confirmation():
    out = g.delete_guard({"title": "تقرير"}, permanent=True, archived=True, confirmed=False)
    assert out["ok"] is False and "تأكيد مستقل" in out["verdict"]


def test_a_confirmed_permanent_delete_goes_through():
    out = g.delete_guard({"title": "تقرير"}, permanent=True, archived=True, confirmed=True)
    assert out["ok"] is True and "نهائي" in out["verdict"]


def test_a_soft_delete_needs_no_confirmation():
    assert g.delete_guard({"title": "x"}, permanent=False)["ok"] is True

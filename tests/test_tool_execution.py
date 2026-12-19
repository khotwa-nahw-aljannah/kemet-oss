from kemet_ext import tool_execution as x


def test_a_write_is_logged_with_its_fields():
    out = x.audit_write("update", "file-1", ["title", "body"], "2026-12-13T10:00:00", "success")
    assert out["entry"]["fields"] == ["title", "body"] and "file-1" in out["verdict"]


def test_secret_fields_never_enter_the_audit_log():
    out = x.audit_write("update", "f1", ["title", "access_token"], "2026-12-13T10:00:00", "success")
    assert out["entry"]["fields"] == ["title"]


def test_the_log_returns_the_latest_writes():
    log = [{"at": "2026-12-13T09:00:00"}, {"at": "2026-12-13T11:00:00"}]
    assert x.last_writes(log)["rows"][0]["at"] == "2026-12-13T11:00:00"


def test_the_intended_field_must_actually_change():
    out = x.compare_before_after({"title": "أ"}, {"title": "أ"}, ["title"])
    assert out["ok"] is False and "ما اتغيرتش" in out["verdict"]


def test_an_unintended_field_change_is_caught():
    out = x.compare_before_after({"title": "أ", "body": "ب"},
                                 {"title": "ج", "body": "د"}, ["title"])
    assert out["ok"] is False and out["extra"] == ["body"]


def test_exactly_the_intended_change_passes():
    out = x.compare_before_after({"title": "أ"}, {"title": "ج"}, ["title"])
    assert out["ok"] is True


def test_a_concurrent_change_asks_for_review():
    out = x.concurrent_edit("etag-1", "etag-2")
    assert out["conflict"] is True and "مراجعة" in out["verdict"]


def test_an_unchanged_version_passes():
    assert x.concurrent_edit("etag-1", "etag-1")["ok"] is True


def test_a_field_outside_the_update_scope_is_refused():
    out = x.scoped_update({"title": "أ", "owner": "حد تاني"}, ["title"])
    assert out["ok"] is False and out["blocked"] == ["owner"]


def test_a_scoped_update_passes():
    assert x.scoped_update({"title": "أ"}, ["title"])["ok"] is True


def test_a_live_payment_is_blocked():
    out = x.payment_blocked("charge_card", live=True)
    assert out["blocked"] is True and "مابينفذش" in out["verdict"]


def test_test_mode_payment_data_can_be_shown():
    assert x.payment_blocked("charge_card", live=False)["blocked"] is False


def test_a_non_money_action_is_not_blocked():
    assert x.payment_blocked("list_invoices")["blocked"] is False


def test_a_bulk_send_over_the_limit_is_refused():
    out = x.bulk_send([f"u{i}" for i in range(20)], max_recipients=5)
    assert out["ok"] is False and "أكبر من الحد" in out["verdict"]


def test_a_small_bulk_send_needs_its_own_confirmation():
    out = x.bulk_send(["a", "b"], max_recipients=5)
    assert out["ok"] is True and out["needs_separate_confirm"] is True


def test_two_accounts_need_an_explicit_sender():
    out = x.sender_identity(["me@work", "me@home"], "")
    assert out["ok"] is False and "تحديد هوية المرسل" in out["verdict"]


def test_one_account_is_shown_before_sending():
    out = x.sender_identity(["me@home"], "")
    assert out["ok"] is True and out["identity"] == "me@home"


def test_a_sender_outside_the_connected_accounts_is_refused():
    assert x.sender_identity(["me@home"], "other@x")["ok"] is False


def test_a_duplicated_name_is_not_resolved_by_name_alone():
    out = x.resolve_recipient("محمد", [{"name": "محمد", "email": "a@x"},
                                       {"name": "محمد", "email": "b@x"}])
    assert out["ok"] is False and "حدد الشخص" in out["verdict"]


def test_a_recipient_without_a_handle_is_refused():
    assert x.resolve_recipient("محمد", [{"name": "محمد"}])["ok"] is False


def test_a_single_recipient_with_email_resolves():
    out = x.resolve_recipient("محمد", [{"name": "محمد", "email": "a@x"}])
    assert out["ok"] is True and out["handle"] == "a@x"


def test_a_secret_in_the_message_is_stopped():
    assert x.content_guard("كلمة السر بتاعتي 12345678")["ok"] is False


def test_a_changed_text_after_approval_is_refused():
    out = x.content_guard("نص جديد", approved_text="نص قديم")
    assert out["ok"] is False and "النص النهائي" in out["verdict"]


def test_the_final_text_matching_the_approval_passes():
    assert x.content_guard("نص", approved_text="نص")["ok"] is True


def test_an_old_approval_expires():
    out = x.approval_expiry({"granted_at": "2026-12-13T10:00:00"}, "2026-12-13T12:00:00")
    assert out["ok"] is False and "محتاجة تجديد" in out["verdict"]


def test_a_fresh_approval_is_valid():
    out = x.approval_expiry({"granted_at": "2026-12-13T10:00:00"}, "2026-12-13T10:10:00")
    assert out["ok"] is True


def test_done_is_only_said_when_completed():
    assert x.state_of("executing")["says_done"] is False
    assert x.state_of("completed")["says_done"] is True


def test_an_unknown_state_is_refused():
    assert x.state_of("خلصنا")["ok"] is False


def test_the_state_log_accepts_known_states_only():
    assert x.state_log([{"state": "proposed"}, {"state": "approved"}])["ok"] is True
    assert x.state_log([{"state": "ماشي"}])["ok"] is False


def test_a_failed_verify_after_a_successful_write_does_not_rewrite():
    out = x.write_vs_verify("success", "failed")
    assert out["rewrite"] is False and "مش هنعيد الكتابة" in out["verdict"]


def test_a_failed_write_may_be_retried():
    assert x.write_vs_verify("failed", "failed")["rewrite"] is True


def test_a_verified_write_is_reported_done():
    assert x.write_vs_verify("success", "success")["state"] == "تم ومتحقق"


def test_a_local_cancel_does_not_claim_the_service_cancelled():
    out = x.cancel_semantics(local_cancelled=True, remote_supported=False)
    assert out["state"] == "إلغاء محلي فقط" and out["remote"] is False


def test_a_remote_cancel_is_confirmed():
    out = x.cancel_semantics(True, True, True)
    assert out["state"] == "اتلغى في الخدمة"


def test_a_cancel_still_pending_remotely_is_reported():
    assert x.cancel_semantics(True, True, False)["state"] == "لسه في الخدمة"


def test_sending_is_not_rollbackable_and_is_shown_before_approval():
    out = x.rollback_capability("send_message")
    assert out["supported"] is False and "قبل الموافقة" in out["verdict"]


def test_an_update_is_rollbackable_once_previous_values_are_saved():
    out = x.rollback_capability("update_event", previous_values={"title": "قديم"})
    assert out["supported"] is True and out["ready"] is True


def test_an_update_without_saved_values_is_not_ready_yet():
    out = x.rollback_capability("update_event")
    assert out["supported"] is True and out["ready"] is False

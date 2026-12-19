from kemet_ext import tool_contract as t


def test_every_result_carries_one_shape():
    r = t.wrap({"status": "success", "data": [1]}, source="gmail")
    assert r.ok and r.as_dict()["status"] == "success" and r.source == "gmail"


def test_a_result_off_contract_is_refused_with_the_raw_kept():
    r = t.wrap({"messages": []}, source="gmail")
    assert r.status == "contract_error" and r.raw == {"messages": []}


def test_a_non_dict_response_is_a_contract_error():
    assert t.wrap("نص").status == "contract_error"


def test_an_unknown_status_is_rejected():
    try:
        t.ToolResult("تمام")
    except ValueError:
        return
    raise AssertionError("الحالة الغلط عدّت")


def test_a_type_mismatch_is_reported():
    out = t.check_types("نص", "list")
    assert out["ok"] is False and "list" in out["verdict"]


def test_a_bool_is_not_a_number():
    assert t.check_types(True, "number")["ok"] is False


def test_the_right_type_passes():
    assert t.check_types([1, 2], "list")["ok"] is True


def test_a_missing_field_is_named_in_arabic():
    out = t.check_required({"items": []}, ["prayer_times", "items"])
    assert out["ok"] is False and "مواعيد الصلاة" in out["verdict"]


def test_all_required_fields_present_passes():
    assert t.check_required({"file_id": "x"}, ["file_id"])["ok"] is True


def test_an_empty_list_is_not_a_failure():
    out = t.classify_empty([])
    assert out.status == "empty" and out.ok is True


def test_an_empty_list_is_a_failure_when_the_tool_expects_a_row():
    out = t.classify_empty([], allow_empty=False)
    assert out.status == "failed" and out.ok is False


def test_data_means_success():
    assert t.classify_empty([1]).status == "success"


def test_http_200_with_an_error_body_is_not_success():
    out = t.detect_fake_success(200, {"error": "quota exceeded"})
    assert out["fake"] is True and "مش نجاح" in out["verdict"]


def test_http_200_with_success_false_is_not_success():
    assert t.detect_fake_success(200, {"success": False})["fake"] is True


def test_a_real_success_passes():
    assert t.detect_fake_success(200, {"success": True, "data": 1})["fake"] is False


def test_a_truncated_json_is_flagged_and_never_used():
    out = t.guard_truncated('{"a": 1')
    assert out["ok"] is False and out["retry"] is True and out["data"] is None


def test_a_complete_json_parses():
    assert t.guard_truncated('{"a": 1}')["data"] == {"a": 1}


def test_an_html_page_instead_of_json_is_unavailable():
    out = t.guard_content_type("text/html; charset=utf-8", "<!doctype html><html>")
    assert out["ok"] is False and out["status"] == "unavailable"


def test_json_content_type_passes():
    assert t.guard_content_type("application/json", "{}")["ok"] is True


def test_http_codes_are_explained_in_egyptian_arabic():
    out = t.explain_http(429, action="إرسال رسالة")
    assert "الطلبات كتير" in out["message"] and "إرسال رسالة" in out["message"]


def test_the_message_says_whether_anything_changed():
    assert "مفيش حاجة اتغيرت" in t.explain_http(500)["message"]
    assert "تغيير" in t.explain_http(500, changed=True)["message"]


# بند المراجعة px-2-20 — الدليل على إنه مقفول
def test_403_is_a_scope_problem_not_a_dead_key():
    out = t.classify_auth(403, "insufficient scope")
    assert out["kind"] == "نقص صلاحية" and out["ask_secret"] is False


def test_401_with_an_expired_grant_is_a_credential_problem():
    assert t.classify_auth(401, "invalid_grant: expired")["kind"] == "دخول غير صالح"


def test_an_unknown_auth_error_never_asks_for_secrets():
    assert t.classify_auth(418)["ask_secret"] is False


def test_a_validation_error_names_the_expected_date_format():
    out = t.explain_validation("invalid date format", ["date"])
    assert "سنە-شهر-يوم" in out["hint"] and out["field"] == "date"


def test_a_missing_required_field_is_explained():
    assert "حقل مطلوب ناقص" in t.explain_validation("required field missing")["hint"]


def test_mojibake_arabic_is_refused_and_the_original_kept():
    out = t.guard_arabic("??????")
    assert out["ok"] is False and out["original"] == "??????"


def test_clean_arabic_passes():
    assert t.guard_arabic("مراجعة النحو")["ok"] is True


def test_utc_is_shown_in_the_user_timezone():
    out = t.to_user_tz("2026-12-13T21:30:00+00:00", offset_hours=2)
    assert out["local"].startswith("2026-12-13T23:30")


def test_a_date_can_move_to_the_next_day_in_the_user_timezone():
    out = t.to_user_tz("2026-12-13T23:30:00+00:00", offset_hours=2)
    assert out["day"] == "2026-12-14"


def test_a_local_time_is_made_absolute_before_comparing():
    out = t.absolutize("2026-12-13T23:30:00", offset_hours=2)
    assert out["utc"].startswith("2026-12-13T21:30")

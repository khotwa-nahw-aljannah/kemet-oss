from kemet_ext import tool_api as a


def test_an_unset_environment_is_refused():
    assert a.environment("")["ok"] is False


def test_a_live_key_in_a_test_environment_is_refused():
    out = a.environment("test", "sk_live_123")
    assert out["ok"] is False and "مفتاح إنتاج" in out["verdict"]


def test_a_test_key_in_production_is_refused():
    out = a.environment("production", "sk_test_123")
    assert out["ok"] is False and "مفتاح اختبار" in out["verdict"]


def test_a_test_environment_carries_a_badge():
    out = a.environment("test", "sk_test_123")
    assert out["ok"] is True and out["badge"] == "اختبار"


def test_a_read_with_a_hidden_side_effect_is_treated_as_a_write():
    out = a.read_is_safe("mark_read")
    assert out["safe"] is False and out["needs_write_controls"] is True


def test_a_documented_side_effect_counts_even_with_a_plain_name():
    assert a.read_is_safe("list_messages", documented_side_effect=True)["safe"] is False


def test_a_plain_read_is_safe():
    assert a.read_is_safe("list_messages")["safe"] is True


def test_missing_scopes_are_named():
    out = a.scope_check(["read"], ["read", "write"], ["read", "write"])
    assert out["ok"] is False and out["missing"] == ["write"]


def test_excessive_scopes_outside_policy_are_refused():
    out = a.scope_check(["read", "admin"], ["read"], ["read"])
    assert out["ok"] is False and out["over"] == ["admin"]


def test_exactly_enough_scopes_pass():
    assert a.scope_check(["read"], ["read"], ["read"])["ok"] is True


def test_an_expired_token_must_be_refreshed():
    out = a.token_life({"expires_at": "2026-12-13T09:00:00"}, "2026-12-13T10:00:00")
    assert out["state"] == "منتهي" and out["refresh"] is True


def test_a_token_near_expiry_is_refreshed_early():
    out = a.token_life({"expires_at": "2026-12-13T10:03:00"}, "2026-12-13T10:00:00")
    assert out["state"] == "قريب ينتهي" and out["refresh"] is True


def test_a_fresh_token_needs_no_refresh():
    out = a.token_life({"expires_at": "2026-12-13T11:00:00"}, "2026-12-13T10:00:00")
    assert out["refresh"] is False


def test_a_second_refresh_waits_for_the_lock():
    locks = {}
    first = a.refresh_lock(locks, "acc-1", now=100)
    second = a.refresh_lock(locks, "acc-1", now=110)
    assert first["acquire"] is True and second["acquire"] is False


def test_the_lock_expires_and_allows_a_new_refresh():
    locks = {}
    a.refresh_lock(locks, "acc-1", now=100)
    assert a.refresh_lock(locks, "acc-1", now=200)["acquire"] is True


def test_credential_health_states_are_recorded():
    assert a.credential_health(True, "2026-12-13")["state"] == "valid"
    assert a.credential_health(False, "2026-12-13")["state"] == "invalid"
    assert a.credential_health(None, "2026-12-13")["state"] == "unknown"


def test_an_account_problem_is_not_a_key_problem():
    out = a.key_or_account_error(403, "account_disabled")
    assert out["kind"] == "حساب" and out["fix_by_key_change"] is False


def test_a_bad_credential_is_a_key_problem():
    assert a.key_or_account_error(401, "unauthorized")["kind"] == "اعتماد"


def test_the_official_endpoint_is_pinned_with_its_version():
    out = a.endpoint_of("gmail")
    assert out["base"].startswith("https://gmail.googleapis.com") and out["version"] == "v1"


def test_an_unknown_service_has_no_endpoint():
    assert a.endpoint_of("myspace")["ok"] is False


def test_a_different_api_version_is_refused():
    assert a.endpoint_of("gmail", version="v2")["ok"] is False


def test_a_path_is_built_on_the_pinned_base():
    out = a.safe_endpoint_url("https://api.example/v1", "users/list")
    assert out["url"] == "https://api.example/v1/users/list"


def test_a_full_url_as_a_path_is_refused():
    assert a.safe_endpoint_url("https://api.example/v1", "https://evil.example/x")["ok"] is False


def test_a_traversal_path_is_refused():
    assert a.safe_endpoint_url("https://api.example/v1", "../admin")["ok"] is False


def test_each_operation_keeps_its_designed_version():
    assert a.api_version("list_messages", "v1", requested="v2")["ok"] is False
    assert a.api_version("list_messages", "v1")["ok"] is True


def test_a_disappeared_field_stops_the_operation():
    out = a.schema_drift(["id", "title", "body"], ["id", "title"])
    assert out["ok"] is False and out["missing"] == ["body"]


def test_a_new_field_is_accepted():
    out = a.schema_drift(["id"], ["id", "extra"])
    assert out["ok"] is True and out["added"] == ["extra"]


def test_an_unchanged_schema_passes():
    assert a.schema_drift(["id"], ["id"])["ok"] is True


def test_the_connection_version_is_used_not_the_service_one():
    assert a.account_version({"version": "v3"}, "v2")["ok"] is False
    assert a.account_version({"version": "v3"}, "v3")["ok"] is True


def test_a_connection_without_a_version_is_refused():
    assert a.account_version({}, "v3")["ok"] is False


def test_zero_based_pagination_shifts_the_page():
    assert a.page_param("zero", 1)["param"] == 0
    assert a.page_param("one", 1)["param"] == 1


def test_an_unknown_pagination_mode_is_refused():
    assert a.page_param("half", 1)["ok"] is False


def test_remaining_pages_are_detected():
    out = a.more_pages({"next_cursor": "abc"})
    assert out["has_more"] is True and "جزء من النتائج" in out["verdict"]


def test_the_last_page_is_reported_as_all_results():
    assert a.more_pages({})["has_more"] is False


def test_a_repeated_cursor_stops_the_paging():
    out = a.cursor_guard(["c1"], "c1")
    assert out["ok"] is False and "مش مستقرة" in out["verdict"]


def test_a_new_cursor_continues():
    assert a.cursor_guard(["c1"], "c2")["stop"] is False


def test_no_cursor_ends_the_paging():
    assert a.cursor_guard(["c1"], "")["stop"] is True

from kemet_ext import limits_guard as L


def test_an_unknown_table_is_refused():
    assert L.safe_query("secret_table", ["id"], ["orders"])["ok"] is False


def test_an_injection_shaped_table_name_is_refused():
    assert L.safe_query("orders; DROP TABLE x", ["id"], ["orders"])["ok"] is False


def test_unknown_columns_are_refused():
    out = L.safe_query("orders", ["id", "price"], ["orders"], known_columns=["id"])
    assert out["ok"] is False and out["bad"] == ["price"]


def test_a_clean_query_is_parameterized():
    out = L.safe_query("orders", ["id"], ["orders"], known_columns=["id"])
    assert out["ok"] is True and out["parameterized"] is True


def test_an_update_touching_too_many_rows_stops():
    out = L.rows_affected(40, limit=1)
    assert out["ok"] is False and "متوقفة" in out["verdict"]


def test_a_single_row_update_passes():
    assert L.rows_affected(1, limit=1)["ok"] is True


def test_delete_without_ids_is_refused():
    assert L.bulk_delete([])["ok"] is False


def test_deleting_many_rows_needs_approval():
    out = L.bulk_delete(["1", "2", "3"])
    assert out["ok"] is False and out["needs_approval"] is True


def test_deleting_one_row_passes():
    assert L.bulk_delete(["1"])["ok"] is True


def test_a_unique_violation_is_explained_without_sql():
    out = L.constraint_error('duplicate key value violates unique constraint on column "email"')
    assert out["kind"].startswith("قيمة مكررة") and out["field"] == "email"


def test_a_foreign_key_violation_is_explained():
    assert "مرجع مش موجود" in L.constraint_error("violates foreign key constraint")["verdict"]


def test_a_not_null_violation_is_explained():
    assert "حقل مطلوب فاضي" in L.constraint_error("null value in column \"name\"")["verdict"]


def test_a_single_row_result_is_not_a_list():
    out = L.query_result([{"id": 1}], "one")
    assert out["state"] == "واحد" and out["value"] == {"id": 1}


def test_no_row_for_a_single_result_is_reported():
    assert L.query_result([], "one")["ok"] is False


def test_two_rows_where_one_is_expected_is_reported():
    assert L.query_result([{"id": 1}, {"id": 2}], "one")["ok"] is False


def test_an_optional_result_can_be_empty():
    out = L.query_result([], "optional")
    assert out["ok"] is True and out["state"] == "مفيش"


def test_a_list_result_keeps_its_count():
    assert L.query_result([{"id": 1}], "list")["count"] == 1


def test_import_rejects_invalid_rows_and_reports_them():
    out = L.import_rows([{"name": "أ"}, {"name": ""}], ["name"])
    assert out["ok"] is False and out["rejected"][0]["row"] == 2


def test_a_clean_import_passes():
    assert L.import_rows([{"name": "أ"}], ["name"])["ok"] is True


def test_a_big_batch_is_split():
    out = L.batch_limits(list(range(120)), max_batch=50)
    assert out["count"] == 3


def test_a_partial_batch_failure_is_not_a_success():
    out = L.batch_result([{"ok": True}, {"ok": False}])
    assert out["ok"] is False and out["failed"] == 1


def test_a_full_success_batch_passes():
    assert L.batch_result([{"ok": True}])["ok"] is True


def test_slack_429_waits_for_retry_after():
    out = L.slack_limit(429, 30)
    assert out["ok"] is False and out["wait"] == 30.0


def test_slack_429_without_retry_after_stops_the_route():
    assert L.slack_limit(429, None)["wait"] is None


def test_a_normal_response_has_no_rate_limit():
    assert L.slack_limit(200)["ok"] is True


def test_github_limits_are_read_from_headers():
    out = L.github_limit({"X-RateLimit-Remaining": "3", "X-RateLimit-Reset": "123"})
    assert out["warn"] is True and out["scope"] == "API الأساسي"


def test_search_quota_is_a_separate_scope():
    out = L.github_limit({"X-RateLimit-Remaining": "0"}, search=True)
    assert out["ok"] is False and out["scope"] == "البحث"


def test_a_healthy_github_quota_passes():
    assert L.github_limit({"X-RateLimit-Remaining": "4000"})["ok"] is True


def test_a_google_quota_error_names_the_service_only():
    out = L.google_quota("QuotaExceeded on gmail", "gmail")
    assert out["ok"] is False and "الخدمات التانية زي ما هي" in out["verdict"]


def test_no_quota_error_passes():
    assert L.google_quota("ok")["ok"] is True


def test_the_quota_key_is_per_connected_account():
    out = L.quota_key("google", "acc-1", "gmail")
    assert out["key"].endswith("acc-1") and "بس" in out["verdict"]


def test_a_missing_account_has_no_quota_key():
    assert L.quota_key("google", "", "gmail")["ok"] is False


def test_two_accounts_do_not_share_one_cap():
    usages = {"google:gmail:acc-1": 99}
    assert L.quota_usage(usages, "google:gmail:acc-1", 100)["ok"] is True
    assert L.quota_usage({"google:gmail:acc-1": 100}, "google:gmail:acc-1", 100)["ok"] is False


def test_the_call_budget_stops_the_chain():
    out = L.call_budget(8, budget=8)
    assert out["ok"] is False and "ماتنفذش" in out["verdict"]


def test_a_call_budget_with_room_passes():
    assert L.call_budget(2, budget=8)["left"] == 6


def test_an_expired_deadline_stops_new_steps():
    out = L.deadline(started_at=0, now=30, seconds=25)
    assert out["ok"] is False and "خلصت" in out["verdict"]


def test_a_deadline_with_time_left_passes():
    assert L.deadline(0, 5, seconds=25)["ok"] is True


def test_a_side_tool_is_dropped_when_time_is_short():
    out = L.tool_priority("weather", left_seconds=3, reserve=8)
    assert out["ok"] is False and "بتتلغي" in out["verdict"]


def test_an_essential_tool_keeps_its_reserved_time():
    out = L.tool_priority("quran_ayah", left_seconds=3, reserve=8)
    assert out["ok"] is True and out["essential"] is True

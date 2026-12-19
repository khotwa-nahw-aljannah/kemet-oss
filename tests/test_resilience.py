import pytest

from kemet_ext import resilience as R


def test_each_provider_has_its_own_parallel_limit():
    guard = R.ConcurrencyGuard()
    assert guard.limit_for("slack") != guard.limit_for("notion")


def test_the_limit_holds_and_the_next_call_waits():
    guard = R.ConcurrencyGuard({"slack": 1})
    assert guard.enter("slack")["ok"] is True
    out = guard.enter("slack")
    assert out["ok"] is False and out["wait"] is True


def test_a_finished_call_frees_its_slot():
    guard = R.ConcurrencyGuard({"slack": 1})
    guard.enter("slack")
    guard.exit("slack")
    assert guard.enter("slack")["ok"] is True


def test_an_unknown_provider_uses_the_default_cap():
    assert R.ConcurrencyGuard().limit_for("mystery") == R.DEFAULT_PARALLEL["default"]


def test_quota_reservation_consumes_units():
    store = {}
    assert R.reserve_quota(store, "k", 3, 10)["used"] == 3


def test_two_reservations_cannot_overdraw_the_quota():
    store = {}
    R.reserve_quota(store, "k", 8, 10)
    assert R.reserve_quota(store, "k", 5, 10)["ok"] is False


def test_releasing_returns_the_units():
    store = {}
    R.reserve_quota(store, "k", 5, 10)
    assert R.release_quota(store, "k", 5)["used"] == 0


def test_release_never_goes_negative():
    store = {"k": 1}
    assert R.release_quota(store, "k", 9)["used"] == 0


def test_the_monthly_egress_cap_stops_optional_downloads():
    out = R.egress_cap(900, 200, 1000)
    assert out["ok"] is False and "متوقفة" in out["verdict"]


def test_a_download_inside_the_cap_passes():
    assert R.egress_cap(100, 100, 1000)["ok"] is True


def test_a_filtered_search_weighs_more_than_a_plain_one():
    assert R.op_weight("search", 6)["weight"] > R.op_weight("search", 0)["weight"]


def test_weight_is_computed_before_the_call():
    out = R.op_weight("download", 0)
    assert out["weight"] == 20 and "قبل" not in out["verdict"]


def test_a_wide_chain_of_queries_is_refused():
    plan = [{"filters": 1, "limit": 500}, {"filters": 1, "limit": 500}]
    assert R.prefer_single_query(plan)["ok"] is False


def test_one_narrow_query_passes():
    assert R.prefer_single_query([{"filters": 4, "limit": 20}])["ok"] is True


def test_health_check_uses_a_cheap_endpoint():
    out = R.health_endpoint("github")
    assert out["ok"] is True and out["cost"] == 1 and out["bucket"] == "health"


def test_an_unknown_service_has_no_write_as_health_check():
    assert R.health_endpoint("strange")["ok"] is False


def test_health_usage_is_recorded_separately():
    out = R.health_cost_breakdown(5, 40)
    assert out["health"] == 5 and out["student"] == 40


def test_a_get_is_safe_to_retry():
    assert R.retry_decision("GET", idempotent=False)["retry"] is True


def test_an_idempotent_post_is_safe_to_retry():
    assert R.retry_decision("POST", idempotent=True)["retry"] is True


def test_a_plain_post_is_verified_before_retry():
    out = R.retry_decision("POST", idempotent=False, state_readable=True)
    assert out["retry"] is False and out["verify_first"] is True


def test_an_unverifiable_post_reports_an_unknown_result():
    out = R.retry_decision("POST", idempotent=False)
    assert out["unknown"] is True and "غير مؤكدة" in out["verdict"]


def test_connect_and_read_timeouts_have_different_messages():
    a = R.classify_timeout("connect")
    b = R.classify_timeout("read")
    assert a["message"] != b["message"]


def test_a_read_timeout_does_not_switch_the_provider():
    assert R.classify_timeout("read", switch_provider=True)["switch_provider"] is False


def test_a_connect_timeout_may_switch_the_provider():
    assert R.classify_timeout("connect", switch_provider=True)["switch_provider"] is True


def test_an_unknown_timeout_kind_is_reported():
    assert R.classify_timeout("weird")["ok"] is False


def test_a_complete_body_is_accepted():
    out = R.read_stream([b"ab", b"cd"], declared_length=4)
    assert out["ok"] is True and out["body"] == b"abcd"


def test_a_cut_connection_never_passes_a_partial_body():
    def chunks():
        yield b"ab"
        raise R.TruncatedBody()

    out = R.read_stream(chunks())
    assert out["ok"] is False and out["body"] is None


def test_a_short_body_against_its_declared_length_is_rejected():
    out = R.read_stream([b"ab"], declared_length=10)
    assert out["ok"] is False and out["got"] == 2


def test_an_empty_body_is_rejected():
    assert R.read_stream([])["ok"] is False


def test_a_missing_content_type_is_a_specific_error():
    out = R.check_headers({}, 3)
    assert out["ok"] is False and out["error"] == "content-type_missing"


def test_a_declared_length_that_disagrees_is_not_trusted():
    out = R.check_headers({"Content-Type": "application/json", "Content-Length": "99"}, 3)
    assert out["ok"] is False and out["error"] == "length_mismatch"


def test_an_unparsable_length_is_an_error_not_a_crash():
    out = R.check_headers({"content-type": "application/json", "content-length": "abc"}, 3)
    assert out["error"] == "length_unparsable"


def test_matching_headers_pass():
    assert R.check_headers({"content-type": "application/json", "content-length": "3"}, 3)["ok"] is True


def test_the_same_id_in_two_services_is_a_different_key():
    a = R.resource_key("slack", "acc1", "123")["key"]
    b = R.resource_key("github", "acc1", "123")["key"]
    assert a != b


def test_an_incomplete_resource_key_is_refused():
    assert R.resource_key("slack", "", "123")["ok"] is False


def test_extra_fields_are_ignored_not_fatal():
    out = R.parse_payload({"id": 1, "surprise": "x"}, ["id"])
    assert out["ok"] is True and out["ignored"] == ["surprise"]


def test_a_missing_required_field_is_reported():
    assert R.parse_payload({"id": 1}, ["id", "name"])["ok"] is False


def test_a_changed_schema_contract_is_refused():
    assert R.parse_payload({"id": 1, "schema": "v2"}, ["id"])["ok"] is False


def test_the_matrix_covers_every_tool_with_six_cases():
    out = R.failure_matrix([{"name": "a"}, {"name": "b"}])
    assert out["count"] == 12 and out["tools"] == 2


def test_a_case_that_raises_is_a_failure():
    def handler(case):
        raise RuntimeError("boom")

    case = {"tool": "x", "kind": "فشل", "expect_ok": False}
    assert R.run_case(handler, case)["ok"] is False


def test_a_failure_case_needs_an_arabic_message():
    case = {"tool": "x", "kind": "فشل", "expect_ok": False}
    assert R.run_case(lambda c: "boom", case)["ok"] is False
    assert R.run_case(lambda c: "مش متاح", case)["ok"] is True


def test_a_success_case_needs_a_result():
    case = {"tool": "x", "kind": "نجاح", "expect_ok": True}
    assert R.run_case(lambda c: {"data": 1}, case)["ok"] is True
    assert R.run_case(lambda c: None, case)["ok"] is False

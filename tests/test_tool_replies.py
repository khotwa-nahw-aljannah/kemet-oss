from kemet_ext import tool_replies as R
from kemet_ext.integrations import IntegrationError
from kemet_ext.mock_backend import load_catalog


def test_success_reply_is_arabic():
    out = R.reply(ok=True, service="Gmail", data={"items": []})
    assert out["ok"] is True and R.has_arabic(out["message"])


def test_each_failure_kind_has_arabic_message():
    for kind in R.FAILURES:
        out = R.reply(ok=False, kind=kind, service="Gmail")
        assert R.has_arabic(out["message"]), kind
        assert R.leaks_internal(out["message"]) == [], kind


def test_unknown_kind_falls_back_without_leaking():
    out = R.reply(ok=False, kind="حاجة غريبة", service="Gmail")
    assert out["ok"] is False and out["known"] is False
    assert R.leaks_internal(out["message"]) == []


def test_exception_becomes_arabic_and_keeps_technical():
    out = R.reply(ok=False, service="Gmail", exc=IntegrationError("no grant g1"))
    assert R.has_arabic(out["message"])
    assert "grant" in out["technical"]


def test_coverage_over_all_533_tools():
    result = R.all_tools_covered()
    assert result["ok"] is True
    assert result["tools"] == 533
    assert result["checks"] == 533 * len(R.FAILURES)
    assert result["bad"] == []


def test_coverage_flags_empty_catalog():
    assert R.coverage([])["ok"] is False


def test_call_tool_wraps_failure():
    class Boom:
        def call(self, *a, **k):
            raise IntegrationError("action x is outside this grant")

    out = R.call_tool(Boom(), "g1", "Gmail", "send_email")
    assert out["ok"] is False and R.has_arabic(out["message"])


def test_call_tool_wraps_unexpected_error():
    class Boom:
        def call(self, *a, **k):
            raise RuntimeError("timeout while calling service")

    out = R.call_tool(Boom(), "g1", "Drive", "list_files")
    assert out["ok"] is False and R.has_arabic(out["message"])


def test_call_tool_success():
    class Fine:
        def call(self, *a, **k):
            return {"mock": True}

    out = R.call_tool(Fine(), "g1", "Drive", "list_files")
    assert out["ok"] is True and out["data"]["mock"] is True


def test_sample_replies_are_all_arabic():
    samples = R.sample_replies()
    assert len(samples) == len(R.FAILURES)
    for msg in samples.values():
        assert R.has_arabic(msg)

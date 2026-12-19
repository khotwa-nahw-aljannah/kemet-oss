from kemet_ext import tool_shapes as t
from kemet_ext.mock_backend import load_catalog


def test_every_catalogued_action_gets_a_shape():
    catalog = load_catalog()
    out = t.families_covered([tool.action for tool in catalog])
    assert out["total"] == 533
    # الأدوات اللي اسمها مش على عائلة معروفة بتاخد الشكل العام، ومش بتسقط
    for tool in catalog:
        shape = t.shape_of(tool.action, {"query": "x"})
        assert shape["mock"] is True and shape["action"] == tool.action
        assert "label" in shape


def test_a_list_tool_returns_items_and_a_count():
    out = t.shape_of("list_messages")
    assert out["items"] == [] and out["count"] == 0 and out["family"] == "list"


def test_a_search_tool_echoes_the_query():
    out = t.shape_of("search", {"query": "فواتير"})
    assert out["query"] == "فواتير" and out["family"] == "search"


def test_a_send_tool_is_queued_with_its_echo():
    out = t.shape_of("send_message", {"to": "a@b.c"})
    assert out["queued"] is True and out["to"] == "a@b.c"


def test_a_get_tool_returns_an_item_slot():
    out = t.shape_of("get_message")
    assert out["family"] == "get" and "item" in out and "id" in out


def test_an_unusual_action_falls_back_to_a_generic_shape():
    out = t.shape_of("some_unknown_verb")
    assert out["family"] == "other" and out["label"] == "عملية"


def test_every_refusal_reason_has_an_arabic_message():
    cases = {
        "write grant required for action send_message on Gmail": "إذن كتابة",
        "action x is outside this grant for Gmail": "مش ضمن اللي سمحت",
        "grant is for Gmail, not Drive": "خدمة تانية",
        "no grant": "مفيش تفويض",
        "the grant expired": "انتهت مدته",
        "no catalogued tool Gmail.made_up": "مش موجودة",
        "mock has no handler for made_up": "مش موصولة",
        "request timed out": "اتأخرت",
        "rate limit reached": "الطلبات كتير",
        "401 unauthorized": "تعيد ربط الحساب",
    }
    for technical, expected in cases.items():
        out = t.user_message(technical, service="Gmail")
        assert out["known"] is True, technical
        assert expected in out["message"], (technical, out["message"])


def test_an_unknown_error_still_says_something_useful():
    out = t.user_message("weird internal state")
    assert out["known"] is False and "جرّب تاني" in out["message"]


def test_the_technical_text_is_kept_for_the_log():
    out = t.user_message("write grant required for action x", service="Gmail")
    assert out["technical"].startswith("write grant required")

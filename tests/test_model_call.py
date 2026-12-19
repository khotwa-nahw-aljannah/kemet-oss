"""اختبارات موديل الـentry: ترتيب، تبديل عند الفشل، وسقف يومي."""
from __future__ import annotations

import pytest

from kemet_ext import entry, model_call, router as router_mod
from kemet_ext.providers import ProviderError


def _router(limits=None):
    limits = limits or {}
    catalog = tuple(
        router_mod.ProviderInfo(name, ("chat",), True, "https://example.com",
                                daily_limit=limits.get(name, 0))
        for name in ("first", "second")
    )
    return router_mod.Router(catalog=catalog)


def _transport(answers):
    calls = []

    def transport(info, prompt):
        calls.append((info.name, prompt))
        value = answers.get(info.name, "")
        if isinstance(value, Exception):
            raise value
        return value

    transport.calls = calls
    return transport


def test_first_provider_answers():
    r = _router()
    model = model_call.build(r, _transport({"first": "من الأول"}))
    assert model("إيه رأيك") == "من الأول"
    assert r.used == {"first": 1}


def test_rate_limit_switches_to_the_next_provider():
    r = _router()
    transport = _transport({"first": ProviderError("rate_limit", "بطيء"),
                            "second": "من التاني"})
    model = model_call.build(r, transport)
    assert model("إيه رأيك") == "من التاني"
    assert [name for name, _ in transport.calls] == ["first", "second"]


def test_empty_answer_counts_as_a_failure():
    r = _router()
    transport = _transport({"first": "   ", "second": "من التاني"})
    assert model_call.build(r, transport)("إيه رأيك") == "من التاني"


def test_a_bad_request_at_one_provider_still_gets_an_answer():
    r = _router()
    transport = _transport({"first": ProviderError("bad_request", "غلط"),
                            "second": "من التاني"})
    assert model_call.build(r, transport)("إيه رأيك") == "من التاني"


def test_every_provider_failing_says_so():
    r = _router()
    transport = _transport({"first": ProviderError("timeout", "بطيء"),
                            "second": ProviderError("unavailable", "واقع")})
    with pytest.raises(model_call.ModelUnavailable):
        model_call.build(r, transport)("إيه رأيك")


def test_daily_limit_skips_a_provider():
    r = _router(limits={"first": 1})
    transport = _transport({"first": "من الأول", "second": "من التاني"})
    model = model_call.build(r, transport)
    assert model("أول") == "من الأول"
    assert model("تاني") == "من التاني"


def test_prompt_carries_the_turn_and_the_guidance():
    r = _router()
    transport = _transport({"first": "تمام"})
    model_call.build(r, transport, system="اتكلم مصري", memory=("أحمد طالب",))("السؤال")
    _name, prompt = transport.calls[0]
    assert "اتكلم مصري" in prompt and "أحمد طالب" in prompt
    assert "السؤال" in prompt


def test_context_is_cut_to_the_ceiling():
    r = _router()
    transport = _transport({"first": "تمام"})
    big = "ذاكرة " * 200
    model_call.build(r, transport, system="نظام", memory=(big,), ceiling=60)("السؤال")
    _name, prompt = transport.calls[0]
    assert len(prompt.split()) < 200


def test_entry_uses_the_model_and_reports_its_source():
    r = _router()
    model = model_call.build(r, _transport({"first": "القاهرة كبيرة"}))
    answer = entry.respond("إيه رأيك في القاهرة", model=model)
    assert answer.source == "model"
    assert "القاهرة كبيرة" in answer.text


def test_entry_turns_total_failure_into_an_honest_line():
    r = _router()
    model = model_call.build(r, _transport({"first": ProviderError("timeout", "بطيء"),
                                            "second": ProviderError("timeout", "بطيء")}))
    answer = entry.respond("إيه رأيك في القاهرة", model=model)
    assert answer.source == "none"
    assert answer.text == entry.MODEL_FAILED
    assert any("ModelUnavailable" in note for note in answer.notes)

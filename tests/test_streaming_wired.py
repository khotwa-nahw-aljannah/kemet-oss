"""الرد المتدفق موصول بالمسار، وفشل التسليم مش فشل مزوّد."""
from __future__ import annotations

import pytest

from kemet_ext import channel, entry, identity, model_call, router as router_mod, streaming
from kemet_ext.providers import ProviderError


def _router(*names):
    catalog = tuple(router_mod.ProviderInfo(n, ("chat",), True, "https://x") for n in names)
    return router_mod.Router(catalog=catalog)


def test_deltas_reach_the_user_and_the_full_text_is_returned():
    seen = []

    def open_stream(_name, _prompt):
        yield "أهلاً "
        yield "يا أحمد"

    stream = model_call.build_stream(_router("a"), open_stream)
    text = stream("سؤال", seen.append)
    assert text == "أهلاً يا أحمد"
    assert "".join(seen) == "أهلاً يا أحمد"


def test_a_failing_delivery_does_not_switch_provider():
    def open_stream(_name, _prompt):
        yield "كلام "

    def broken(_piece):
        raise RuntimeError("تعديل الرسالة فشل")

    stream = model_call.build_stream(_router("a", "b"), open_stream)
    assert stream("سؤال", broken) == "كلام "


def test_the_generator_is_closed_on_an_early_exit():
    closed = {"n": 0}

    def open_stream(_name, _prompt):
        try:
            yield "أول "
            yield "تاني"
        finally:
            closed["n"] += 1

    stream = model_call.build_stream(_router("a"), open_stream, deadline_seconds=0.0)
    with pytest.raises(model_call.ModelUnavailable):
        stream("سؤال")
    assert closed["n"] >= 1


def test_a_provider_failing_before_any_delta_falls_back():
    def open_stream(name, _prompt):
        if name == "a":
            raise ProviderError("rate_limit", "بطيء")
        yield "من التاني"

    stream = model_call.build_stream(_router("a", "b"), open_stream)
    assert stream("سؤال") == "من التاني"


def test_entry_uses_the_stream_path():
    def open_stream(_name, _prompt):
        yield "القاهرة "
        yield "كبيرة"

    stream = model_call.build_stream(_router("a"), open_stream)
    answer = entry.respond("احكيني عن القاهرة", stream=stream, on_delta=lambda piece: None)
    assert answer.source == "model"
    assert "القاهرة كبيرة" in answer.text
    assert any("اتدفّق" in note for note in answer.notes)


def test_the_pipeline_can_stream():
    def open_stream(_name, _prompt):
        yield "تمام"

    stream = model_call.build_stream(_router("a"), open_stream)
    pipe = channel.Pipeline(guard=__import__("kemet_ext.webhook_guard", fromlist=["Guard"]).Guard(open_bot=True),
                            identity=identity.IdentityMap(), stream=stream)
    out = pipe.handle(channel.Inbound("telegram", "555555", "u-1", "احكيني عن القاهرة"),
                      on_delta=lambda piece: None)
    assert out.sendable and out.source == "model"

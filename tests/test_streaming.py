"""الرد المتدفق: تبديل المزوّد، والاعتراف بالانقطاع بدل إعادة الكلام."""
from __future__ import annotations

import pytest

from kemet_ext import streaming
from kemet_ext.providers import ProviderError
from kemet_ext.router import ProviderInfo, Router

CHAT = (ProviderInfo("a", ("chat",), True, "https://a.example"),
        ProviderInfo("b", ("chat",), True, "https://b.example"))


def test_a_clean_stream_reports_success():
    result = streaming.stream_with_fallback("chat", CHAT, lambda name: iter(["أهلا", " يا أحمد"]))
    assert result.ok is True
    assert result.provider == "a"
    assert result.text == "أهلا يا أحمد"
    assert result.partial is False


def test_a_provider_that_fails_before_any_word_falls_through():
    def open_stream(name):
        if name == "a":
            raise ProviderError("timeout", "a is slow")
        return iter(["تمام"])

    result = streaming.stream_with_fallback("chat", CHAT, open_stream)
    assert result.ok is True and result.provider == "b"
    assert result.tried == ("a", "b")


def test_a_failure_after_the_first_word_is_not_retried():
    """إعادة المحاولة هنا بتخلي المستخدم يقرا نفس الكلام مرتين."""
    calls = []

    def open_stream(name):
        calls.append(name)
        if name == "a":
            def gen():
                yield "الكلام بدأ"
                raise ProviderError("timeout", "قطع")
            return gen()
        return iter(["من الأول"])

    result = streaming.stream_with_fallback("chat", CHAT, open_stream)
    assert result.ok is False
    assert result.partial is True
    assert result.provider == "a"
    assert result.text == "الكلام بدأ"
    assert calls == ["a"]


def test_a_rejected_key_at_one_provider_tries_the_next():
    seen = []

    def open_stream(name):
        seen.append(name)
        raise ProviderError("auth", "المفتاح مرفوض")

    result = streaming.stream_with_fallback("chat", CHAT, open_stream)
    assert result.ok is False and result.partial is False
    assert len(seen) > 1                     # ٤٠١ عند مزوّد مش وقف للسلسلة
    assert "المفتاح مرفوض" not in (result.reason or "")


def test_an_unsafe_answer_stops_instead_of_trying_again():
    def open_stream(name):
        raise ProviderError("content_policy", "مرفوض")

    result = streaming.stream_with_fallback("chat", CHAT, open_stream)
    assert result.ok is False and result.tried == ("a",)


def test_every_provider_failing_is_reported_honestly():
    def open_stream(name):
        raise ProviderError("timeout", "لا")

    result = streaming.stream_with_fallback("chat", CHAT, open_stream)
    assert result.ok is False and result.text == ""
    assert result.tried == ("a", "b")


def test_an_empty_stream_is_not_success():
    result = streaming.stream_with_fallback("chat", CHAT, lambda name: iter([]))
    assert result.ok is False
    assert result.text == ""


def test_deltas_reach_the_caller_in_order():
    seen = []
    streaming.stream_with_fallback("chat", CHAT, lambda name: iter(["أ", "ب", "ج"]),
                                   seen.append)
    assert "".join(seen) == "أبج"


def test_display_buffer_groups_small_deltas():
    buffer = streaming.DisplayBuffer(min_chars=10, min_words=2)
    assert buffer.push("أ") == ""
    assert buffer.push("هلا") == ""
    assert buffer.push(" بيك") == ""      # ٩ حروف: لسه بدري
    assert buffer.push(" كمان") != ""     # عدّى الحد
    assert buffer.shown


def test_display_buffer_flushes_the_tail():
    buffer = streaming.DisplayBuffer(min_chars=50, min_words=9)
    buffer.push("آخر كلمة")
    assert buffer.pending
    assert buffer.flush() == "آخر كلمة"
    assert buffer.pending == ""


def test_buffer_updates_are_fewer_than_deltas():
    buffer = streaming.DisplayBuffer(min_chars=12, min_words=2)
    updates = []
    text = "النهاردة مذاكرة فيزياء وبعدها كيمياء ورياضيات كمان"
    streaming.stream_with_fallback("chat", CHAT,
                                   lambda name: iter(list(text)),
                                   updates.append, buffer=buffer)
    assert len(updates) < len(text)
    assert "".join(updates) == text


def test_caption_tells_the_user_the_reply_was_cut():
    cut = streaming.StreamResult(False, "a", "نص", partial=True, reason="انقطع بعد ما بدأ")
    assert "اتقطع" in streaming.caption_for(cut)
    assert streaming.caption_for(streaming.StreamResult(True, "a", "نص")) == ""


def test_stream_capability_uses_the_router_catalog():
    router = Router(CHAT)
    result = streaming.stream_capability(router, "chat", lambda name: iter(["أهلا"]))
    assert result.ok is True
    assert router.used == {"a": 1}
    assert router.ledger["a"].ok == 1


def test_stream_capability_records_failures_in_the_ledger():
    router = Router(CHAT)

    def open_stream(name):
        if name == "a":
            raise ProviderError("timeout", "لا")
        return iter(["خلاص"])

    result = streaming.stream_capability(router, "chat", open_stream)
    assert result.provider == "b"
    assert router.ledger["a"].fail == 1
    assert router.ledger["b"].ok == 1


def test_stream_capability_with_no_provider_says_so():
    router = Router(CHAT)
    result = streaming.stream_capability(router, "vision", lambda name: iter(["x"]))
    assert result.ok is False
    assert "no free provider" in result.reason

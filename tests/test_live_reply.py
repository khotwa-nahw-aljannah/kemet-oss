"""الرد المتدفق على قناة حقيقية: إرسال مرة، وتعديل بعده."""
from __future__ import annotations

from kemet_ext import live_reply


class FakeChannel:
    def __init__(self):
        self.sent: list[str] = []
        self.edits: list[tuple[str, str]] = []
        self.counter = 0

    def send(self, text: str) -> str:
        self.counter += 1
        self.sent.append(text)
        return f"msg-{self.counter}"

    def edit(self, message_id: str, text: str) -> None:
        self.edits.append((message_id, text))


def test_the_first_piece_is_sent_and_the_rest_edits_the_same_message():
    channel = FakeChannel()
    reply = live_reply.LiveReply(channel.send, channel.edit, min_chars=1)
    for piece in ("أول جملة واضحة. ", "تاني جملة واضحة. ", "تالت جملة تمام."):
        reply.feed(piece)
    result = reply.finalize()
    assert len(channel.sent) == 1                       # رسالة واحدة بس
    assert result["message_id"] == "msg-1"
    assert channel.edits and all(mid == "msg-1" for mid, _ in channel.edits)
    assert result["text"] == "أول جملة واضحة. تاني جملة واضحة. تالت جملة تمام."


def test_a_rejected_sentence_never_reaches_the_channel():
    channel = FakeChannel()
    reply = live_reply.LiveReply(channel.send, channel.edit, min_chars=1)
    reply.feed("أهلاً بيك. ")
    reply.feed("فاكر لما اتكلمنا قبل كده؟ ")
    reply.feed("باقي الكلام.")
    result = reply.finalize()
    assert result["blocked"]
    assert all("فاكر لما" not in text for text in channel.sent)
    assert all("فاكر لما" not in text for _, text in channel.edits)
    assert "فاكر لما" not in result["text"]


def test_a_failing_edit_does_not_break_the_reply():
    channel = FakeChannel()
    calls = {"n": 0}

    def broken_edit(message_id, text):
        calls["n"] += 1
        raise RuntimeError("تليجرام رفض التعديل")

    reply = live_reply.LiveReply(channel.send, broken_edit, min_chars=1)
    reply.feed("جملة عادية جدًا. ")
    reply.feed("وجملة تانية تمام.")
    result = reply.finalize()
    assert calls["n"] >= 1
    assert result["failures"] >= 1
    assert result["text"].strip()                       # النص كمل عادي


def test_a_send_failure_is_counted_and_the_text_is_kept():
    def broken_send(_text):
        raise RuntimeError("مفيش شبكة")

    channel = FakeChannel()
    reply = live_reply.LiveReply(broken_send, channel.edit, min_chars=1)
    reply.feed("جملة عادية جدًا. ")
    result = reply.finalize()
    assert result["failures"] >= 1 and result["message_id"] == ""


def test_a_long_answer_stops_at_the_channel_limit():
    channel = FakeChannel()
    reply = live_reply.LiveReply(channel.send, channel.edit, min_chars=1, max_chars=60)
    reply.feed("جملة طويلة شوية عن الحد. " * 8)
    result = reply.finalize()
    assert all(len(text) <= 60 for text in channel.sent)
    assert all(len(text) <= 60 for _, text in channel.edits)
    assert result["text"]                       # النص الكامل محفوظ في النتيجة


def test_the_same_text_is_not_sent_twice():
    channel = FakeChannel()
    reply = live_reply.LiveReply(channel.send, channel.edit, min_chars=1)
    reply.feed("جملة واحدة واضحة.")
    reply.finalize()
    reply.finalize()
    assert len(channel.sent) == 1
    assert len(channel.edits) <= 1

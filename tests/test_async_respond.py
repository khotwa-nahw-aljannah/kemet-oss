"""الرد من غير ما يحجب الخادم: نسخة async لنفس المسار."""
from __future__ import annotations

import asyncio
import time

from kemet_ext import channel, entry, identity, webhook_guard


def test_respond_async_returns_the_same_answer():
    sync_answer = entry.respond("إزيك يا كيميت")
    async_answer = asyncio.run(entry.respond_async("إزيك يا كيميت"))
    assert async_answer.text == sync_answer.text
    assert async_answer.capability == sync_answer.capability


def test_a_slow_model_does_not_block_other_messages():
    started = []

    def slow(_prompt):
        started.append(time.monotonic())
        time.sleep(0.25)
        return "تم"

    async def main():
        await asyncio.gather(
            entry.respond_async("سؤال أول", model=slow),
            entry.respond_async("سؤال تاني", model=slow),
        )

    began = time.monotonic()
    asyncio.run(main())
    took = time.monotonic() - began
    assert len(started) == 2
    assert took < 0.45          # اتنفذوا مع بعض، مش واحد ورا التاني


def test_the_async_pipeline_answers_like_the_sync_one():
    pipe = channel.Pipeline(guard=webhook_guard.Guard(open_bot=True),
                            identity=identity.IdentityMap())
    msg = channel.Inbound("telegram", "555555", "u-async", "احسب 12 + 30 * 2")
    sync_out = pipe.handle(msg)
    async_out = asyncio.run(pipe.handle_async(channel.Inbound(
        "telegram", "555555", "u-async-2", "احسب 12 + 30 * 2")))
    assert async_out.text == sync_out.text
    assert async_out.sendable is True


def test_streaming_still_works_through_the_async_path():
    shown: list[str] = []

    def stream(prompt, on_delta):
        for piece in ("الجواب بسيط. ", "ومفيش فيه أي ادعاء."):
            on_delta(piece)
        return "الجواب بسيط. ومفيش فيه أي ادعاء."

    answer = asyncio.run(entry.respond_async("سؤال", stream=stream,
                                             on_delta=shown.append))
    assert shown and "الجواب بسيط" in answer.text

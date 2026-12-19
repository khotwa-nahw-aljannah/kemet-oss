"""The app chat path records its own stage timings, even when the turn fails."""

import asyncio
from types import SimpleNamespace

from app import timing
from app.brain.drafting import BrainService


def _service():
    service = BrainService.__new__(BrainService)
    service.session = SimpleNamespace()
    return service


def test_a_successful_app_turn_flushes_its_timings(monkeypatch):
    flushed = []

    async def fake_flush(session, turn_id):
        flushed.append((session, str(turn_id)))

    async def fake_turn(self, **kwargs):
        timing.add(kwargs["turn_id"], "model_ms", 1234.0)
        return {"status": "drafted"}

    monkeypatch.setattr(timing, "flush", fake_flush)
    monkeypatch.setattr(BrainService, "_answer_in_app_turn", fake_turn)
    service = _service()
    result = asyncio.run(service.answer_in_app(
        owner_id="o", conversation_id="c", inbound_text="س",
    ))
    assert result["status"] == "drafted"
    assert len(flushed) == 1 and flushed[0][1]


def test_a_failed_app_turn_still_flushes(monkeypatch):
    flushed = []

    async def fake_flush(session, turn_id):
        flushed.append(str(turn_id))

    async def fake_turn(self, **kwargs):
        raise RuntimeError("provider fell over")

    monkeypatch.setattr(timing, "flush", fake_flush)
    monkeypatch.setattr(BrainService, "_answer_in_app_turn", fake_turn)
    service = _service()
    try:
        asyncio.run(service.answer_in_app(
            owner_id="o", conversation_id="c", inbound_text="س",
        ))
    except RuntimeError:
        pass
    else:
        raise AssertionError("the error should still reach the caller")
    assert len(flushed) == 1

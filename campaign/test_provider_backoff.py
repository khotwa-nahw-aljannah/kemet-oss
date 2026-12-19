"""A provider that just refused is skipped for a while, not retried per turn."""

import time

from app import model_registry


def test_a_just_blocked_provider_leaves_the_chain(monkeypatch):
    monkeypatch.setenv("KEMET_GEMINI_KEY", "test-key")
    entry = next(e for e in model_registry.ENTRIES if e.key == "gemini")
    monkeypatch.setattr(model_registry, "ordered", lambda: [entry])
    entry.last_block_at = time.time()
    assert entry not in model_registry.usable()
    entry.last_block_at = time.time() - (model_registry.BLOCK_BACKOFF_SECONDS + 1)
    assert entry in model_registry.usable()


def test_a_refusal_is_recorded_with_its_status():
    entry = next(e for e in model_registry.ENTRIES if e.key == "gemini")
    before = entry.fail
    model_registry.record("gemini", False, 429)
    assert entry.fail == before + 1
    assert entry.last_block_at > 0

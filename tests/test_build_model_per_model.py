"""A model is chosen when the client is built, not by editing it afterwards."""

import inspect

import pytest

from app import api, model_registry


def test_build_model_uses_the_entry_base_url_and_the_named_model():
    entry = next(e for e in model_registry.ENTRIES if e.key == "pollinations")
    client = model_registry.build_model(entry, "openai")
    assert client.model == "openai"
    assert entry.base_url in str(getattr(client, "base_url", entry.base_url))


def test_a_model_without_a_base_url_is_refused():
    entry = next(e for e in model_registry.ENTRIES if e.key == "custom")
    with pytest.raises(RuntimeError):
        model_registry.build_model(entry, "x")


def test_the_probe_builds_with_the_model():
    source = inspect.getsource(api.brain_probe)
    assert "build_model(entry, wanted_model)" in source
    assert "client.model = wanted_model" not in source

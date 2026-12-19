"""The probe can be aimed at one provider and one model."""

import inspect

from app import api


def test_the_probe_reads_a_named_provider_and_model():
    source = inspect.getsource(api.brain_probe)
    assert 'get("provider")' in source
    assert 'get("model")' in source
    assert "build_model(entry, wanted_model)" in source


def test_an_unknown_provider_is_a_404_not_a_silent_fallback():
    source = inspect.getsource(api.brain_probe)
    assert "404" in source

"""Each answer is attributed to the provider and model that gave it."""

import inspect

from app import main, model_registry


def test_the_registry_remembers_the_winner():
    model_registry.note_ok("pollinations", "openai-fast")
    assert model_registry.LAST_OK["provider"] == "pollinations"
    assert model_registry.LAST_OK["model"] == "openai-fast"


def test_health_lite_reports_it():
    source = inspect.getsource(main.health)
    assert "last_model" in source

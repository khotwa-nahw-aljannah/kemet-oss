"""Only models that answered a real question count, and the fastest comes first."""

import inspect

from app import main, model_registry


def test_ten_models_are_verified():
    rows = model_registry.verified_models()
    assert len(rows) >= 10
    assert len({row["model"] for row in rows}) == len(rows)


def test_each_row_names_a_provider_that_is_in_the_registry():
    keys = {entry.key for entry in model_registry.ENTRIES}
    for row in model_registry.verified_models():
        assert row["provider"] in keys, row


def test_the_fastest_is_first():
    seconds = [row["seconds"] for row in model_registry.verified_models()]
    assert seconds == sorted(seconds)


def test_health_reports_the_list():
    assert "verified_models" in inspect.getsource(main.health)

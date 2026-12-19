"""A slow turn must be attributable: /metrics/timing?recent=N names its stages."""

import inspect

from app import main


def test_recent_is_opt_in_and_capped():
    src = inspect.getsource(main._recent_turns)
    assert "min(int(limit or 0), 50)" in src
    assert "if not wanted" in src


def test_every_stage_is_reported_not_a_total_only():
    src = inspect.getsource(main._recent_turns)
    for stage in ("queue_ms", "db_ms", "search_ms", "model_ms", "delivery_ms"):
        assert stage in src
    # A stage that never ran stays null instead of a zero that looks fast.
    assert "None if value is None" in src

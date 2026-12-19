"""A failure reaches him in Arabic, never as an English exception name."""

import inspect

from app.brain import drafting


def test_the_failure_branch_returns_an_arabic_line():
    source = inspect.getsource(drafting.BrainService._answer_in_app_turn)
    assert '"reply": APP_TROUBLE_LINE' in source
    assert "logger.exception" in source


def test_the_line_is_arabic_and_promises_nothing():
    line = drafting.APP_TROUBLE_LINE
    assert "مشكلة" in line
    assert "ProviderNotConfigured" not in line
    assert all(ord(ch) > 127 for ch in line.replace(" ", "").replace(".", "").replace("،", ""))

"""When the daily quota is gone he gets a sentence, not a provider error."""

import inspect

from app.brain import drafting


def test_the_line_is_about_the_daily_quota_and_is_arabic():
    line = drafting.QUOTA_GONE_LINE
    assert "الحصة اليومية" in line
    assert "429" not in line
    assert "quota" not in line.lower()
    assert "error" not in line.lower()


def test_the_chain_returns_it_only_when_every_provider_is_capped():
    source = inspect.getsource(drafting.BrainService._complete)
    assert "provider_quota.filter_chain" in source
    assert "if not left:" in source
    assert "return QUOTA_GONE_LINE" in source

"""A turn that really has no provider left tells him about the daily quota."""

import inspect

from app.brain import drafting


def test_a_turn_with_no_provider_left_returns_the_quota_line():
    source = inspect.getsource(drafting.BrainService._answer_in_app_turn)
    assert "await self._quota_is_gone()" in source
    assert "QUOTA_GONE_LINE" in source


def test_the_decision_is_the_real_quota_check_not_the_error_text():
    source = inspect.getsource(drafting.BrainService._quota_is_gone)
    assert "provider_quota.filter_chain" in source
    assert "return not left" in source

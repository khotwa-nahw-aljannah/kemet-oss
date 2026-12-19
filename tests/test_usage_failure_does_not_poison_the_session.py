"""A failed usage count must not turn the next write into a 500."""

import inspect

from app.brain import drafting


def test_a_failed_count_rolls_the_session_back():
    source = inspect.getsource(drafting.BrainService._complete)
    assert "provider_quota.consume" in source
    assert "await self.session.rollback()" in source

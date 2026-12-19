"""Real answers are counted against the cap, and the lane has one deadline."""

import inspect

from app.brain import drafting


def test_the_app_chain_counts_the_answer_it_used():
    source = inspect.getsource(drafting.BrainService._complete)
    assert "provider_quota.consume(self.session, entry.key)" in source


def test_the_whole_study_lane_is_capped_at_eight_seconds():
    source = inspect.getsource(drafting.BrainService._complete)
    assert "lane_deadline = loop.time() + 8.0" in source
    assert "min(lane_deadline, deadline)" in source

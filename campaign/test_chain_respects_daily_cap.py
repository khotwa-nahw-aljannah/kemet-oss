"""A provider that spent its daily cap is not in the chain."""

import inspect

from app.brain import drafting


def test_the_chain_is_built_after_the_daily_cap_filter():
    source = inspect.getsource(drafting.BrainService._complete)
    assert "provider_quota.filter_chain(" in source
    assert "chain = usable_now" in source
    # ولا مسار بيتبني من usable() من غير الفلتر
    assert "chain = model_registry.usable()" not in source

"""No single provider may eat half a minute of a turn."""

import inspect

from app.brain import drafting


def test_the_per_provider_ceiling_is_twelve_seconds():
    """السقف ١٢ ثانية، والنصيب بيتقسم على المزوّدين الباقيين مش نص الميزانية."""
    source = inspect.getsource(drafting.BrainService._complete)
    assert "_provider_timeout(" in source
    assert "remaining / 2" not in source
    assert "min(25.0" not in source


def test_the_share_never_exceeds_twelve_seconds():
    assert drafting._provider_timeout(600, 1) == 12.0
    assert drafting._provider_timeout(600, 50) == 12.0


def test_the_saved_settings_client_gets_four_seconds():
    source = inspect.getsource(drafting.BrainService._complete)
    assert "min(4.0, (deadline - loop.time()) / 6)" in source

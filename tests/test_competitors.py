"""The target set includes Claude and Grok, and nothing claims what nobody checked."""
import pytest

from kemet_ext.competitors import (DIMENSIONS, MINE, TARGETS, by_name, gaps,
                                   unverified_free, we_lead)


def test_the_named_targets_are_all_there():
    names = {t.name for t in TARGETS}
    assert {"ChatGPT", "Gemini", "Perplexity", "Claude", "Grok", "Muse", "Hermes"} <= names


def test_every_capability_is_a_known_dimension():
    for target in TARGETS:
        assert set(target.has) <= set(DIMENSIONS)


def test_every_target_carries_a_source_page():
    for target in TARGETS:
        assert target.source_url.startswith("https://")


def test_free_flags_are_true_false_or_unknown_never_a_guess():
    for target in TARGETS:
        assert target.free_api in (True, False, None)
        assert target.free_product in (True, False, None)


def test_claude_has_no_free_api_but_a_free_product():
    claude = by_name("claude")
    assert claude.free_api is False and claude.free_product is True


def test_grok_free_api_is_not_claimed_either_way():
    assert by_name("Grok").free_api is None


def test_gaps_lists_what_we_do_not_have():
    missing = gaps(ours=("chat",))
    assert "code" in missing["ChatGPT"]
    assert "live_web" in missing["Perplexity"]


def test_we_lead_on_the_things_nobody_else_has():
    lead = we_lead()
    assert "egyptian_curriculum" in lead and "memory_across_channels" in lead


def test_an_unknown_name_is_an_error():
    with pytest.raises(KeyError):
        by_name("Siri")


def test_unverified_free_names_the_ones_nobody_checked():
    # Muse اتفحص النهاردة (الـAPI بفلوس، صفحة dev.meta.ai)، فمش «غير متحقق».
    assert "Grok" in unverified_free()
    assert "Muse" not in unverified_free()


def test_partial_work_is_named_not_hidden():
    from kemet_ext import competitors as c

    notes = c.partial()
    assert "live_web" in notes
    assert "مش" in notes["live_web"]


def test_a_partial_does_not_close_the_gap():
    from kemet_ext import competitors as c

    remaining = c.open_gaps()
    # الصوت انقسم: عندنا دخل صوتي، وناقصنا النطق. الفجوة الباقية اسمها
    # voice_out وبتفضل ظاهرة.
    assert any("voice_out" in items for items in remaining.values())


def test_a_partial_dimension_is_never_a_lead():
    from kemet_ext import competitors as c

    assert "live_web" in c.partial()
    assert "live_web" not in c.we_lead()

import pytest

from kemet_ext.personality import DIMENSIONS, Character, Identity, Mood


def identity(**kw):
    base = dict(name="كيميت", voice=("مصري", "مباشر"), boundaries=("مش بفتي",), max_tier="routine")
    base.update(kw)
    return Identity(**base)


def test_mood_starts_at_its_baseline():
    m = Mood(baseline=0.5)
    assert all(v == 0.5 for v in m.values.values())


def test_a_nudge_moves_one_dimension_only():
    m = Mood()
    after = m.nudge(warmth=0.2)
    assert after["warmth"] == pytest.approx(0.7)
    assert after["focus"] == 0.5


def test_mood_is_clamped_to_zero_and_one():
    m = Mood()
    assert m.nudge(energy=5)["energy"] == 1.0
    assert m.nudge(energy=-9)["energy"] == 0.0


def test_mood_decays_back_toward_the_baseline():
    m = Mood(baseline=0.5)
    m.nudge(focus=0.4)
    after = m.tick()
    assert 0.5 < after["focus"] < 0.9
    for _ in range(40):
        m.tick()
    assert m.values["focus"] == pytest.approx(0.5, abs=0.01)


def test_an_unknown_dimension_is_refused():
    with pytest.raises(ValueError):
        Mood().nudge(anger=1)


def test_negative_ticks_are_refused():
    with pytest.raises(ValueError):
        Mood().tick(-1)


def test_the_label_follows_the_dimensions():
    m = Mood()
    m.nudge(focus=0.4)
    assert m.label() == "مركّز"


def test_react_returns_a_label_and_an_expression_tag():
    c = Character(identity())
    out = c.react(sentiment="praise")
    assert out["label"] and out["expression"].startswith("mood:")


def test_an_unknown_sentiment_is_refused():
    with pytest.raises(ValueError):
        Character(identity()).react(sentiment="meh")


def test_the_mood_cannot_widen_permission():
    c = Character(identity(max_tier="read"))
    c.react(sentiment="praise")
    c.react(sentiment="urgent")
    assert c.allow("read") is True
    assert c.allow("routine") is False
    assert c.allow("sensitive") is False


def test_an_unknown_tier_is_refused():
    with pytest.raises(ValueError):
        identity(max_tier="godmode")


def test_identity_is_frozen():
    i = identity()
    with pytest.raises(Exception):
        i.name = "غير كيميت"


def test_every_dimension_has_a_baseline_value():
    assert set(Mood().values) == set(DIMENSIONS)

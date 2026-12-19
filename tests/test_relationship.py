from kemet_ext.relationship import Relationship, State


def at(hours):
    from datetime import datetime, timedelta, timezone
    base = datetime(2026, 12, 13, 0, 0, tzinfo=timezone.utc)
    return (base + timedelta(hours=hours)).isoformat(timespec="seconds")


def test_a_kind_moment_raises_valence_and_lowers_tension():
    r = Relationship()
    before = r.state
    after = r.apply("لطيف", source_message_id="m1")
    assert after.valence > before.valence and after.tension < before.tension


def test_a_fight_raises_tension_and_lowers_valence():
    r = Relationship()
    after = r.apply("خناق", source_message_id="m1")
    assert after.tension > 0.1 and after.valence < 0.6


def test_an_apology_brings_tension_down_after_a_fight():
    r = Relationship()
    r.apply("خناق", source_message_id="m1")
    high = r.state.tension
    after = r.apply("اعتذار", source_message_id="m2")
    assert after.tension < high


def test_mood_drifts_back_to_baseline_but_closeness_stays():
    r = Relationship(half_life_hours=6)
    r.apply("لطيف", source_message_id="m1", now=at(0))
    warm = r.state.valence
    r.drift(now=at(24))
    assert abs(r.state.valence - r.baseline.valence) < abs(warm - r.baseline.valence)
    assert r.state.closeness > r.baseline.closeness


def test_a_mood_swing_never_moves_trust():
    r = Relationship()
    for kind, mid in [("لطيف", "m1"), ("مساعدة", "m2"), ("خناق", "m3")]:
        r.apply(kind, source_message_id=mid)
    assert r.state.trust == r.baseline.trust


def test_every_change_must_name_its_message():
    import pytest
    with pytest.raises(ValueError):
        Relationship().apply("لطيف", source_message_id="")


def test_an_unknown_kind_is_refused():
    import pytest
    with pytest.raises(ValueError):
        Relationship().apply("مزاج عشوائي", source_message_id="m1")


def test_the_same_message_does_not_add_two_milestones():
    r = Relationship()
    r.apply("لطيف", source_message_id="m1")
    r.apply("لطيف", source_message_id="m1")
    assert len(r.history()) == 1


def test_the_history_keeps_the_order():
    r = Relationship()
    for i, kind in enumerate(["لطيف", "خناق", "اعتذار"], start=1):
        r.apply(kind, source_message_id=f"m{i}")
    assert [k for k, _ in r.history()] == ["لطيف", "خناق", "اعتذار"]


def test_dimensions_never_leave_zero_to_one():
    r = Relationship()
    for i in range(30):
        r.apply("خناق", source_message_id=f"m{i}")
    assert 0.0 <= r.state.valence <= 1.0 and 0.0 <= r.state.tension <= 1.0


def test_a_custom_baseline_is_respected():
    r = Relationship(baseline=State(valence=0.4, closeness=0.1))
    assert r.state.valence == 0.4 and r.state.closeness == 0.1

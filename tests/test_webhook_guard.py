import pytest

from kemet_ext.webhook_guard import Guard


def guard(**kw):
    return Guard(allowed_ids=("p1",), **kw)


def test_a_personal_bot_refuses_to_start_without_an_allowlist():
    with pytest.raises(ValueError):
        Guard()


def test_an_allowed_person_gets_through_once():
    g = guard()
    assert g.accept("u1", "p1").allowed
    assert g.accept("u2", "p1").allowed


def test_the_same_update_id_twice_is_a_duplicate():
    g = guard()
    g.accept("u1", "p1")
    assert g.accept("u1", "p1").reason == "duplicate"


def test_a_stranger_is_refused_by_default():
    assert guard().accept("u9", "stranger").reason == "not_allowed"


def test_an_open_bot_lets_a_stranger_in_when_asked_explicitly():
    assert Guard(open_bot=True).accept("u9", "stranger").allowed


def test_the_per_person_cap_stops_one_bored_person():
    g = guard(per_person_daily=2)
    assert g.accept("u1", "p1").allowed and g.accept("u2", "p1").allowed
    assert g.accept("u3", "p1").reason == "person_limit"


def test_the_total_cap_stops_everyone():
    g = Guard(allowed_ids=("p1", "p2"), total_daily=1)
    assert g.accept("u1", "p1").allowed
    assert g.accept("u2", "p2").reason == "total_limit"


def test_the_kill_switch_stops_the_spending():
    g = guard()
    g.kill()
    assert g.accept("u1", "p1").reason == "killed"
    g.revive()
    assert g.accept("u1", "p1").allowed


def test_a_new_day_resets_the_counters_but_remembers_seen_ids():
    g = guard(per_person_daily=1)
    g.accept("u1", "p1")
    g.new_day()
    assert g.accept("u2", "p1").allowed
    assert g.accept("u1", "p1").reason == "duplicate"


def test_an_update_without_an_id_is_refused():
    assert guard().accept("", "p1").reason == "no_update_id"

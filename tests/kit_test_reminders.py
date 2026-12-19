"""Repeating reminders: one fire per slot, and never inside the quiet hours."""
from datetime import datetime, timedelta, timezone

import pytest

from kemet_ext.reminders import (Reminder, ReminderError, defer_past_quiet, due,
                                 fire, in_quiet_hours, next_slot, start)

NOW = datetime(2026, 12, 13, 10, 0, tzinfo=timezone.utc)  # Sunday


def daily(hour=7, minute=0, **kw):
    return Reminder(id="r1", text="راجع الفيزياء", kind="daily", hour=hour, minute=minute, **kw)


def test_a_daily_reminder_points_at_tomorrow_once_today_passed():
    assert next_slot(daily(7), NOW) == datetime(2026, 12, 14, 7, 0, tzinfo=timezone.utc)


def test_a_daily_reminder_later_today_points_at_today():
    assert next_slot(daily(20), NOW) == datetime(2026, 12, 13, 20, 0, tzinfo=timezone.utc)


def test_a_weekly_reminder_points_at_its_weekday():
    r = Reminder(id="r2", text="مراجعة", kind="weekly", hour=9, weekday=3)  # Thursday
    assert next_slot(r, NOW) == datetime(2026, 12, 17, 9, 0, tzinfo=timezone.utc)


def test_a_weekly_reminder_that_is_today_but_passed_moves_a_week():
    r = Reminder(id="r3", text="مراجعة", kind="weekly", hour=9, weekday=6)  # Sunday
    assert next_slot(r, NOW) == datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc)


def test_a_switched_off_reminder_never_fires():
    assert next_slot(daily(enabled=False), NOW) is None


def test_the_same_slot_does_not_fire_twice():
    r = daily(7)
    start(r, NOW)
    at = datetime(2026, 12, 14, 7, 0, tzinfo=timezone.utc)
    assert fire(r, at) is not None
    assert fire(r, at + timedelta(minutes=1)) is None


def test_the_next_day_fires_again():
    r = daily(7)
    start(r, NOW)
    fire(r, datetime(2026, 12, 14, 7, 0, tzinfo=timezone.utc))
    assert fire(r, datetime(2026, 12, 15, 7, 0, tzinfo=timezone.utc)) is not None


def test_a_new_reminder_does_not_catch_up_a_slot_from_before_it_existed():
    r = daily(7)
    start(r, NOW)
    assert due(r, datetime(2026, 12, 14, 6, 59, tzinfo=timezone.utc)) is False
    assert due(r, datetime(2026, 12, 14, 7, 0, tzinfo=timezone.utc)) is True


def test_quiet_hours_cover_the_night():
    assert in_quiet_hours(datetime(2026, 12, 14, 23, 30, tzinfo=timezone.utc))
    assert in_quiet_hours(datetime(2026, 12, 14, 3, 0, tzinfo=timezone.utc))
    assert not in_quiet_hours(datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc))


def test_a_quiet_slot_waits_for_the_morning():
    slot = datetime(2026, 12, 14, 2, 0, tzinfo=timezone.utc)
    assert defer_past_quiet(slot) == datetime(2026, 12, 14, 6, 0, tzinfo=timezone.utc)


def test_a_daytime_slot_is_left_alone():
    slot = datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc)
    assert defer_past_quiet(slot) == slot


def test_a_bad_rule_is_refused():
    with pytest.raises(ReminderError):
        Reminder(id="x", text="", kind="daily", hour=7)
    with pytest.raises(ReminderError):
        Reminder(id="x", text="كلام", kind="weekly", hour=7)
    with pytest.raises(ReminderError):
        Reminder(id="x", text="كلام", kind="daily", hour=25)

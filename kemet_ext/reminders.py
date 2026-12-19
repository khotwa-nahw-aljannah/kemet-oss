"""Repeating reminders: when is the next one, and never twice for the same slot.

A reminder is a rule (daily at 07:00, or every Sunday at 09:00) plus the last
slot it fired for. The next occurrence is computed from a clock passed in, so
the same rule gives the same answer in a test and in a message. Nothing here
sleeps, sends, or reads the wall clock on its own.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

KINDS = ("daily", "weekly")
QUIET_START = 23          # 23:00
QUIET_END = 6             # 06:00


class ReminderError(ValueError):
    pass


@dataclass
class Reminder:
    id: str
    text: str
    kind: str
    hour: int
    minute: int = 0
    weekday: int | None = None          # 0 = Monday, for weekly
    last_slot: datetime | None = None
    enabled: bool = True

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ReminderError(f"نوع مش معروف: {self.kind}")
        if not (0 <= self.hour <= 23 and 0 <= self.minute <= 59):
            raise ReminderError("وقت غلط")
        if self.kind == "weekly" and self.weekday not in range(7):
            raise ReminderError("weekly محتاج يوم في الأسبوع")
        if not (self.text or "").strip():
            raise ReminderError("تذكير من غير كلام")


def _slot_on(day: datetime, hour: int, minute: int) -> datetime:
    return day.replace(hour=hour, minute=minute, second=0, microsecond=0)


def next_slot(reminder: Reminder, now: datetime) -> datetime | None:
    """The next moment this reminder is due, or None when it is switched off."""
    if not reminder.enabled:
        return None
    if reminder.kind == "daily":
        candidate = _slot_on(now, reminder.hour, reminder.minute)
        if candidate <= now:
            candidate += timedelta(days=1)
        return candidate
    ahead = (int(reminder.weekday) - now.weekday()) % 7
    candidate = _slot_on(now + timedelta(days=ahead), reminder.hour, reminder.minute)
    if candidate <= now:
        candidate += timedelta(days=7)
    return candidate


def current_slot(reminder: Reminder, now: datetime) -> datetime | None:
    """The most recent slot at or before now — the one a firing would be for."""
    if not reminder.enabled:
        return None
    if reminder.kind == "daily":
        candidate = _slot_on(now, reminder.hour, reminder.minute)
        return candidate if candidate <= now else candidate - timedelta(days=1)
    ahead = (now.weekday() - int(reminder.weekday)) % 7
    candidate = _slot_on(now - timedelta(days=ahead), reminder.hour, reminder.minute)
    return candidate if candidate <= now else candidate - timedelta(days=7)


def start(reminder: Reminder, now: datetime) -> None:
    """A new reminder starts now: slots before this moment are already handled."""
    reminder.last_slot = current_slot(reminder, now)


def due(reminder: Reminder, now: datetime) -> bool:
    """Is a slot owed right now, and has that exact slot not fired already?"""
    slot = current_slot(reminder, now)
    if slot is None:
        return False
    return reminder.last_slot is None or reminder.last_slot < slot


def fire(reminder: Reminder, now: datetime) -> datetime | None:
    """Mark the owed slot as used. Returns the slot, or None when nothing is owed."""
    if not due(reminder, now):
        return None
    slot = current_slot(reminder, now)
    reminder.last_slot = slot
    return slot


def in_quiet_hours(moment: datetime) -> bool:
    """Study-time quiet: no reminders between 23:00 and 06:00."""
    return moment.hour >= QUIET_START or moment.hour < QUIET_END


def defer_past_quiet(slot: datetime) -> datetime:
    """A slot inside the quiet window waits until the morning instead of waking him."""
    if not in_quiet_hours(slot):
        return slot
    morning = slot.replace(hour=QUIET_END, minute=0, second=0, microsecond=0)
    return morning if morning > slot else morning + timedelta(days=1)


class RememberedReminders:
    """التذكيرات بتفتكر آخر ميعاد اتقال، فإعادة التشغيل مش بتكرّره."""

    def __init__(self, store) -> None:
        self.store = store

    def load(self, person: str, reminder: Reminder) -> Reminder:
        saved = self.store.get(person, f"reminder:{reminder.id}", None)
        if saved:
            reminder.last_slot = _parse(saved)
        return reminder

    def fire(self, person: str, reminder: Reminder, now: datetime):
        slot = fire(reminder, now)
        if slot is not None:
            self.store.set(person, f"reminder:{reminder.id}", slot.isoformat())
        return slot


def _parse(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None

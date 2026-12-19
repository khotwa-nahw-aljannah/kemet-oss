"""Read a reminder out of what he typed, in Egyptian Arabic.

"فكرني بعد ساعة أذاكر" is a reminder, not a conversation. This module turns
such a message into a spec the reminders repository already understands:
the words to say, when to say them, and how often to repeat.

Nothing here sends anything and nothing here guesses silently: a message
that does not clearly ask for a reminder returns None, and a time that
cannot be understood raises ReminderIntentError so the reply can ask again
instead of scheduling the wrong thing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta

DEFAULT_HOUR_LOCAL = 9

TRIGGERS = (
    "فكرني",
    "فكّرني",
    "فكرنى",
    "ذكرني",
    "ذكّرني",
    "ذكرنى",
    "افتكرني",
    "نبهني",
    "نبّهني",
)

_WORD_NUMBERS = {
    "نص": 0.5,
    "نصف": 0.5,
    "ساعة": 60,
    "ساعه": 60,
    "ساعتين": 120,
    "ساعتان": 120,
    "دقيقة": 1,
    "دقيقه": 1,
    "دقيقتين": 2,
    "دقيقتان": 2,
    "ربع": 15,
    "تلت": 20,
    "يوم": 1440,
    "يومين": 2880,
    "أسبوع": 10080,
    "اسبوع": 10080,
}

_UNIT_MINUTES = {
    "دقيقة": 1,
    "دقيقه": 1,
    "دقايق": 1,
    "دقائق": 1,
    "دق": 1,
    "ساعة": 60,
    "ساعه": 60,
    "ساعات": 60,
    "ساعتين": 120,
    "يوم": 1440,
    "أيام": 1440,
    "ايام": 1440,
    "يومين": 2880,
    "أسبوع": 10080,
    "اسبوع": 10080,
    "أسابيع": 10080,
    "اسابيع": 10080,
}

_ARABIC_INDIC = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


class ReminderIntentError(ValueError):
    """He asked for a reminder but the time could not be read."""


@dataclass(frozen=True)
class ReminderIntent:
    message: str
    anchor_local: datetime
    recurrence_kind: str
    interval_minutes: int | None = None


def _normalise(text: str) -> str:
    return (text or "").translate(_ARABIC_INDIC).strip()


def is_reminder_request(text: str) -> bool:
    lowered = _normalise(text)
    return any(trigger in lowered for trigger in TRIGGERS)


def _strip_trigger(text: str) -> str:
    """Remove the asking phrase, longest first so "اذكرني" keeps no stray ا."""
    for trigger in sorted(TRIGGERS, key=len, reverse=True):
        pattern = r"(?:^|\s)" + re.escape(trigger) + r"(?=\s|$|[،,.!؟?])"
        if re.search(pattern, text):
            return re.sub(pattern, " ", text, count=1).strip()
    return text.strip()


_AMOUNT = r"(?:\d+|نص|نصف|ربع|تلت|ساعة|ساعه|ساعتين|ساعتان|دقيقة|دقيقه|دقيقتين|دقيقتان|يوم|يومين|أسبوع|اسبوع)"
_UNIT = r"(?:دقيقة|دقيقه|دقايق|دقائق|ساعة|ساعه|ساعات|يوم|أيام|ايام|أسبوع|اسبوع|أسابيع|اسابيع)"


def _relative_minutes(text: str) -> int | None:
    """'بعد ساعة', 'بعد نص ساعة', 'بعد 20 دقيقة', 'بعد ساعتين'."""
    match = re.search(r"بعد\s+(" + _AMOUNT + r")(?:\s+(" + _UNIT + r"))?", text)
    if not match:
        return None
    first, second = match.group(1), (match.group(2) or "")

    digits = re.fullmatch(r"(\d+)", first)
    if digits:
        amount = int(digits.group(1))
        unit = _UNIT_MINUTES.get(second, 60)
        return amount * unit

    if first in ("نص", "نصف") and second in _UNIT_MINUTES:
        return int(_UNIT_MINUTES[second] * 0.5)
    if first in ("ربع", "تلت") and second in _UNIT_MINUTES:
        fraction = 0.25 if first == "ربع" else 1 / 3
        return max(1, int(_UNIT_MINUTES[second] * fraction))
    if first in _UNIT_MINUTES:
        return _UNIT_MINUTES[first]
    return None


def _clock_hour(text: str) -> int | None:
    """'الساعة 7', 'الساعة ٧', 'الساعة 7:30', 'الساعة 6 الصبح'."""
    match = re.search(r"(?:الساعة|الساعه)\s*(\d{1,2})(?::(\d{2}))?", text)
    if not match:
        return None
    hour = int(match.group(1))
    if hour > 23:
        raise ReminderIntentError(f"hour out of range: {hour}")
    if any(word in text for word in ("العصر", "الظهر", "بعد الضهر")):
        if hour < 12:
            hour += 12
    elif any(word in text for word in ("بالليل", "الليل", "المغرب", "العشا", "العشاء")):
        if hour < 12:
            hour += 12
    elif any(word in text for word in ("الصبح", "الفجر", "بدرى", "بدري")):
        if hour == 12:
            hour = 0
    return hour


def _day_offset(text: str) -> int:
    if "بكرة" in text or "بكره" in text or "غدا" in text or "غداً" in text:
        return 1
    return 0


def parse_reminder(text: str, *, now: datetime) -> ReminderIntent | None:
    """The reminder he asked for, or None when this is not one.

    `now` is his local wall-clock time (Africa/Cairo), so the arithmetic
    matches the clock on his wall.
    """
    raw = _normalise(text)
    if not is_reminder_request(raw):
        return None

    body = _strip_trigger(raw)
    body = re.sub(r"^(?:إن شاء الله|ان شاء الله|لو سمحت|بليز)\s*", "", body).strip()
    body = re.sub(r"^ب\s+", "", body).strip()
    if not body:
        raise ReminderIntentError("empty reminder body")

    interval = _relative_minutes(body)
    if interval is None and _EVERY.search(body):
        # "كل 3 ساعات" repeats on a fixed gap from now.
        every = re.search(r"كل\s+(\d+)\s*(" + _UNIT + r")", body)
        if every:
            interval = int(every.group(1)) * _UNIT_MINUTES[every.group(2)]
    hour = _clock_hour(body)
    offset_days = _day_offset(body)

    if interval is not None:
        anchor = now + timedelta(minutes=interval)
        kind = "interval" if _EVERY.search(body) else "once"
        minutes = interval if kind == "interval" else None
        return ReminderIntent(
            message=_clean_message(body),
            anchor_local=anchor.replace(second=0, microsecond=0),
            recurrence_kind=kind,
            interval_minutes=minutes,
        )

    if hour is not None:
        anchor = now.replace(hour=hour, minute=0, second=0, microsecond=0)
        anchor = anchor + timedelta(days=offset_days)
        if anchor <= now:
            anchor = anchor + timedelta(days=1)
        kind = "daily" if _EVERY_DAY.search(body) else "once"
        return ReminderIntent(
            message=_clean_message(body),
            anchor_local=anchor,
            recurrence_kind=kind,
        )

    raise ReminderIntentError("no time in the reminder")


_EVERY = re.compile(r"(?:^|\s)كل(?:\s|$)")
_EVERY_DAY = re.compile(r"(?:^|\s)كل\s+(?:يوم|يومين|أسبوع|اسبوع)(?:\s|$)")

_TIME_WORDS = re.compile(
    r"(?:بعد\s+" + _AMOUNT + r"(?:\s+" + _UNIT + r")?|"
    r"(?:الساعة|الساعه)\s*\d{1,2}(?::\d{2})?|"
    r"بكرة|بكره|النهاردة|النهارده|كل يوم|كل أسبوع|كل اسبوع|"
    r"الصبح|بالليل|العصر|الظهر|المغرب|إن شاء الله|ان شاء الله)"
)


def _clean_message(body: str) -> str:
    """The words to say back, without the scheduling phrase."""
    cleaned = _TIME_WORDS.sub(" ", body)
    cleaned = re.sub(r"\b(?:إن|ان)\s+شاء\s+الله\b", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ،,.!؟?")
    return cleaned or "افتكر اللي قلتلي عليه"

"""Turning a sentence into a task, and a task list into a sentence.

Deterministic on purpose: the words decide, not a model. Two rules keep it
honest. A time that was not said is not invented: the parser returns a hint and
nothing else, and `resolve_due` needs a clock passed in, so the same sentence
gives the same answer in a test and in a message.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta

CREATE_MARKERS = ("فكرني", "افتكرني", "ذكرني", "ضيف مهمة", "ضيفلي مهمة",
                  "سجل مهمة", "سجلي مهمة", "عايز مهمة", "اعمل مهمة", "اعملي مهمة",
                  "ضيف تاسك", "اعمل تاسك", "احفظلي", "احفظ لي", "سجللي")
RECUR_DAILY = ("كل يوم", "يوميًا", "يوميا", "كل صباح")
RECUR_WEEKLY = ("كل أسبوع", "كل اسبوع", "أسبوعيًا", "اسبوعيا")
STATUS_MARKERS = ("ايه اللي ورايا", "إيه اللي ورايا", "قائمة المهام", "المهام",
                  "مهامي", "ايه اللي فاضل", "إيه اللي فاضل")
HIGH = ("مهم", "ضروري", "لازم")
LOW = ("لما أفضى", "لو فاضي", "وقت فاضي")

WEEKDAYS = {
    "السبت": 5, "الأحد": 6, "الاحد": 6, "الاثنين": 0, "الاتنين": 0,
    "الثلاثاء": 1, "التلات": 1, "الأربعاء": 2, "الاربع": 2,
    "الخميس": 3, "الجمعة": 4,
}
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_DURATION = re.compile(r"بعد\s+(\d+)\s*(دقيقة|دقايق|دقائق|ساعة|ساعات|ساعتين|يوم|أيام)")
_CLOCK = re.compile(r"الساعة\s+(\d{1,2})(?::(\d{2}))?\s*(ص|م|صباحا|صباحاً|مساء|مساءً)?")


@dataclass(frozen=True)
class Intent:
    kind: str                  # create | recurring | status | none
    title: str = ""
    due_hint: str = ""
    priority: str = "normal"
    recur: str = ""            # daily | weekly
    weekday: int | None = None


def _clean(text: str) -> str:
    return (text or "").translate(_DIGITS).strip()


def parse(text: str) -> Intent:
    body = _clean(text)
    lowered = body.lower()
    if any(m in lowered for m in STATUS_MARKERS):
        return Intent("status")
    marker = next((m for m in CREATE_MARKERS if m in lowered), "")
    if not marker:
        return Intent("none")
    rest = lowered.split(marker, 1)[1].strip()
    due = _due_hint(rest)
    recur = ""
    weekday = None
    if any(word in rest for word in RECUR_DAILY):
        recur = "daily"
    elif any(word in rest for word in RECUR_WEEKLY):
        recur = "weekly"
        weekday = next((idx for name, idx in WEEKDAYS.items() if name in rest), None)
        if weekday is None:
            return Intent("create", title=_title(rest), due_hint=due,
                          priority="normal")
    priority = "high" if any(w in rest for w in HIGH) else (
        "low" if any(w in rest for w in LOW) else "normal")
    title = _title(rest)
    kind = "recurring" if recur else "create"
    return Intent(kind, title=title, due_hint=due, priority=priority,
                  recur=recur, weekday=weekday)


def _due_hint(text: str) -> str:
    if "بكرة" in text:
        return "بكرة"
    if "النهاردة" in text or "اليوم" in text:
        return "النهاردة"
    for name in WEEKDAYS:
        if name in text:
            return name
    found = _DURATION.search(text)
    if found:
        return found.group(0).strip()
    found = _CLOCK.search(text)
    if found:
        return found.group(0).strip()
    return ""


def _title(text: str) -> str:
    title = text
    for filler in ("إن ", "اني ", "إني ", "أنا ", "على ", "بـ "):
        if title.startswith(filler):
            title = title[len(filler):]
    title = _DURATION.sub(" ", title)
    title = _CLOCK.sub(" ", title)
    for word in ("بكرة", "النهاردة", "اليوم", *WEEKDAYS, *HIGH, *LOW,
                 *RECUR_DAILY, *RECUR_WEEKLY):
        title = title.replace(word, " ")
    return " ".join(title.split()).strip(" ،.")


def resolve_due(hint: str, now: datetime) -> datetime | None:
    """The one place a hint becomes a moment. No hint, no moment."""
    hint = _clean(hint)
    if not hint:
        return None
    if hint == "بكرة":
        return (now + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
    if hint == "النهاردة":
        today = now.replace(hour=20, minute=0, second=0, microsecond=0)
        return today if today > now else now + timedelta(hours=1)
    for name, index in WEEKDAYS.items():
        if hint == name:
            ahead = (index - now.weekday()) % 7 or 7
            return (now + timedelta(days=ahead)).replace(hour=9, minute=0, second=0, microsecond=0)
    found = _DURATION.search(hint)
    if found:
        count = int(found.group(1))
        unit = found.group(2)
        if unit == "ساعتين":
            return now + timedelta(hours=2)
        if unit.startswith("ساع"):
            return now + timedelta(hours=count)
        if unit.startswith("يوم") or unit.startswith("أيام"):
            return now + timedelta(days=count)
        return now + timedelta(minutes=count)
    found = _CLOCK.search(hint)
    if found:
        hour = int(found.group(1))
        minute = int(found.group(2) or 0)
        suffix = found.group(3) or ""
        if suffix in ("م", "مساء", "مساءً") and hour < 12:
            hour += 12
        if suffix in ("ص", "صباحا", "صباحاً") and hour == 12:
            hour = 0
        when = now.replace(hour=hour % 24, minute=minute, second=0, microsecond=0)
        return when if when > now else when + timedelta(days=1)
    return None


def status_line(tasks: list[tuple[str, str]]) -> str:
    """One short line for a status question, from (title, status) pairs."""
    if not tasks:
        return "مفيش مهام مسجلة."
    open_tasks = [t for t, s in tasks if s in ("new", "active", "blocked")]
    if not open_tasks:
        return "كل المهام خلصت."
    if len(open_tasks) == 1:
        return f"فاضل حاجة واحدة: {open_tasks[0]}"
    return f"فاضل {len(open_tasks)}: " + "، ".join(open_tasks[:3])

"""A study plan that fits the days left, with reviews spaced on purpose.

Deterministic: same topics, same exam date, same plan. The plan never asks for
more minutes than the day allows, never schedules the same topic twice on one
day, and puts a short review after 1, 3 and 7 days so the topic comes back
before it is forgotten.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

REVIEW_DAYS = (1, 3, 7)


@dataclass(frozen=True)
class Session:
    day: date
    items: tuple[str, ...]
    minutes: int
    kind: str            # new | review


def _days_between(start: date, exam: date) -> list[date]:
    days: list[date] = []
    cursor = start
    while cursor < exam:
        days.append(cursor)
        cursor += timedelta(days=1)
    return days


def build(topics: list[str], *, start: date, exam: date,
          daily_minutes: int = 60, per_topic_minutes: int = 20) -> list[Session]:
    """Fill the days before the exam, then add the reviews that still fit."""
    clean = [t.strip() for t in topics if (t or "").strip()]
    if not clean or exam <= start or daily_minutes <= 0 or per_topic_minutes <= 0:
        return []

    per_day = max(1, daily_minutes // per_topic_minutes)
    days = _days_between(start, exam)
    if not days:
        return []

    sessions: list[Session] = []
    queue = list(dict.fromkeys(clean))
    index = 0
    for day in days:
        items: list[str] = []
        minutes = 0
        while index < len(queue) and len(items) < per_day:
            items.append(queue[index])
            index += 1
            minutes += per_topic_minutes
        if items:
            sessions.append(Session(day, tuple(items), minutes, "new"))
        if index >= len(queue):
            break

    # Reviews land after 1, 3 and 7 days, only on days that exist before the exam.
    taken: dict[date, set[str]] = {s.day: set(s.items) for s in sessions}
    for session in list(sessions):
        if session.kind != "new":
            continue
        for gap in REVIEW_DAYS:
            day = session.day + timedelta(days=gap)
            if day >= exam:
                continue
            seen = taken.setdefault(day, set())
            fresh = tuple(t for t in session.items if t not in seen)
            if not fresh:
                continue
            seen.update(fresh)
            sessions.append(Session(day, fresh, min(daily_minutes, len(fresh) * 5), "review"))

    sessions.sort(key=lambda s: (s.day, 0 if s.kind == "new" else 1))
    return sessions


def summary(sessions: list[Session]) -> str:
    """Two lines for the chat: how many days, and what is first."""
    if not sessions:
        return "مفيش خطة — محتاج مواضيع وميعاد امتحان بعد النهاردة."
    days = len({s.day for s in sessions})
    first = sessions[0]
    return (f"{days} يوم مذاكرة، أولها {first.day.isoformat()}: "
            + "، ".join(first.items))

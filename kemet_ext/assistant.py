"""One message in, one short answer out — tasks and status, no model.

This is the smallest complete loop: read the sentence, decide what it asks for,
do it against the store, and say only what actually happened. A created task is
confirmed with its real due time; a status question lists what is left; anything
else returns "" so the caller knows to fall back to the model.
"""
from __future__ import annotations

from datetime import datetime, timezone

from .design_intent import handle as handle_design, is_design_request
from .reminders import Reminder, ReminderError, defer_past_quiet, next_slot
from .task_intent import parse, resolve_due, status_line
from .tasks import TaskError, TaskStore

OPEN = ("new", "active", "blocked")


def _when(due: datetime | None) -> str:
    if due is None:
        return ""
    return due.strftime("%Y-%m-%d %H:%M")


def _create_reminder(intent, moment: datetime) -> str:
    if not intent.title:
        return "قولّي أفكرك بإيه."
    slot = intent.due_hint
    hour, minute = 9, 0
    if slot.startswith("الساعة"):
        digits = [int(ch) for ch in slot if ch.isdigit()]
        if digits:
            hour = digits[0]
            minute = digits[1] if len(digits) > 1 else 0
            if "م" in slot or "مساء" in slot:
                hour = hour + 12 if hour < 12 else hour
    try:
        reminder = Reminder(
            id="r-" + str(abs(hash(intent.title)) % 10**8),
            text=intent.title,
            kind=intent.recur,
            hour=hour % 24,
            minute=minute % 60,
            weekday=intent.weekday,
        )
    except ReminderError as exc:
        return f"معملهاش: {exc}"
    when = next_slot(reminder, moment)
    if when is None:
        return "التذكير مش متسجّل."
    when = defer_past_quiet(when)
    every = "كل يوم" if intent.recur == "daily" else "كل أسبوع"
    return f"تمام، {every} — أول مرة {when.strftime('%Y-%m-%d %H:%M')}"


def handle(text: str, store: TaskStore, *, now: datetime | None = None) -> str:
    """Answer a task-shaped message. Empty string means: not my job."""
    moment = now or datetime.now(timezone.utc)

    if is_design_request(text):
        return handle_design(text).caption

    intent = parse(text)

    if intent.kind == "status":
        rows = [(t.title, t.status) for t in store.list()]
        return status_line(rows)

    if intent.kind == "recurring":
        return _create_reminder(intent, moment)

    if intent.kind != "create":
        return ""

    if not intent.title:
        return "قولّي المهمة نفسها أعملها إيه."

    due = resolve_due(intent.due_hint, moment)
    try:
        task = store.create(intent.title, priority=intent.priority, due=_when(due) or None)
    except TaskError as exc:
        return f"معملتهاش: {exc}"

    if due is None:
        return f"سجلت: {task.title}. مفيش ميعاد — تحب أحطّه امتى؟"
    return f"سجلت: {task.title} — {_when(due)}"

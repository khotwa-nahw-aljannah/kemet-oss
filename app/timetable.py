"""Train times, answered only from what a search actually returned.

There is no timetable API behind this service, so the only honest answer is
the one built out of search results that really contain times, with the date
stated and a plain warning that a published timetable is not live. When the
results contain no time at all this module returns None and the caller falls
back to the normal path, where the number guard keeps the model from
inventing one.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any, Sequence

TRAIN_HINTS = ("قطار", "قطارات", "القطر", "مترو الأنفاق", "train")
QUESTION_HINTS = (
    "امتى", "إمتى", "متى", "ميعاد", "مواعيد", "وقت", "بكام", "سعر",
    "التذاكر", "بكرة", "النهاردة", "النهارده",
)

_CLOCK = re.compile(r"\b([0-2]?\d:[0-5]\d)\b")


def looks_like_train_time_question(text: str | None) -> bool:
    body = (text or "").strip().lower()
    if not body:
        return False
    return any(hint in body for hint in TRAIN_HINTS) and any(
        hint in body for hint in QUESTION_HINTS
    )


def _minutes(value: str) -> int:
    hours, _, minutes = value.partition(":")
    return int(hours) * 60 + int(minutes)


def times_in(results: Sequence[dict[str, Any]]) -> list[str]:
    """Every clock time the search snippets actually printed."""
    found: set[str] = set()
    for item in results:
        text = f"{item.get('title', '')} {item.get('snippet', '')}"
        found.update(_CLOCK.findall(text))
    return sorted(found, key=_minutes)


def build_answer(
    results: Sequence[dict[str, Any]],
    *,
    today: date,
) -> str | None:
    """A short answer built only from times present in the results."""
    times = times_in(results)
    if not times:
        return None

    day = today.strftime("%Y-%m-%d")
    if len(times) == 1:
        body = f"لقيت ميعاد واحد في نتايج البحث: {times[0]}."
    else:
        listed = "، ".join(times[:4])
        body = f"المواعيد اللي لقيتها في نتايج البحث: {listed}."

    return (
        f"{body} الجدول ده منشور ومش لحظي، فاتأكد منه قبل ما تنزل. "
        f"راجعته بتاريخ {day}."
    )

"""تذكيرات الدراسة: العدّ للامتحان · سلسلة الأيام · تعارض المواعيد."""
from __future__ import annotations

from datetime import date, datetime


def _day(value) -> date | None:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    text = str(value or "").strip()
    if not text:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def days_to_exam(exam_date, today=None) -> dict:
    """باقي كام يوم على الامتحان — بالحساب مش بالتخمين."""
    exam = _day(exam_date)
    now = _day(today) if today else date.today()
    if exam is None or now is None:
        return {"days": None, "line": "محتاج تاريخ امتحان واضح."}
    delta = (exam - now).days
    if delta < 0:
        return {"days": delta, "line": "التاريخ ده عدّى — راجع التاريخ."}
    if delta == 0:
        return {"days": 0, "line": "الامتحان النهارده — مراجعة خفيفة ونوم بدري."}
    return {"days": delta, "line": f"باقي {delta} يوم على الامتحان."}


def streak(days: list[str]) -> dict:
    """سلسلة أيام المذاكرة المتتالية — تشجيع بلا ضغط."""
    parsed = sorted({_day(item) for item in days or [] if _day(item)})
    if not parsed:
        return {"streak": 0, "line": ""}
    run = 1
    for index in range(1, len(parsed)):
        if (parsed[index] - parsed[index - 1]).days == 1:
            run += 1
        else:
            run = 1
    return {"streak": run, "line": f"{run} يوم ورا بعض — كمّل بنفس الهدوء."}


def conflict(first_start: str, first_end: str, second_start: str, second_end: str) -> bool:
    """موعدين متعارضين؟ (نصوص HH:MM)"""
    def minutes(value: str) -> int | None:
        try:
            hour, minute = str(value).split(":")[:2]
            return int(hour) * 60 + int(minute)
        except (ValueError, AttributeError):
            return None
    a1, a2 = minutes(first_start), minutes(first_end)
    b1, b2 = minutes(second_start), minutes(second_end)
    if None in (a1, a2, b1, b2):
        return False
    return a1 < b2 and b1 < a2

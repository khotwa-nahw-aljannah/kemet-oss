"""فهم التواريخ العربية: «بكرة»، «بعد بكرة»، «الجمعة الجاية»، «بعد أسبوعين».

الحساب بالتوقيت المحلي اللي بيتبعت، ومفيش تخمين: اللي مش مفهوم بيترجع None
وبنسأل، بدل ما نحط ميعاد من عندنا.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

WEEKDAYS = {
    "السبت": 5, "الأحد": 6, "الاحد": 6, "الاثنين": 0, "الاتنين": 0,
    "الثلاثاء": 1, "التلات": 1, "الأربعاء": 2, "الاربع": 2,
    "الخميس": 3, "الجمعة": 4,
}
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
RELATIVE = {
    "بعد بكرة": 2, "بعد بكره": 2,
    "بكرة": 1, "بكره": 1,
    "النهاردة": 0, "النهارده": 0, "اليوم": 0,
}
PERIODS = {
    "بعد أسبوعين": 14, "بعد اسبوعين": 14, "بعد أسبوع": 7, "بعد اسبوع": 7,
    "بعد شهر": 30, "بعد شهرين": 60, "بعد ٣ أيام": 3,
}


def _at_9(moment: datetime) -> datetime:
    return moment.replace(hour=9, minute=0, second=0, microsecond=0)


def parse_relative(text: str, now: datetime) -> dict:
    """يرجّع {'when': datetime|None, 'why': str}. None معناها: اسأل."""
    body = (text or "").translate(DIGITS)
    for phrase, days in PERIODS.items():
        if phrase in body:
            return {"when": _at_9(now + timedelta(days=days)), "why": phrase}
    for phrase, days in RELATIVE.items():
        if phrase in body:
            return {"when": _at_9(now + timedelta(days=days)), "why": phrase}
    match = re.search(r"بعد\s+(\d+)\s*(يوم|أيام|ايام)", body)
    if match:
        days = int(match.group(1))
        return {"when": _at_9(now + timedelta(days=days)), "why": f"بعد {days} يوم"}
    for name, weekday in WEEKDAYS.items():
        if name in body:
            ahead = (weekday - now.weekday()) % 7
            if ahead == 0:
                ahead = 7
            if "الجاي" in body or "الجاية" in body or "القادم" in body:
                ahead = ahead if ahead > 0 else 7
            return {"when": _at_9(now + timedelta(days=ahead)), "why": name}
    if "آخر الشهر" in body or "اخر الشهر" in body:
        first_next = (now.replace(day=28) + timedelta(days=4)).replace(day=1)
        return {"when": _at_9(first_next - timedelta(days=1)), "why": "آخر الشهر"}
    return {"when": None, "why": "مش قادر أفهم التاريخ — محتاج يتحدد"}


def weekday_of(moment: datetime) -> str:
    for name, index in WEEKDAYS.items():
        if index == moment.weekday():
            return name
    return ""

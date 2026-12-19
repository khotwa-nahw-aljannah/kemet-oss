"""تطبيع اللهجة المصرية قبل البحث.

«عايز أعرف إيه معنى الفوتوسينثيسيس» مش هتلاقي في فهرس مكتوب بالفصحى.
بنحوّل الكلمات العامية اللي بتغيّر المعنى، وبنسيب باقي الجملة زي ما هي.
"""
from __future__ import annotations

import re

# كلمات عامية ← مقابلها في الفصحى (الأطول الأول).
MAP = {
    "عايز أعرف": "ما هو",
    "عاوز اعرف": "ما هو",
    "عايز": "أريد",
    "عاوز": "أريد",
    "إيه": "ما",
    "ايه": "ما",
    "إزاي": "كيف",
    "ازاي": "كيف",
    "ليه": "لماذا",
    "فين": "أين",
    "امتى": "متى",
    "إمتى": "متى",
    "دلوقتي": "الآن",
    "كده": "هكذا",
    "بتاع": "الخاص بـ",
    "بتاعة": "الخاصة بـ",
    "حاجة": "شيء",
    "أوي": "جدا",
    "اوي": "جدا",
    "بس": "فقط",
    "يعني": "أعني",
    "مش": "ليس",
    "مافيش": "لا يوجد",
    "مفيش": "لا يوجد",
    "عشان": "لأن",
    "علشان": "لأن",
    "برضو": "أيضا",
    "كمان": "أيضا",
    "شوية": "قليل",
}

PARTICLES = ("بقى", "بقه", "يا", "طب", "طيب")


def normalize(text: str) -> str:
    out = (text or "").strip()
    for colloquial, standard in sorted(MAP.items(), key=lambda kv: -len(kv[0])):
        out = out.replace(colloquial, standard)
    for particle in PARTICLES:
        out = re.sub(rf"(^|\s){re.escape(particle)}(\s|$)", " ", out)
    return re.sub(r"\s+", " ", out).strip()


def search_terms(text: str) -> list[str]:
    """كلمات البحث بعد التطبيع، من غير تكرار."""
    seen: list[str] = []
    for word in normalize(text).split():
        word = word.strip("؟?،,.!:؛")
        if len(word) > 1 and word not in seen:
            seen.append(word)
    return seen


def improved(original: str) -> bool:
    return normalize(original) != (original or "").strip()

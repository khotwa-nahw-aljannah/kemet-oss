"""سلامة الحساب والوحدات في الرد: ستة فحوص حتمية سريعة."""
from __future__ import annotations

import re

from app.brain import book_index

SIMPLE_SUM = re.compile(r"(\d+)\s*\+\s*(\d+)\s*=\s*(\d+)")
# الإشارة السالبة جزء من الرقم: «-5%» مستحيلة زي «200%» بالظبط.
PERCENT = re.compile(r"(-?\d+(?:[.,]\d+)?)\s*%")
UNITS = {"متر": "سم", "سم": "متر", "كجم": "جم", "جم": "كجم"}
# التكرار بييجي بمسافة أو بسطر جديد بين النسختين، مش ملزوق دايمًا.
REPEAT = re.compile(r"(.{25,400}?)(?:\s{0,3})\1", re.DOTALL)


def wrong_sum(text: str) -> list[str]:
    """جمع بسيط غلط: ٢+٣=٦."""
    out = []
    for first, second, total in SIMPLE_SUM.findall(str(text or "")):
        if int(first) + int(second) != int(total):
            out.append(f"{first}+{second}={total}")
    return out


def percent_out_of_range(text: str) -> list[str]:
    """نسبة أكبر من ١٠٠٪ أو سالبة."""
    out = []
    for value in PERCENT.findall(str(text or "")):
        number = float(value.replace(",", "."))
        if number < 0 or number > 100:
            out.append(value)
    return out


def mixed_units(text: str) -> list[str]:
    """وحدة ومرجعها في نفس الجملة من غير تحويل (=)."""
    body = book_index.normalise(text)
    out = []
    for unit, other in UNITS.items():
        if book_index.normalise(unit) in body and book_index.normalise(other) in body:
            if "=" not in body:
                out.append(f"{unit}/{other}")
    return out


def repeated_block(text: str) -> bool:
    """جملة طويلة مكرّرة حرفيًا في نفس الرد."""
    return bool(REPEAT.search(str(text or "")))


def empty_answer(text: str) -> bool:
    """رد من غير أي كلمة — علامات ترقيم بس."""
    return not book_index.words_of(str(text or ""))


def notes(reply: str) -> list[dict]:
    """ملاحظات السلامة — واحدة لكل مشكلة."""
    out = []
    sums = wrong_sum(reply)
    if sums:
        out.append({"kind": "sum", "text": "جمع غلط في الرد: " + " · ".join(sums[:2])})
    percents = percent_out_of_range(reply)
    if percents:
        out.append({"kind": "percent", "text": "نسبة بره ٠–١٠٠٪: " + " · ".join(percents[:2])})
    units = mixed_units(reply)
    if units:
        out.append({"kind": "units", "text": "وحدتين مختلفتين في نفس الجملة من غير تحويل: "
                                             + " · ".join(units[:2])})
    if repeated_block(reply):
        out.append({"kind": "repeat", "text": "جملة طويلة مكرّرة حرفيًا في الرد."})
    if empty_answer(reply):
        out.append({"kind": "empty", "text": "الرد مفيهوش كلام — محتاج إعادة."})
    return out

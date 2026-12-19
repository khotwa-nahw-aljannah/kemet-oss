"""الرقم في أول الرد لازم يكون نفس الرقم في آخره.

١٩ ديسمبر ٢٠٢٦ — سؤال كيمياء على البرودكشن رجع برد بيبدأ بـ«يبلغ عدد مولات
ثاني أكسيد الكربون الناتجة ٢ مول» وبعدين يحسب ٤٤÷١٦ = ٢٫٧٥ ويخلص بـ٢٫٧٥.
الطالب بياخد أول سطر ويمشي، فالتناقض ده أسوأ من غلطة صريحة.

الفحص حتمي: بيقرا الأرقام من الرد، ويقارن **الرقم اللي في الملخص الافتتاحي**
بـ**الرقم اللي في الاستنتاج الأخير** لنفس الوحدة. لو اختلفوا، الرد بيترفض.

مش بنقارن كل رقم بأي رقم — ده هيعلّم على الرياضيات الصح (السؤال فيه ٢،
والحل فيه ٠). بنقارن نفس الوحدة: مول مع مول، جرام مع جرام.
"""
from __future__ import annotations

import re

DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
# الفاصلة العربية ٫ (U+066B) والفاصلة العادية، والفواصل الألفية بتتشال.
AR_DECIMAL = "\u066b"
THOUSANDS = ",،\u066c"

UNITS = ("مول", "جرام", "كجم", "كيلوجرام", "لتر", "مل", "متر", "سم", "مم",
         "كيلومتر", "ثانية", "دقيقة", "ساعة", "يوم", "نيوتن", "جول", "واط",
         "فولت", "أمبير", "باسكال", "هيرتز", "درجة", "لتر/مول")

_UNIT_ALT = "|".join(sorted((re.escape(u) for u in UNITS), key=len, reverse=True))
# الرقم قبل الوحدة: «٢٫٧٥ مول» أو «2.75 mol» بالعربي.
NUMBER_BEFORE_UNIT = re.compile(rf"(\d+(?:[.{AR_DECIMAL}]\d+)?)\s*(?:{_UNIT_ALT})\b")
# الوحدة قبل الرقم: «عدد المولات ٢».
UNIT_BEFORE_NUMBER = re.compile(
    rf"(?:{_UNIT_ALT})[^\d\n]{{0,12}}?(\d+(?:[.{AR_DECIMAL}]\d+)?)")


def _clean(text: str) -> str:
    body = str(text or "").translate(DIGITS).replace(AR_DECIMAL, ".")
    for sep in THOUSANDS:
        body = body.replace(sep, "")
    return body


def _sentences(text: str) -> list[str]:
    """جمل الرد بالترتيب (سطر جديد أو نقطة أو سؤال)."""
    parts = re.split(r"(?<=[.!؟?])\s+|\n+", str(text or ""))
    return [p.strip() for p in parts if p.strip()]


def _unit_values(sentence: str) -> dict[str, list[str]]:
    body = _clean(sentence)
    found: dict[str, list[str]] = {}
    for match in NUMBER_BEFORE_UNIT.finditer(body):
        unit = match.group(0)
        for unit_name in UNITS:
            if unit.rstrip().endswith(unit_name):
                found.setdefault(unit_name, []).append(match.group(1))
                break
    for unit_name in UNITS:
        for match in UNIT_BEFORE_NUMBER.finditer(body):
            if unit_name in match.group(0):
                found.setdefault(unit_name, []).append(match.group(1))
    return found


def _norm(value: str) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def conflicts(reply: str) -> list[dict]:
    """وحدات اتقالت بقيمة في أول الرد وبقيمة تانية في آخره.

    بيرجّع [] لو مفيش تعارض، أو عنصر لكل وحدة متعارضة.
    """
    sentences = _sentences(reply)
    if len(sentences) < 2:
        return []
    opening = _unit_values(sentences[0])
    closing = _unit_values(sentences[-1])
    if not opening or not closing:
        return []
    out: list[dict] = []
    for unit in sorted(set(opening) & set(closing)):
        first = _norm(opening[unit][0])
        last = _norm(closing[unit][-1])
        if first is None or last is None:
            continue
        # الفرق المسموح: التقريب لرقمين عشريين.
        if abs(first - last) > 0.005:
            out.append({
                "unit": unit,
                "opening": opening[unit][0],
                "closing": closing[unit][-1],
                "text": (f"الرد بيقول «{opening[unit][0]} {unit}» في أوله و"
                         f"«{closing[unit][-1]} {unit}» في آخره — لازم رقم واحد."),
            })
    return out


def notes_in(reply: str) -> list[str]:
    return [item["text"] for item in conflicts(reply)]


def repair(reply: str) -> tuple[str, list[dict]]:
    """يشيل الجملة الافتتاحية اللي رقمها بيخالف الاستنتاج، ويرجّع الرد والتعديلات.

    بنشيل الجملة الغلط نفسها — مش بنغيّر رقمها. الاستنتاج (اللي فيه الحساب)
    بيفضل زي ما هو، فمفيش رقم بيظهر في الرد إلا وهو مدعوم بخطواته.
    """
    body = str(reply or "")
    found = conflicts(body)
    if not found:
        return body, []
    sentences = _sentences(body)
    if not sentences:
        return body, []
    opening = sentences[0]
    # الجملة الافتتاحية بس هي اللي بتتشال، وبس لو هي اللي فيها الرقم الغلط.
    opening_units = _unit_values(opening)
    bad_units = {item["unit"] for item in found}
    if not bad_units & set(opening_units):
        return body, []
    rest = body.replace(opening, "", 1).lstrip("\n .،")
    if not rest.strip():
        return body, []
    return rest, found

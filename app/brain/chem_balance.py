"""اختبار حفظ الذرات (حصاد ChatGPT #2546).

المشكلة: الموديل بيوازن معادلة كيميائية ويطلع معاملات غلط، والطالب مابيلاحظش
لأن الأرقام شكلها مقبول. الحل: عدّ ذرات كل عنصر على الطرفين من الصيغة نفسها،
والحكم من الأرقام مش من الكلام.
"""
from __future__ import annotations

import re

DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
ARROWS = ("->", "→", "=", "⇌", "↔")
ELEMENT = re.compile(r"([A-Z][a-z]?)(\d*)")
TOKEN = re.compile(r"(\([^()]*\)|[A-Z][a-z]?\d*|\d*\.?\d+)")


class ChemError(ValueError):
    """صيغة مش مفهومة — بنقولها صريح بدل تخمين."""


def _split_side(side: str) -> list[str]:
    return [part.strip() for part in side.split("+") if part.strip()]


def _count_formula(formula: str, scale: float = 1.0) -> dict:
    """ذرات صيغة واحدة: أقواس، ومضاعفات، وماء التبلور البسيط."""
    body = str(formula or "").replace(" ", "")
    if not body:
        raise ChemError("صيغة فاضية")
    counts: dict[str, float] = {}
    index = 0
    while index < len(body):
        char = body[index]
        if char == "(":
            depth, end = 1, index + 1
            while end < len(body) and depth:
                if body[end] == "(":
                    depth += 1
                elif body[end] == ")":
                    depth -= 1
                end += 1
            if depth:
                raise ChemError(f"قوس مش مقفول في «{formula}»")
            inner = body[index + 1:end - 1]
            match = re.match(r"\d+", body[end:])
            multiplier = int(match.group()) if match else 1
            for element, number in _count_formula(inner).items():
                counts[element] = counts.get(element, 0) + number * multiplier
            index = end + (len(match.group()) if match else 0)
            continue
        match = ELEMENT.match(body, index)
        if not match:
            raise ChemError(f"حرف مش مفهوم «{char}» في «{formula}»")
        element = match.group(1)
        number = int(match.group(2)) if match.group(2) else 1
        counts[element] = counts.get(element, 0) + number
        index = match.end()
    return {element: number * scale for element, number in counts.items()}


def _coefficient(term: str) -> tuple[float, str]:
    match = re.match(r"^(\d+\.?\d*)\s*(.*)$", term.strip())
    if match:
        return float(match.group(1)), match.group(2).strip()
    return 1.0, term.strip()


def atom_counts(side: str) -> dict:
    """ذرات طرف كامل (بالمعاملات)."""
    total: dict[str, float] = {}
    for term in _split_side(str(side or "").translate(DIGITS)):
        coefficient, formula = _coefficient(term)
        for element, number in _count_formula(formula, coefficient).items():
            total[element] = total.get(element, 0) + number
    return total


def check(equation: str) -> dict:
    """الحكم على معادلة: متوازنة ولا لأ، وكل عنصر ناقص فين."""
    body = str(equation or "").translate(DIGITS)
    arrow = next((item for item in ARROWS if item in body), "")
    if not arrow:
        raise ChemError("مفيش سهم في المعادلة — مش عارف أقرأ الطرفين")
    left, right = body.split(arrow, 1)
    left_counts = atom_counts(left)
    right_counts = atom_counts(right)
    elements = sorted(set(left_counts) | set(right_counts))
    diff = {element: round(left_counts.get(element, 0) - right_counts.get(element, 0), 3)
            for element in elements}
    unbalanced = {element: value for element, value in diff.items() if abs(value) > 1e-9}
    if not left_counts or not right_counts:
        raise ChemError("أحد الطرفين فاضي")
    if not unbalanced:
        return {"balanced": True, "left": left_counts, "right": right_counts,
                "diff": diff, "text": "المعادلة متوازنة — كل عنصر متساوي على الطرفين."}
    parts = []
    for element, value in unbalanced.items():
        where = "المتفاعلات" if value > 0 else "النواتج"
        parts.append(f"{element} زيادة في {where} بـ{abs(value):g}")
    return {"balanced": False, "left": left_counts, "right": right_counts, "diff": diff,
            "unbalanced": unbalanced,
            "text": "مش متوازنة: " + " · ".join(parts)}


EQUATION_IN_TEXT = re.compile(
    r"([A-Za-z0-9()\.\+\s]{2,60}?(?:->|→|⇌)\s*[A-Za-z0-9()\.\+\s]{1,60})")


def equations_in(text: str) -> list[str]:
    """المعادلات المكتوبة جوه رد — بس اللي فيها سهم وعنصر كيميائي."""
    found: list[str] = []
    for match in EQUATION_IN_TEXT.finditer(str(text or "")):
        candidate = match.group(1).strip(" .،؛\n\t")
        if not re.search(r"[A-Z][a-z]?", candidate):
            continue
        if "+" not in candidate:
            continue
        if candidate not in found:
            found.append(candidate)
    return found


# كلمات بتقول إن الرد بيتكلم عن المعادلة على إنها غلط، مش بيعرضها كجواب.
CALLED_OUT = ("مش متوازنة", "غير متوازنة", "مش موزونة", "غير موزونة",
              "لازم تكون", "الصح", "تصحيح", "غلط")


def notes_for(text: str) -> list[dict]:
    """سطر تصحيح لكل معادلة غلط في الرد — ومفيش حاجة لو كله متوازن.

    معادلة بيقول عليها الرد نفسه إنها مش متوازنة مش ادعاء: ده شرح. بنشوف
    الكلام حوالين المعادلة قبل ما نصحّح للطالب حاجة هو قالها صح.
    """
    body = str(text or "")
    notes: list[dict] = []
    for equation in equations_in(body):
        window = body[max(0, body.find(equation) - 80):
                      body.find(equation) + len(equation) + 80]
        if any(word in window for word in CALLED_OUT):
            continue
        try:
            verdict = check(equation)
        except ChemError:
            continue  # صيغة مش مفهومة: منقولهاش للطالب كأنها غلط
        if verdict["balanced"]:
            continue
        notes.append({"equation": equation, "text": verdict["text"],
                      "unbalanced": verdict.get("unbalanced") or {}})
    return notes

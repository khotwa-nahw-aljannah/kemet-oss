"""فصل سياسات البرومبت: كل قاعدة في قسم باسمها.

المشكلة: قواعد كيميت كلها في نص واحد، فتعديل سطر في الكلام بيلمس التفكير،
وتعديل الحكم الشرعي بيلمس الرد، ومفيش طريقة تعرف أي جزء اتغيّر.

الحل هنا: البرومبت بيتقسّم لأقسام بأسماء (هوية، شخصية، صاحب الحساب، كلام،
تفكير، تعليم، حدود، رد)، وكل قسم بيتعدّل لوحده. `compose()` بيرجّع نفس النص
بالظبط زي الأصل — يعني صفر تغيير في السلوك، والقيمة إن أي تعديل بقى معزول
ومعروف بالاسم.
"""

from __future__ import annotations

import hashlib

# (الاسم، أول سطر في القسم) — الترتيب هو ترتيب ظهورهم في البرومبت.
SECTION_STARTS: tuple[tuple[str, str], ...] = (
    ("identity", "انت كيميت."),
    ("persona", "شخصيتك:"),
    ("owner", "عن أحمد:"),
    ("voice", "كلامك:"),
    ("thinking", "تفكيرك:"),
    ("teaching", "لو طلب يتعلم برمجة"),
    ("limits", "متقولش أبدًا إنك ذكاء صناعي"),
    ("reply", "الرد بيتبعت دايمًا."),
)

NAMES = tuple(name for name, _ in SECTION_STARTS)


def _boundaries(text: str) -> list[tuple[str, int]]:
    found: list[tuple[str, int]] = []
    cursor = 0
    for name, marker in SECTION_STARTS:
        index = text.find(marker, cursor)
        if index < 0:
            raise ValueError(f"قسم مش موجود في البرومبت: {name}")
        found.append((name, index))
        cursor = index
    return found


def sections(text: str) -> list[tuple[str, str]]:
    """أقسام البرومبت بالاسم، من غير أي تغيير في النص."""
    marks = _boundaries(text)
    result: list[tuple[str, str]] = []
    for position, (name, start) in enumerate(marks):
        end = marks[position + 1][1] if position + 1 < len(marks) else len(text)
        result.append((name, text[start:end]))
    return result


def compose(parts: list[tuple[str, str]]) -> str:
    """يرجّع النص من الأقسام بترتيبهم."""
    return "".join(body for _, body in parts)


def replace(name: str, body: str, text: str) -> str:
    """يستبدل قسم واحد بس، والباقي بيتلمسش خالص."""
    if name not in NAMES:
        raise KeyError(name)
    return compose([(key, body if key == name else value) for key, value in sections(text)])


def versions(text: str) -> dict[str, str]:
    """بصمة قصيرة لكل قسم — تعرف منها أي قسم اتغيّر بين نسختين."""
    return {
        name: hashlib.sha256(body.encode("utf-8")).hexdigest()[:8]
        for name, body in sections(text)
    }


def changed(before: str, after: str) -> list[str]:
    """أسماء الأقسام اللي اتغيّرت فعليًا بين برومبتين."""
    old, new = versions(before), versions(after)
    return [name for name in NAMES if old.get(name) != new.get(name)]

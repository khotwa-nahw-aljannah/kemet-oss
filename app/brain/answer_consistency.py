"""التناقض الظاهري داخل الرد (حصاد C-322).

المشكلة: الطالب يلاحظ إن كيميت قال حاجتين مختلفين — سواء في رد واحد (قيمتين
لنفس الكمية) أو بين ردين. هنا بنقيس اللي نقدر نقيسه حتميًا: **تناقض داخل نفس
الرد** — نفس الكمية بقيمتين، أو نفس الحكم مرة متوازنة ومرة مش متوازنة.
"""
from __future__ import annotations

import re

from app import word_match

DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
NUMBER = r"(-?\d+(?:\.\d+)?)"
# الكمية ← كلماتها في الكلام
QUANTITIES = {
    "احتمال": ("احتمال",),
    "نسبة": ("نسبة",),
    "طول": ("طول", "مسافة"),
    "كتلة": ("كتلة", "وزن"),
    "زمن": ("زمن", "وقت"),
    "سرعة": ("سرعة",),
    "مساحة": ("مساحة",),
    "حجم": ("حجم",),
    "عدد": ("عدد",),
    "زاوية": ("زاوية",),
    "مول": ("مول",),
}
CONTRADICTION_PAIRS = (("متوازنة", "مش متوازنة"), ("صحيحة", "غلط"), ("يساوي", "لا يساوي"))


def _claims(reply: str) -> dict:
    """القيم المذكورة لكل كمية في الرد."""
    body = str(reply or "").translate(DIGITS)
    found: dict[str, list[str]] = {}
    for quantity, words in QUANTITIES.items():
        for word in words:
            for match in re.finditer(word + r"[^\d\n]{0,15}?" + NUMBER, body):
                found.setdefault(quantity, []).append(match.group(1))
    return found


def conflicts(reply: str) -> list[dict]:
    """الكميات اللي اتقالت بقيمتين مختلفتين في نفس الرد."""
    out: list[dict] = []
    for quantity, values in _claims(reply).items():
        distinct: list[str] = []
        for value in values:
            if value not in distinct:
                distinct.append(value)
        if len(distinct) > 1:
            out.append({"quantity": quantity, "values": distinct,
                        "text": (f"«{quantity}» اتقال بقيمتين مختلفتين في نفس الرد: "
                                 f"{' و'.join(distinct)} — لازم قيمة واحدة.")})
    return out


_PATTERNS: dict[str, re.Pattern] = {}


def _pattern(word: str) -> re.Pattern:
    if word not in _PATTERNS:
        _PATTERNS[word] = re.compile(re.escape(word))
    return _PATTERNS[word]


def contradictions(reply: str) -> list[str]:
    """جمل فيها نفي وإثبات لنفس الحكم في نفس الرد."""
    body = str(reply or "")
    notes: list[str] = []
    for positive, negative in CONTRADICTION_PAIRS:
        # «مش متوازنة» جواها «متوازنة»، فكل نفي كان بيتقري كأنه نفي وإثبات مع
        # بعضه. الكلمة بالكلمة دلوقتي (app/word_match.py)، والإثبات اللي جوه
        # النفي نفسه مش إثبات.
        negatives = [(m.start(), m.end()) for m in word_match.finditer(_pattern(negative), body)]
        if not negatives:
            continue
        standalone = [
            m for m in word_match.finditer(_pattern(positive), body)
            if not any(m.start() < end and m.end() > start for start, end in negatives)
        ]
        if standalone:
            notes.append(f"الرد فيه «{positive}» و«{negative}» — حكم واحد بس هو الصح، "
                         f"حدد إيه بالظبط.")
    return notes


def notes_in(reply: str) -> list[str]:
    """كل ملاحظات التناقض الداخلي."""
    return [item["text"] for item in conflicts(reply)] + contradictions(reply)

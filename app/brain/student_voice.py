"""نبرة الطالب: مصري ولا فصحى — والرد يمشي على نبرته (زاوية اللغة ومستوى الشرح)."""
from __future__ import annotations

import re

from app.brain import book_index

EGYPTIAN = ("مش", "عايز", "عاوز", "ازاي", "إزاي", "ليه", "دلوقتي", "خلاص", "كده",
            "كدا", "بتاع", "حاجة", "يعني", "بقى", "أوي", "اوي", "مفيش", "فين",
            "لسه", "بعدين", "طب", "يسطا", "يا صاحبي")
MSA = ("ليس", "إنّ", "كذلك", "بالتالي", "حيث", "إذ", "قد", "سوف", "لماذا",
       "كيف", "أين", "متى", "هذا", "تلك")


def _has(body: str, marker: str) -> bool:
    """الكلمة كلمة مستقلة — «مش» و«ازاي» كلمات قصيرة وكانت بتتشال بالتوكنيز العادي."""
    word = book_index.normalise(marker)
    return bool(re.search(rf"(?<![\u0621-\u064A]){re.escape(word)}(?![\u0621-\u064A])", body))


def dialect_of(text: str) -> str:
    """مصري · فصحى · مختلط · غير محدد."""
    body = book_index.normalise(text)
    egyptian = sum(1 for word in EGYPTIAN if _has(body, word))
    msa = sum(1 for word in MSA if _has(body, word))
    if egyptian and msa:
        return "مختلط"
    if egyptian:
        return "مصري"
    if msa:
        return "فصحى"
    return "غير محدد"


def voice_line(question: str) -> str:
    """سطر نظام: الرد بنبرة السؤال — فاضي لو مش واضح."""
    dialect = dialect_of(question)
    if dialect == "مصري":
        return "الطالب بيكتب بالمصري — رد بمصري بسيط، ومن غير فصحى متكلّفة."
    if dialect == "فصحى":
        return "الطالب بيكتب بفصحى — رد بعربي واضح من غير عامية زيادة."
    return ""


def formality_mismatch(question: str, reply: str) -> bool:
    """الرد بفصحى متكلّفة والطالب بيسأل بالمصري؟"""
    return dialect_of(question) == "مصري" and dialect_of(reply) == "فصحى"

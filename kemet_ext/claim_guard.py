"""حارس الادعاءات: مفيش جملة خبرية من غير مصدر، والأرقام بتتطبع قبل المقارنة.

الافتراضي هنا **رفض**، مش قبول: أي جملة خبرية مش جاية من البنك ولا من نتيجة
أداة بتتحول لسؤال أو سكوت، مش بتتقال كأنها حقيقة.
"""
from __future__ import annotations

import re

ARABIC_INDIC = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
EXTENDED_INDIC = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")

DECLARATIVE = ("هو", "هي", "يعتبر", "يعني", "يساوي", "تبلغ", "يبلغ",
               "أكبر", "أصغر", "الأول", "الأفضل", "أفضل", "أحسن", "لازم", "لأن")
SOURCES = ("bank", "tool", "document")


def normalize_digits(text: str) -> str:
    """١٢٣ و۱۲۳ و123 كلهم 123 قبل أي مقارنة."""
    return (text or "").translate(ARABIC_INDIC).translate(EXTENDED_INDIC)


def extract_numbers(text: str) -> list[str]:
    return re.findall(r"\d+(?:[.,]\d+)?", normalize_digits(text))


def is_declarative(sentence: str) -> bool:
    low = (sentence or "").strip()
    if not low:
        return False
    words = low.split()
    # رقم لوحده مش خبر («٥٠»)، لكن رقم جوه كلام خبر
    if len(words) >= 2 and extract_numbers(low):
        return True
    return any(word in low for word in DECLARATIVE)


def has_source(sentence: str, *, source=None, results=()) -> bool:
    """مصدر حقيقي: نتيجة أداة ناجحة، مش كلمة «tool» كتبها المتصل.

    ``source`` ممكن يكون كلمة من SOURCES (وبعدها لازم تكون فيه نتيجة ناجحة
    بنفس الاسم في ``results``)، أو كائن فيه ``tool`` و``ok``.
    """
    if source is None or source == "":
        return False
    tool = getattr(source, "tool", None)
    ok = getattr(source, "ok", None)
    if tool is not None and ok is not None:
        return bool(ok) and bool((tool or "").strip())
    name = str(source).strip().lower()
    if name not in SOURCES:
        return False
    return any(getattr(result, "ok", False)
               and str(getattr(result, "tool", "")).strip().lower() == name
               for result in results)


def verdict(sentence: str, *, source=None, results=()) -> dict:
    """accept | ask | silent — والقرار الافتراضي مش accept."""
    declarative = is_declarative(sentence)
    if not declarative:
        return {"verdict": "accept", "why": "مش جملة خبرية"}
    if has_source(sentence, source=source, results=results):
        return {"verdict": "accept", "why": f"مصدر: {source}"}
    if extract_numbers(sentence):
        return {"verdict": "ask", "why": "فيها رقم من غير مصدر — نسأل أو نقول مش لاقي"}
    return {"verdict": "silent", "why": "جملة خبرية من غير مصدر"}


def filter_sentences(sentences, *, source=None, results=()) -> list[str]:
    return [s for s in sentences
            if verdict(s, source=source, results=results)["verdict"] == "accept"]


CERTAINTY = {
    "verified": "متحقق من مصدر",
    "likely": "مرجّح",
    "unresolved": "غير محسوم",
}


def certainty(*, source=None, results=(), has_source_text: bool = False) -> dict:
    """درجة اليقين بتروح للمستخدم بنبرة مختلفة — مش كل حاجة بنفس الثقة."""
    if has_source("", source=source, results=results):
        return {"level": "verified", "label": CERTAINTY["verified"],
                "tone": "أقولها كحقيقة لأن فيه مصدر"}
    if has_source_text:
        return {"level": "likely", "label": CERTAINTY["likely"],
                "tone": "أقول إنها مرجّحة، وأطلب تأكيد من مصدر"}
    return {"level": "unresolved", "label": CERTAINTY["unresolved"],
            "tone": "أقول إنها مش محسومة، ومش بخمّن"}


def phrase(certainty_level: str, sentence: str) -> str:
    prefix = {"verified": "", "likely": "غالبًا: ", "unresolved": "مش محسوم: "}
    return prefix.get(certainty_level, "") + sentence

"""تنظيف الرد: خلاصة · تكرار السؤال · طول مقابل السؤال (زاوية جودة الرد).

كله حتمي وبيتقال كملاحظة، مش بيعيد كتابة رد الموديل.
"""
from __future__ import annotations

import re

from app.brain import book_index

CLOSING = ("الخلاصة", "الزتونة", "باختصار", "يعني")
MAX_RATIO = 6.0


# حروف بس: نطاق ٠٦٠٠–٠٦FF فيه علامات ترقيم عربي (؟ ، ؛) فلازم نستثنيهم.
PUNCT = re.compile(r"[^\w\u0621-\u064A]+")


def _words(text: str) -> list[str]:
    """كلمات من غير علامات ترقيم — «الشافعية؟» و«الشافعية» كلمة واحدة."""
    return [word for word in (PUNCT.sub("", item) for item in book_index.words_of(text))
            if word]


def has_closing(text: str) -> bool:
    body = book_index.normalise(text)
    return any(book_index.normalise(word) in body for word in CLOSING)


def needs_closing(text: str, min_words: int = 40) -> bool:
    """رد طويل من غير خلاصة → محتاج سطر خلاصة."""
    return len(book_index.words_of(text)) >= min_words and not has_closing(text)


def repeated_question(question: str, reply: str, min_words: int = 4) -> bool:
    """الرد بيعيد سؤال الطالب حرفيًا في أوله."""
    asked = _words(question)
    if len(asked) < min_words:
        return False
    head = set(_words(reply)[: len(asked) + 4])
    return len(set(asked) & head) / len(set(asked)) >= 0.8


def length_ratio(question: str, reply: str) -> float:
    asked = max(1, len(_words(question)))
    return round(len(_words(reply)) / asked, 1)


def notes(question: str, reply: str) -> list[dict]:
    """ملاحظات التنظيف — واحدة لكل مشكلة، وفاضي لو الرد نضيف."""
    out = []
    if repeated_question(question, reply):
        out.append({"kind": "repeat", "text": "الرد بيعيد سؤال الطالب في أوله — "
                                              "ابدأ بالإجابة على طول."})
    if needs_closing(reply):
        out.append({"kind": "closing", "text": "الرد طويل من غير خلاصة — اقفل بسطر "
                                               "«الخلاصة: …»."})
    ratio = length_ratio(question, reply)
    if ratio > MAX_RATIO:
        out.append({"kind": "length", "text": f"الرد أطول من السؤال {ratio}× — "
                                              f"اختصر لـ{int(MAX_RATIO)}× أو أقل."})
    return out

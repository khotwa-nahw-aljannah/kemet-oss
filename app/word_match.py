"""كلمة جوه كلمة مش كلمة.

المبدأ اللي الملف ده موجود عشانه: الفحص لازم يشتغل على اللي الكلام **بيقوله**،
مش على نص بيبان جوه كلمة أطول. كل فحص بيدوّر على كلمة بـ`in text` هيلقط
الكلمة جوه كلمة تانية عاجلًا أو آجلًا، والغلطة دي بتحوّل جملة عادية لفعل غلط:

  «التليحرام» (التليجرام بحرف ح) فيها «حرام»   → رسالة عن نشر فيديو تروح لفتوى
  «حلو اوي اوي» فيها «حل»                      → مدح بسيط يطلب نص مسألة
  «مش متوازنة» فيها «متوازنة»                  → نفي يتقرا نفي وإثبات

العلاج واحد في كل مكان: البادئات اللي بتتصل بالكلمة العربية فعلًا مقبولة
(ال، و، ب، ل، ف وكذا تركيب منهم)، وأي حاجة تانية قبل الكلمة معناها إنها جوه
كلمة أطول. ولاحقة بتغيّر الكلمة (ية، ين، ون) بترفض المطابقة كمان.

مش بنحاول نصرف العربي هنا — بنمنع الغلطة الشائعة بس، وبنسيب الباقي للاختبارات
اللي معاها نص حقيقي.
"""
from __future__ import annotations

import re

PREFIXES = ("", "ال", "و", "وال", "ب", "بال", "ل", "لل", "ف", "فال", "كال",
            "ول", "وب", "ولل", "وبال", "وكال")

# اللواحق اللي بتسيب الكلمة هي هي: «حكمه» و«واجبة» و«الربا» أسئلة حكم برضه.
# أي حرف تاني بعد المطابقة معناه كلمة تانية: «حلو» مش «حل»، و«حرامية» مش «حرام».
KEEPING_SUFFIXES = ("ة", "ه", "ها", "هم", "هن", "كم", "ك", "نا",
                    "ات", "ين", "ون", "ان")


ARABIC_LETTER = re.compile(r"[\u0621-\u064A]")


def tail_before(text: str, start: int, limit: int = 3) -> str:
    """الحروف العربية المتصلة قبل المطابقة (آخر limit حرف)."""
    tail = ""
    for char in reversed(text[:start]):
        if not ARABIC_LETTER.match(char):
            break
        tail = char + tail
        if len(tail) >= limit:
            break
    return tail


def as_word(text: str, match) -> bool:
    """المطابقة دي كلمة مستقلة؟"""
    if tail_before(text, match.start()) not in PREFIXES:
        return False
    following = text[match.end():]
    if not following or not ARABIC_LETTER.match(following[0]):
        return True
    return any(following.startswith(suffix) for suffix in KEEPING_SUFFIXES)


def finditer(pattern: re.Pattern, text: str):
    """كل المطابقات اللي هي كلمات مستقلة."""
    for match in pattern.finditer(text or ""):
        if as_word(text, match):
            yield match


def contains(pattern: re.Pattern, text: str) -> bool:
    return next(finditer(pattern, text), None) is not None


def word_in(word: str, text: str) -> bool:
    """كلمة حرفية: موجودة ككلمة، مش جوه كلمة أطول."""
    return contains(re.compile(re.escape(word)), text or "")

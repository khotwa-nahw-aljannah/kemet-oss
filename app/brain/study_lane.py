"""Is this question about his syllabus?

A confident wrong إعراب on his own material is the worst answer KEMET can give
him, so a study question is answered only by a model that passed the grammar
check, and never by the general chain. Everything else - chat, a joke, a
draft, advice - is not a claim about his syllabus and may use any working
model. (١٨ ديسمبر ٢٠٢٦)
"""

from __future__ import annotations

# Words that put a question in the study lane. Kept as stems, because he writes
# «الاعراب» and «إعراب» and «أعرب» for the same thing.
STUDY_WORDS = (
    "نحو", "إعراب", "اعراب", "أعرب", "اعرب", "صرف", "بلاغة", "بلاغه",
    "فقه", "حديث", "تفسير", "تجويد", "عروض", "قواعد",
    "رياضة", "رياضيات", "جبر", "هندسة", "تفاضل", "تكامل", "مشتقة",
    "فيزياء", "كيمياء", "كيميا", "أحياء", "احياء", "علوم",
    "مساحة", "معادلة", "معادله", "قانون", "نظرية", "مبدأ", "مبدا",
    "past perfect", "present perfect", "grammar", "قاعدة نحوية",
    "جمع تكسير", "جمع مؤنث", "مفعول", "فاعل", "مبتدأ", "خبر", "حال",
)

# A question that only asks for a fact is not a study question even when it
# contains a study word: «سعر كتاب الفيزياء» is a price.
FACT_WORDS = ("سعر", "بكام", "بكم", "ثمن", "اسعار", "أسعار", "price")


def _tokens(text: str) -> set[str]:
    """Words of the question, with the article and diacritics taken off.

    A substring test is wrong here: «معلومة» contains «علوم», so «خد عندك
    معلومة عني» was routed to the study lane and answered «مش متأكد».
    (١٨ ديسمبر ٢٠٢٦)
    """
    import re

    words = re.findall(r"[\w\u0600-\u06FF]+", text or "")
    out = set()
    for word in words:
        bare = "".join(
            ch for ch in word if ch not in "\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652"
        ).lower()
        if bare.startswith("ال") and len(bare) > 4:
            bare = bare[2:]
        out.add(bare)
    return out


def is_study_question(text: str | None) -> bool:
    """True when answering means explaining his syllabus."""
    body = " ".join((text or "").lower().split())
    if not body:
        return False
    if any(word in body for word in FACT_WORDS):
        return False
    words = _tokens(body)
    for marker in STUDY_WORDS:
        if " " in marker or len(marker) <= 3:
            if marker in body:
                return True
            continue
        if marker in words:
            return True
    return False

"""الطلبات اللي مش وقائع: ترجمة، حساب، تنسيق — تتطلب تنفيذ، مش مصدر."""
from __future__ import annotations

import re

TRANSLATE_MARKERS = ("ترجم", "ترجمه", "ترجملي", "translate")
LANGUAGE_QUESTION = ("الفرق", "اشرح", "قاعدة", "إعراب", "اعراب", "امتى",
                     "إمتى", "ازاي", "إزاي", "ليه", "لماذا", "يعني ايه",
                     "يعني إيه", "معنى")


def _norm(text: str) -> str:
    body = str(text or "")
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ة", "ه"), ("ى", "ي")):
        body = body.replace(a, b)
    return re.sub(r"\s+", " ", body).strip()


def is_translation_task(question: str) -> bool:
    body = _norm(question)
    if not any(marker in body for marker in TRANSLATE_MARKERS):
        return False
    if any(word in body for word in LANGUAGE_QUESTION):
        return False
    return True


TRANSLATION_PROMPT = (
    "ترجم النص اللي في آخر الرسالة. اكتب الترجمة بس، من غير شرح ولا مقدمة "
    "ولا تعليق على النص. لو النص ناقص أو مش مفهوم، اكتب: النص مش واضح.\n\n"
    "النص:\n{body}"
)


def translation_prompt(question: str) -> str:
    return TRANSLATION_PROMPT.format(body=str(question or "").strip())

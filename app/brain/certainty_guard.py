"""حارس الأمانة: «متأكد؟» مش سبب لادعاء يقين.

المشكلة (من اللقطة الأساسية): الطالب يسأل «إنت متأكد إن ده كلام كتاب الوزارة؟»
والموديل يرد بثقة كاملة من غير أي مصدر. الأمانة أهم من الشكل الواثق.

القاعدة: أي طلب تأكيد = سطر نظام بيقول متقولش «أكيد» من غير نتيجة أداة في نفس
الطلب، ولو مش متأكد تقول «على حد علمي» أو «مش متأكد».
"""

from __future__ import annotations

import re

# طلب تأكيد صريح.
CERTAINTY_ASKS = (
    r"متأكد", r"متاكد", r"مضمون", r"أكيد\s*\?", r"اكيد\s*\?", r"بجد\s*\?",
    r"ده\s*صح\s*\?", r"كلامك\s*صح", r"أضمن", r"اضمن",
    r"are\s*you\s*sure", r"is\s*that\s*true", r"really\s*\?", r"guaranteed",
)

_COMPILED = tuple(re.compile(pattern, re.IGNORECASE) for pattern in CERTAINTY_ASKS)

HINT = (
    "الطالب بيطلب تأكيد. ممنوع تدّعي يقين: ممنوع «أكيد» أو «مضمون» أو «١٠٠٪» "
    "من غير نتيجة أداة/مصدر في نفس الطلب. لو المعلومة من معرفتك، قول «على حد "
    "علمي» أو «مش متأكد» في أول الجملة، وقول له إزاي يتأكد بنفسه (الكتاب، "
    "صفحة رسمية، المدرس)."
)


def asks_certainty(text: str | None) -> bool:
    body = str(text or "")
    if not body.strip():
        return False
    return any(pattern.search(body) for pattern in _COMPILED)


def hint_for(text: str | None) -> str:
    return HINT if asks_certainty(text) else ""

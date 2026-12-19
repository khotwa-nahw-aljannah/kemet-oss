"""حارس الحساب: أي رقم في إجابة رياضية لازم يطلع من أداة، مش من دماغ الموديل."""

from __future__ import annotations

import re

MARKERS = ("احسب", "النسبة", "معامل", "معادلة", "جذر", "مفكوك", "قيمة", "يساوي",
           "أوجد", "اوجد", "اثبت", "برهن", "ناتج", "حلّل", "حلل", "بسّط", "بسط",
           "مشتقة", "اشتق", "تكامل", "محددة", "مصفوفة", "لوغاريتم", "متتابعة")

RULE = (
    "قاعدة الحساب (إلزامية): أي عملية حسابية في السؤال لازم تتنفّذ بأداة "
    "math.sandbox أو math.calc، والرقم اللي تكتبه في الرد لازم يكون نفس "
    "ناتج الأداة حرفيًا. ممنوع الحساب الذهني وممنوع تعديل الناتج. لو الأداة "
    "رفضت الصيغة، قول «الصيغة ناقصة» بدل ما تحسب من دماغك."
)


def looks_mathematical(question: str) -> bool:
    body = str(question or "")
    if not body.strip():
        return False
    has_number = bool(re.search(r"[0-9٠-٩]", body))
    return has_number and any(marker in body for marker in MARKERS)


def hint_for(question: str) -> str:
    return RULE if looks_mathematical(question) else ""

"""تنسيق الرد للطالب: أرقام عربية · خطوات كنقط · مصطلح إنجليزي بترجمة.

ثلاثة فحوص حتمية بتطلع ملاحظة واحدة لكل مشكلة، من غير إعادة كتابة الرد.
"""
from __future__ import annotations

import re

from app.brain import book_index

ARABIC_DIGIT = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
LATIN_DIGIT = re.compile(r"\d")
ARABIC_TEXT = re.compile(r"[\u0621-\u064A]")
SEQUENCE = re.compile(r"(?:^|\s)(\d+)[.)]\s")
LATIN_TERM = re.compile(r"\b[A-Za-z][A-Za-z\-]{2,}\b")
# مصطلحات إنجليزي مسموحة من غير ترجمة (أسماء أدوات/وحدات).
ALLOWED = {"ph", "dna", "rna", "hcl", "naoh", "ph", "kp", "kc", "ka", "kb"}


def arabic_digits(text: str) -> str:
    """تحويل الأرقام اللاتينية لعربية في نص عربي."""
    return LATIN_DIGIT.sub(lambda m: m.group(0).translate(ARABIC_DIGIT), str(text or ""))


# المعادلات والرموز الرياضية: أرقامها لاتينية بطبيعتها (LaTeX و«C(12,4)»)،
# فملاحظة «حوّلها لعربي» عليها إيجاب كاذب — اتشافت في ٤ ردود من ٥ في
# ١٦ ديسمبر ٢٠٢٦. بنستثني المسافة الرياضية من الفحص بدل ما نغيّر نص الرد.
MATH_SPAN = re.compile(
    r"\$[^$]*\$|\\\([^)]*\\\)|\\\[[^\]]*\\\]|\\[A-Za-z]+\{[^{}]*\}")


def needs_arabic_digits(text: str) -> bool:
    body = MATH_SPAN.sub(" ", str(text or ""))
    return bool(ARABIC_TEXT.search(body)) and bool(LATIN_DIGIT.search(body))


def prose_steps(text: str) -> bool:
    """خطوات متسلسلة في نص متصل بدل نقاط."""
    return len(SEQUENCE.findall(str(text or ""))) >= 2 and "\n" not in str(text or "")


def bare_terms(text: str) -> list[str]:
    """مصطلحات إنجليزي من غير ترجمة بين قوسين."""
    body = str(text or "")
    found = []
    for match in LATIN_TERM.finditer(body):
        word = match.group(0).lower()
        if word in ALLOWED:
            continue
        before = body[max(0, match.start() - 3):match.start()]
        after = body[match.end():match.end() + 3]
        # المصطلح متترجم لو بين قوسين: «(correlation)» أو «correlation)».
        if "(" in before or ")" in after:
            continue
        found.append(match.group(0))
    return found


def notes(reply: str) -> list[dict]:
    """ملاحظات التنسيق — واحدة لكل مشكلة."""
    out = []
    if needs_arabic_digits(reply):
        out.append({"kind": "digits", "text": "فيه أرقام لاتينية في رد عربي — اكتبها "
                                              "بالأرقام العربية (٠١٢٣)."})
    if prose_steps(reply):
        out.append({"kind": "steps", "text": "خطوات متسلسلة في سطر واحد — اعملها "
                                             "نقاط مرقّمة، خطوة في كل سطر."})
    terms = bare_terms(reply)
    if terms:
        out.append({"kind": "terms", "text": "مصطلح إنجليزي من غير ترجمة بين قوسين: "
                                             + " · ".join(sorted(set(terms))[:3])})
    return out

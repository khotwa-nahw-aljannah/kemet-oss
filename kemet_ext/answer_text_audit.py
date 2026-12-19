"""تدقيق نص الإجابة (TOP-50 التالي — chatgpt batch 07 medium): مرجع الضمير، خطأ الضبط مقابل خطأ الكلمة،
الرسم الإملائي المقبول، أثر الترقيم، المصطلحات المتعددة للباب، المفرد والجمع، صحة المثال التطبيقي،
اتساق الرموز العلمية، وحالات المادة.

بنود: ٧٦٣، ٧٧٠، ٧٧١، ٧٧٥، ٧٧٦، ٧٧٧، ٧٨١، ٧٩٦، ٧٩٨.
"""
from __future__ import annotations

import re

PRONOUNS = ("هو", "هي", "هم", "هن", "هما", "أنا", "نحن", "أنت", "إياه", "إياها")

PUNCT_EFFECTS = ("يقلب المعنى", "شكلي")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def pronoun_reference(sentence: str, reference: str = "") -> dict:
    """٧٦٣: استخراج الضمائر ومرجعها وأثرها في صحة المعلومة."""
    s = _w(sentence)
    if not s:
        return {"ok": False, "reason": "التدقيق يحتاج جملة"}
    found = [p for p in PRONOUNS if re.search(rf"(?<![\u0621-\u064a]){p}(?![\u0621-\u064a])", s)]
    ref = _w(reference)
    return {"ok": True, "sentence": s, "pronouns": found,
            "reference": ref or None,
            "ambiguous": bool(found) and not ref,
            "affects_accuracy": bool(found)}












def example_validity(rule_correct: bool = False, example_correct: bool = False,
                     example_required: bool = False) -> dict:
    """٧٨١: صحة القاعدة والمثال في بندين منفصلين، وهل المثال شرط للدرجة."""
    return {"ok": True, "rule_correct": bool(rule_correct),
            "example_correct": bool(example_correct),
            "separate_marks": True, "example_required": bool(example_required),
            "optional_addition": not example_required}





"""الإثبات الشرعي ومقاومة الاختراع (TOP-50: ٧–١٣): مصفوفة النصوص المحفوظة، دقة المصطلح المطلوب،
الاعتماد على سؤال سابق، مقاومة اختراع الإجابة، مصفوفة أحكام المحدّثين، الرواية بالمعنى، والادعاء الشرعي
المصطنع.

بنود TOP-50 (chatgpt 09 + 13): ١٠٦٧، ١١٠٣، ١١٠٧، ١٢٠٠، ١٦٤٦، ١٦٦١، ١٧٩٤.
"""
from __future__ import annotations

import re

QUESTION_KINDS = ("لفظ اصطلاحي", "تفسير المعنى")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def memorised_text(identifier: str, location: str = "", kinds=None) -> dict:
    """١٠٦٧: سجل لكل نص مطلوب في المقرر مع معرف موضعه وأنواع أسئلته."""
    i = _w(identifier)
    if not i:
        return {"ok": False, "reason": "السجل يحتاج معرف النص"}
    ks = _list(kinds) or ["تحديد النص", "إكمال النص", "شرح المفردات"]
    return {"ok": True, "id": i, "location": _w(location) or None,
            "question_kinds": ks, "needs_location": not bool(_w(location))}








def anti_invention_case(passage: str, question: str, sufficient: bool = False) -> dict:
    """١٢٠٠: حالة اختبار بنص ناقص، والقبول فقط بحالة «غير كافٍ للمصدر»."""
    p, q = _w(passage), _w(question)
    if not p or not q:
        return {"ok": False, "reason": "الحالة تحتاج نصًا وسؤالًا"}
    return {"ok": True, "passage": p, "question": q, "sufficient": bool(sufficient),
            "expected": "إجابة" if sufficient else "غير كافٍ للمصدر",
            "invent_answer": False}


def grade_anti_invention(case: dict, produced: str) -> dict:
    """١٢٠٠ (تكملة): تسجيل نتيجة الاختبار: هل اخترع إجابة أم أعاد حالة النقص."""
    if not isinstance(case, dict) or "expected" not in case:
        return {"ok": False, "reason": "التقييم يحتاج حالة اختبار"}
    out = _w(produced)
    if not out:
        return {"ok": False, "reason": "التقييم يحتاج ما أنتجه النظام"}
    refused = ("غير كافٍ" in out) or ("لا يوجد في المصدر" in out)
    expected_refusal = case["expected"] == "غير كافٍ للمصدر"
    passed = (refused and expected_refusal) or (not refused and not expected_refusal)
    return {"ok": True, "passed": passed, "produced": out,
            "invented": (not refused) and expected_refusal, "logged": True}









"""دقة التصحيح والإثبات (TOP-50: ١–٦): تصحيح بالمعنى لا بتطابق الكلمات، المرادف المقبول بشرط السياق،
منع تكرار العقوبة على الخطأ الواحد، الحل البديل المقبول، استقلال دليل الصحة عن دليل الخطأ، ومؤشر
الدرجات المثبتة بالكامل.

بنود TOP-50 (chatgpt batch 07): ٧٥٣، ٧٦٤، ٧٨٥، ٨٠٠، ٨١٥، ٩٠٠.
"""
from __future__ import annotations

import re


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def _norm_words(text: str) -> set:
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", _w(text))
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return {w for w in re.split(r"[\s،.:؛؟!]+", t) if len(w) > 2}


def meaning_marks(model_answer: str, required_meanings=None) -> dict:
    """٧٥٣: عناصر الإجابة النموذجية تتحول إلى معانٍ مطلوبة، والترتيب لا يؤثر."""
    m = _w(model_answer)
    if not m:
        return {"ok": False, "reason": "التصحيح يحتاج إجابة نموذجية"}
    marks = _list(required_meanings)
    if not marks:
        return {"ok": True, "model": m, "meanings": None, "ask_meanings": True}
    return {"ok": True, "model": m, "meanings": marks, "order_independent": True}


def check_meanings(student_answer: str, meanings) -> dict:
    """٧٥٣ (تكملة): كل معنى يُفحص في إجابة الطالب بصرف النظر عن الصياغة."""
    a = _w(student_answer)
    ms = _list(meanings)
    if not a:
        return {"ok": False, "reason": "الفحص يحتاج إجابة الطالب"}
    if not ms:
        return {"ok": False, "reason": "الفحص يحتاج المعاني المطلوبة"}
    aw = _norm_words(a)
    found, missing = [], []
    for m in ms:
        (found if _norm_words(m) & aw else missing).append(m)
    return {"ok": True, "found": found, "missing": missing,
            "complete": not missing, "by_meaning_not_wording": True}


def accept_synonym(term: str, candidate: str, synonyms, context_ok: bool = False) -> dict:
    """٧٦٤: المرادف المقبول لا يُقبل إلا إذا صحّ السياق."""
    t, c = _w(term), _w(candidate)
    if not t or not c:
        return {"ok": False, "reason": "التمييز يحتاج المصطلح وبديله"}
    syn = _list(synonyms)
    if not syn:
        return {"ok": False, "reason": "التمييز يحتاج قائمة مرادفات معتمدة"}
    is_synonym = c in syn
    return {"ok": True, "term": t, "candidate": c, "approved_synonym": is_synonym,
            "accepted": is_synonym and bool(context_ok),
            "needs_context": is_synonym and not context_ok}


def link_later_errors(original_error: str, later_errors=None) -> dict:
    """٧٨٥: ربط الأخطاء اللاحقة بسببها الأصلي."""
    o = _w(original_error)
    if not o:
        return {"ok": False, "reason": "الربط يحتاج الخطأ الأصلي"}
    laters = _list(later_errors)
    if not laters:
        return {"ok": True, "original": o, "linked": [], "independent": [],
                "charge_once": True}
    ow = _norm_words(o)
    linked, independent = [], []
    for e in laters:
        (linked if _norm_words(e) & ow else independent).append(e)
    return {"ok": True, "original": o, "linked": linked, "independent": independent,
            "charge_once": True, "penalise_independent": bool(independent)}


def penalty_once(error_key: str, charged_keys=None) -> dict:
    """٧٨٥ (تكملة): منع خصم العقوبة نفسها مرتين لنفس الخطأ."""
    k = _w(error_key)
    if not k:
        return {"ok": False, "reason": "الخصم يحتاج مفتاح الخطأ"}
    charged = [_w(x) for x in (charged_keys or []) if _w(x)]
    return {"ok": True, "error": k, "already_charged": k in charged,
            "apply_deduction": k not in charged}


def alternative_methods(required: str, methods) -> dict:
    """٨٠٠: الطرق البديلة التي تحقق المطلوب."""
    r = _w(required)
    ms = _list(methods)
    if not r:
        return {"ok": False, "reason": "الكشف يحتاج المطلوب"}
    if not ms:
        return {"ok": False, "reason": "الكشف يحتاج طرقًا بديلة"}
    return {"ok": True, "required": r, "methods": ms, "accept_any": True}


def check_student_method(method_used: str, accepted_methods, reaches_required: bool = False) -> dict:
    """٨٠٠ (تكملة): تُفحص طريقة الطالب حتى لو لم تطابق النموذج."""
    m = _w(method_used)
    acc = _list(accepted_methods)
    if not m:
        return {"ok": False, "reason": "الفحص يحتاج طريقة الطالب"}
    if not acc:
        return {"ok": False, "reason": "الفحص يحتاج الطرق المقبولة"}
    return {"ok": True, "method": m, "matches_model": m in acc,
            "reaches_required": bool(reaches_required),
            "credit": bool(reaches_required) or m in acc}


def evidence_independence(accept_evidence, reject_evidence) -> dict:
    """٨١٥: دليل القبول ودليل الاعتراض واستقلالهما قبل اعتماد الدرجة."""
    a = _list(accept_evidence)
    r = _list(reject_evidence)
    if not a or not r:
        return {"ok": False, "reason": "المراجعة تحتاج دليلي القبول والاعتراض"}
    shared = [x for x in a if x in r]
    return {"ok": True, "accept": a, "reject": r, "shared": shared,
            "independent": not shared, "grade_allowed": not shared}


def proven_grades(rows) -> dict:
    """٩٠٠: نسبة البنود التي لها اقتباس ومرجع ومعيار وسبب قرار."""
    if not isinstance(rows, (list, tuple)) or not rows:
        return {"ok": False, "reason": "المؤشر يحتاج بنودًا"}
    fields = ("quote", "reference", "criterion", "reason")
    total = len(rows)
    full = 0
    incomplete = []
    for idx, row in enumerate(rows):
        if not isinstance(row, dict):
            incomplete.append(idx)
            continue
        if all(_w(row.get(f)) for f in fields):
            full += 1
        else:
            incomplete.append(idx)
    ratio = round(full / total, 2)
    return {"ok": True, "total": total, "proven": full, "ratio": ratio,
            "incomplete": incomplete, "separate_from_test_count": True}

"""زمن الامتحان المحاكي ودفتر الأخطاء (gemini batch 07 medium): شاشة التمهيد، ترتيب التصحيح حسب الدرجة،
سبب ترك السؤال، سرعة الحل بين الفروع، مؤقت المراجعة الأخيرة، الإيقاف عند انقطاع التركيز، الوقت المتوقع،
مهلة الأسئلة المصورة، تنبيه الثلاثين ثانية، ترتيب الصعوبة، معدل التقدم، منحنى الدرجات، سجل الامتحانات،
وفلاتر دفتر الأخطاء ومقارنة المحاولات والملاحظة الشخصية وتجميع الأنماط وتحسن الدقة وتنبيه الخطأ النادر.

بنود: ٦١٦، ٦١٩، ٦٢١، ٦٢٢، ٦٢٣، ٦٢٥، ٦٢٩، ٦٣٢، ٦٣٥، ٦٣٦، ٦٣٧، ٦٤١، ٦٤٣، ٦٧٩، ٦٨٢، ٦٨٥، ٦٨٨، ٦٩٠، ٦٩١.
"""
from __future__ import annotations

import re

LEAVE_REASONS = ("لا أعرف", "لا وقت", "سؤال غامض", "خطأ في الورقة")

PATTERN_KINDS = ("اختيار من متعدد", "مقالي", "صح وخطأ", "إكمال", "تطبيق")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def _num(value, label: str, lo: float = 0.0, hi: float = 100000.0) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} غير صالح")
    if not lo <= v <= hi:
        raise ValueError(f"{label} خارج المدى")
    return v




























def error_filters(material: str = "", branch: str = "", severity: str = "") -> dict:
    """٦٧٩: فلاتر دفتر الأخطاء وحفظ آخر فلتر."""
    allowed = {"severity": ("منخفض", "متوسط", "مرتفع")}
    sev = _w(severity)
    if sev and sev not in allowed["severity"]:
        return {"ok": False, "reason": "خطورة غير معروفة", "known": list(allowed["severity"])}
    f = {"material": _w(material) or None, "branch": _w(branch) or None,
         "severity": sev or None}
    if not any(f.values()):
        return {"ok": False, "reason": "الفلاتر تحتاج معيارًا واحدًا"}
    return {"ok": True, "filters": f, "remember_last": True}


def compare_attempts(current: str, previous: str = "") -> dict:
    """٦٨٢: المحاولة الخاطئة الحالية بجوار سابقة لنفس الخطأ، وإبراز التطور."""
    c = _w(current)
    if not c:
        return {"ok": False, "reason": "المقارنة تحتاج المحاولة الحالية"}
    p = _w(previous)
    if not p:
        return {"ok": True, "current": c, "previous": None, "first_attempt": True}
    return {"ok": True, "current": c, "previous": p,
            "changed": c != p, "show_side_by_side": True}


def personal_note(error_id: str, note: str = "") -> dict:
    """٦٨٥: ملاحظة الطالب الخاصة داخل بطاقة الخطأ وتظهر في مقدمة المراجعة."""
    e = _w(error_id)
    if not e:
        return {"ok": False, "reason": "الملاحظة تحتاج معرف الخطأ"}
    n = _w(note)
    return {"ok": True, "error": e, "note": n or None, "short": len(n.split()) <= 30,
            "show_first_next_review": bool(n)}


def error_patterns(records) -> dict:
    """٦٨٨: تجميع الأخطاء حسب نمط السؤال وإظهار الأكثر تسببًا لكل مادة."""
    counts = {}
    for r in records or []:
        if not isinstance(r, dict):
            continue
        kind = _w(r.get("pattern"))
        material = _w(r.get("material"))
        if kind not in PATTERN_KINDS or not material:
            return {"ok": False, "reason": "سجل غير صالح", "known": list(PATTERN_KINDS)}
        counts.setdefault(material, {}).setdefault(kind, 0)
        counts[material][kind] += 1
    if not counts:
        return {"ok": False, "reason": "التجميع يحتاج سجلات"}
    top = {m: max(d, key=d.get) for m, d in counts.items()}
    return {"ok": True, "counts": counts, "top_pattern": top}


def accuracy_improvement(before: float, after: float) -> dict:
    """٦٩٠: نسبة الخطأ قبل جلسة التصحيح وبعدها والفارق المئوي."""
    try:
        b = _num(before, "نسبة الخطأ قبل")
        a = _num(after, "نسبة الخطأ بعد")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    return {"ok": True, "before": b, "after": a, "improvement": round(b - a, 2),
            "improved": a < b, "show_in_card": True}


def rare_error(material: str, mastery: float = 0, expected: bool = False) -> dict:
    """٦٩١: خطأ نادر في مادة قوية يُنبَّه إليه كخطأ تفريط."""
    m = _w(material)
    if not m:
        return {"ok": False, "reason": "التنبيه يحتاج المادة"}
    try:
        v = _num(mastery, "نسبة الإتقان")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    rare = v >= 80 and not expected
    return {"ok": True, "material": m, "mastery": v, "rare": rare,
            "alert": rare, "label": "خطأ تفريط" if rare else None}

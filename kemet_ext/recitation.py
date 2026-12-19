"""التسميع وتثبيت المحفوظ (gemini batch 07 medium): الحفظ العكسي، ربط البيت بالمعنى، الكلمات المتشابهة،
مؤقت التسميع، التسجيل الصوتي، الوقف والابتداء، ملء الفراغات، خطة تثبيت الأسبوع، ربط الأحكام بنصوصها،
أثر الخطأ الضبطي، استئناف المقطع، قاعدة التجويد، جولات المراجعة، والتسميع المتدرج.

بنود: ٦٩٩، ٧٠٢، ٧٠٣، ٧٠٤، ٧٠٧، ٧٠٩، ٧١١، ٧١٣، ٧١٦، ٧١٨، ٧٢٠، ٧٢٢، ٧٢٣، ٧٥٢.
"""
from __future__ import annotations

import re

WEAK_LETTERS = (("ب", "ت", "ث"), ("د", "ذ"), ("ر", "ز"), ("س", "ش"), ("ص", "ض"),
                ("ط", "ظ"), ("ع", "غ"), ("ف", "ق"), ("ن", "ت"))

Tajweed_RULES = ("إدغام", "إظهار", "إقلاب", "إخفاء", "مد", "وقف")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def _num(value, label: str, lo: float = 0.0) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} غير صالح")
    if v < lo:
        raise ValueError(f"{label} غير صالح")
    return v


def reverse_recall(text: str, start_phrase: str = "") -> dict:
    """٦٩٩: الانطلاق من وسط المقطع لقياس التمكن الحقيقي."""
    t = _w(text)
    if not t:
        return {"ok": False, "reason": "الاختبار يحتاج نصًا محفوظًا"}
    s = _w(start_phrase)
    if not s:
        words = t.split()
        if len(words) < 3:
            return {"ok": False, "reason": "النص أقصر من أن يُختبر من وسطه"}
        s = words[len(words) // 2]
    if s not in t:
        return {"ok": False, "reason": "عبارة البداية غير موجودة في النص"}
    return {"ok": True, "start": s, "mid_text_start": t.split().index(s) > 0,
            "measure_speed_and_accuracy": True}




























def graded_recitation(attempt: int = 1) -> dict:
    """٧٥٢: تلميحات أقل مع تكرار المحاولة، وتسميع بلا تلميح عند تحسن الاستدعاء."""
    try:
        n = int(attempt)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "رقم المحاولة غير صالح"}
    if n < 1:
        return {"ok": False, "reason": "رقم المحاولة غير صالح"}
    hints = max(0, 3 - n)
    return {"ok": True, "attempt": n, "hints": hints,
            "no_hints": hints == 0, "reduce_each_try": True}

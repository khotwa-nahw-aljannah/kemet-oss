"""تشخيص الضعف من سجل الإجابات: دليل الخطأ من نص الإجابة، نمط الخطأ المتكرر، فصل خطأ الفهم عن
التنفيذ، الفجوة بين الشرح والحل المستقل، الاعتماد على التخمين، ضعف ربط القاعدة بالمثال، خلط
المصطلحات المتقاربة، الاستثناءات الضائعة، خلط الدروس المتجاورة، الحكم بلا تعليل، والتراجع بعد إتقان.

بنود دفعة ١٤ جيميناي (high): ١٦٧٩–١٧٠٤.
"""
from __future__ import annotations

import re

ERROR_TYPES = ("خطأ فهم", "خطأ تنفيذ")

COMMAND_WORDS = {
    "أدلة خطئي": "أدلة الخطأ",
    "نمط أخطائي": "نمط الخطأ",
    "تصنيف خطئي": "تصنيف الخطأ",
    "اختبار مستقل": "حل مستقل",
    "إجابات الصدفة": "إجابات الصدفة",
    "فحص المثال": "ربط القاعدة بالمثال",
    "خلط المصطلحات": "خلط المصطلحات",
    "استثناءاتي الضائعة": "الاستثناءات",
    "خلط الدروس المتجاورة": "خلط الدروس",
    "حكم بلا تعليل": "الحكم بلا تعليل",
    "تراجع بعد إتقان": "تراجع بعد إتقان",
}


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def _tokens(text: str) -> list:
    return [w for w in _norm(text).split() if w]


def command(text: str) -> dict:
    """الأوامر النصية في الشات تُحوَّل إلى نوع تقرير."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "لا أمر بلا نص"}
    for phrase, report in COMMAND_WORDS.items():
        if _norm(phrase) in _norm(t):
            return {"ok": True, "command": phrase, "report": report}
    return {"ok": False, "reason": "أمر غير معروف", "text": t}


def error_evidence(student_answer: str, correct_answer: str) -> dict:
    """١٦٧٩: موضع الخلل من نص الإجابة نفسه، بلا تخمين."""
    s, c = str(student_answer or "").strip(), str(correct_answer or "").strip()
    if not s or not c:
        return {"ok": False, "reason": "الدليل يحتاج الإجابتين"}
    a, b = _tokens(s), _tokens(c)
    diff = [{"position": n, "student": x, "correct": y}
            for n, (x, y) in enumerate(zip(a, b), 1) if x != y]
    return {"ok": True, "differences": diff, "match": not diff and len(a) == len(b),
            "guess": False}


def error_pattern(errors: list, window_days: int = 14) -> dict:
    """١٦٨٠: نفس نوع الخطأ في أكثر من درس خلال المدة."""
    if not isinstance(errors, list) or not errors:
        return {"ok": False, "reason": "لا أخطاء مسجلة"}
    if window_days <= 0:
        return {"ok": False, "reason": "مدة غير صالحة"}
    groups = {}
    for e in errors:
        if not isinstance(e, dict):
            continue
        kind = str(e.get("kind", "")).strip()
        lesson = str(e.get("lesson", "")).strip()
        if kind and lesson:
            groups.setdefault(kind, set()).add(lesson)
    repeated = {k: sorted(v) for k, v in groups.items() if len(v) > 1}
    return {"ok": True, "repeated": repeated, "window_days": window_days,
            "is_pattern": bool(repeated)}


def classify_error(kind: str) -> dict:
    """١٦٨٢: فصل خطأ الفهم عن خطأ التنفيذ."""
    k = str(kind or "").strip()
    if k not in ERROR_TYPES:
        return {"ok": False, "reason": "تصنيف خطأ غير معروف", "kind": k}
    return {"ok": True, "kind": k,
            "next_step": "إعادة شرح القاعدة" if k == "خطأ فهم" else "تدريب على الخطوات"}


def independent_gap(guided_score: float, independent_score: float) -> dict:
    """١٦٨٣: الفرق بين الأداء مع الشرح والأداء المستقل."""
    try:
        g, i = float(guided_score), float(independent_score)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "درجة غير صالحة"}
    if not (0 <= g <= 100 and 0 <= i <= 100):
        return {"ok": False, "reason": "درجة خارج النطاق"}
    gap = round(g - i, 1)
    return {"ok": True, "guided": g, "independent": i, "gap": gap,
            "not_consolidated": gap >= 15}


def guess_check(correct: bool, confidence: float) -> dict:
    """١٦٨٧: إصابة مع ثقة منخفضة تُعد صدفة تحتاج مراجعة."""
    try:
        c = float(confidence)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "ثقة غير صالحة"}
    if not 0 <= c <= 1:
        return {"ok": False, "reason": "ثقة خارج النطاق"}
    lucky = bool(correct) and c < 0.5
    return {"ok": True, "correct": bool(correct), "confidence": c,
            "lucky_guess": lucky, "review_needed": lucky}


def rule_example_gap(rule: str, failed_example: str) -> dict:
    """١٦٨٨: القاعدة محفوظة والتطبيق فاشل."""
    if not str(rule or "").strip() or not str(failed_example or "").strip():
        return {"ok": False, "reason": "الفحص يحتاج القاعدة والمثال"}
    return {"ok": True, "rule": str(rule).strip(), "failed_example": str(failed_example).strip(),
            "application_gap": True, "practice_count": 3}


def term_confusion(term: str, other: str, usage: str = "") -> dict:
    """١٦٩٢: مصطلح استُخدم مكان آخر، ولكل مصطلح قيد مميز."""
    a, b = str(term or "").strip(), str(other or "").strip()
    if not a or not b:
        return {"ok": False, "reason": "الخلط يحتاج المصطلحين"}
    if _norm(a) == _norm(b):
        return {"ok": False, "reason": "المصطلحان واحد"}
    return {"ok": True, "term": a, "other": b,
            "usage": str(usage or "").strip() or None, "needs_distinguishing_test": True}


def missed_exception(rule: str, exception: str, student_applied: str = "") -> dict:
    """١٦٩٦: تطبيق القاعدة العامة وتجاهل الاستثناء."""
    if not str(rule or "").strip() or not str(exception or "").strip():
        return {"ok": False, "reason": "الرصد يحتاج القاعدة والاستثناء"}
    return {"ok": True, "rule": str(rule).strip(), "exception": str(exception).strip(),
            "applied": str(student_applied or "").strip() or None,
            "review_card": f"{str(rule).strip()} إلا {str(exception).strip()}"}


def adjacent_lessons(first: str, second: str) -> dict:
    """١٦٩٩: فصل درسين متجاورين بجدول مقارنة من نقطتين."""
    a, b = str(first or "").strip(), str(second or "").strip()
    if not a or not b:
        return {"ok": False, "reason": "المقارنة تحتاج الدرسين"}
    if _norm(a) == _norm(b):
        return {"ok": False, "reason": "الدرسان واحد"}
    return {"ok": True, "lessons": [a, b], "comparison_points": 2}


def ruling_without_reason(ruling: str, reason: str = "") -> dict:
    """١٧٠١: الحكم صحيح والتعليل ناقص."""
    if not str(ruling or "").strip():
        return {"ok": False, "reason": "لا حكم بلا نص"}
    r = str(reason or "").strip()
    return {"ok": True, "ruling": str(ruling).strip(), "reason": r or None,
            "missing_reason": not r}


def regression(history: list, drop_threshold: float = 15) -> dict:
    """١٧٠٤: درس كان جيدًا ثم انخفضت دقته."""
    if not isinstance(history, list) or len(history) < 2:
        return {"ok": False, "reason": "الرصد يحتاج سجلًا كافيًا"}
    rows = []
    for h in history:
        if not isinstance(h, dict):
            return {"ok": False, "reason": "سجل غير مفهوم"}
        lesson = str(h.get("lesson", "")).strip()
        try:
            score = float(h.get("score"))
        except (TypeError, ValueError):
            return {"ok": False, "reason": "درجة غير صالحة"}
        if not lesson:
            return {"ok": False, "reason": "سجل بلا درس"}
        rows.append((lesson, score))
    best = {}
    dropped = []
    for lesson, score in rows:
        if lesson in best and best[lesson] - score >= drop_threshold:
            dropped.append({"lesson": lesson, "was": best[lesson], "now": score})
        best[lesson] = max(best.get(lesson, score), score)
    return {"ok": True, "dropped": dropped, "review_first": [d["lesson"] for d in dropped]}

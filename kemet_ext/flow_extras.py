"""سلوكيات تدفق صغيرة: بوابة الخصم عند اختلاف التعبير، استكمال الرفع بعد انقطاع،
وإغلاق سلسلة الامتحانات بوقفة تقييم هادئة.

بنود: ChatGPT-07/754، Gemini-07/754، Gemini-09/1061.
"""
from __future__ import annotations

import re


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def grading_expression_gate(student_answer: str, model_answer: str,
                            same_meaning: bool = False, reason: str = "") -> dict:
    """ChatGPT-07/754: ممنوع خصم درجة لمجرد اختلاف أسلوب التعبير لو المعنى واحد."""
    s, m = _w(student_answer), _w(model_answer)
    if not s or not m:
        return {"ok": False, "verdict": "محتاج إجابة الطالب والإجابة النموذجية"}
    if s == m:
        return {"ok": True, "deduct": False, "same_meaning": True, "verdict": "الإجابة مطابقة"}
    if same_meaning:
        return {"ok": True, "deduct": False, "same_meaning": True, "reason": _w(reason),
                "verdict": "المعنى واحد والتعبير مختلف — ممنوع الخصم"}
    return {"ok": True, "deduct": None, "same_meaning": False, "reason": _w(reason),
            "rule": "لو مش متأكد إن المعنى مختلف، ما تخصمش — راجع بالمقارنة",
            "verdict": "المعنى مختلف ظاهريًا — الخصم محتاج مقارنة موثقة"}


def resume_upload(total_chunks: int, done_chunks) -> dict:
    """Gemini-07/754: استكمال الرفع بعد انقطاع الشبكة من آخر جزء اتسلّم."""
    try:
        total = int(total_chunks)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الأجزاء لازم رقم"}
    if total < 1:
        return {"ok": False, "verdict": "عدد الأجزاء لازم موجب"}
    done = sorted({int(c) for c in (done_chunks or []) if str(c).strip().isdigit()})
    bad = [c for c in done if not 1 <= c <= total]
    if bad:
        return {"ok": False, "verdict": f"أجزاء بره النطاق: {bad}"}
    remaining = [c for c in range(1, total + 1) if c not in done]
    return {"ok": True, "total": total, "done": len(done), "remaining": remaining,
            "resume_from": remaining[0] if remaining else None,
            "verdict": ("الرفع كامل" if not remaining
                        else f"يستكمل من الجزء {remaining[0]} — مش من الأول")}


def exam_series_close(exams_done: int, expected: int, feelings=None) -> dict:
    """Gemini-09/1061: إغلاق سلسلة الامتحانات بوقفة تقييم هادئة وشعور بالإنجاز."""
    try:
        d, e = int(exams_done), int(expected)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الامتحانات لازم أرقام"}
    if e < 1 or d < 0:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    fs = [_w(f) for f in (feelings or []) if _w(f)]
    if d < e:
        return {"ok": True, "closed": False, "left": e - d,
                "verdict": f"فاضل {e - d} امتحان — الوقفة بعد آخر واحد"}
    return {"ok": True, "closed": True, "feelings": fs,
            "pause": ["٣ أسئلة: إيه اللي كان أحسن؟ إيه اللي تعبك؟ إيه اللي هتعمله غير كده؟",
                      "مجهود السلسلة اتسجّل", "راحة قبل خطة الجاي"],
            "verdict": "السلسلة خلصت — وقفة تقييم هادئة قبل أي كلام عن النتيجة"}

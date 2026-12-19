"""تحليل الأداء بعد النماذج (gemini batch 09 high): الدقة مقابل السرعة، أسئلة الفهم العميق، الكلمات
المفصلية، أنواع الأخطاء، القيود المستخرجة من نص السؤال، كشف المغالطة، ضبط وقت السؤال، التعامل مع نتيجة
غير مرضية، وقائمة مستلزمات يوم الامتحان.

بنود: ٩٨٥، ٩٨٦، ٩٨٧، ٩٩٠، ٩٩٣، ٩٩٨، ٩٩٩، ١٠٢٦، ١٠٣٣.

البنود ١٠٠٣، ١٠٠٤، ١٠٠٦، ١٠٠٧، ١٠٠٨، ١٠١٢، ١٠١٣، ١٠١٦، ١٠١٩، ١٠٢٠، ١٠٣٠، ١٠٣١ مغطاة في `grade_math`
و`aqeedah_timeplan` ولا تحتاج دوال ثانية.
"""
from __future__ import annotations

import re

ERROR_TYPES = ("نسيان معلومة", "خلط بين متشابهين", "خطأ قراءة السؤال")

TIME_SINKS = ("التفكير", "الصياغة", "التردد")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def accuracy_vs_speed(attempts) -> dict:
    """٩٨٥: نسبة الدقة والزمن في كل نموذج، وأين يضيع الوقت."""
    rows = []
    for a in attempts or []:
        if not isinstance(a, dict):
            continue
        model = _w(a.get("model"))
        if not model:
            continue
        try:
            acc = float(a.get("accuracy"))
            minutes = float(a.get("minutes"))
        except (TypeError, ValueError):
            return {"ok": False, "reason": "قيمة غير صالحة"}
        sink = _w(a.get("time_sink"))
        if sink and sink not in TIME_SINKS:
            return {"ok": False, "reason": "موضع ضياع وقت غير معروف",
                    "known": list(TIME_SINKS)}
        rows.append({"model": model, "accuracy": acc, "minutes": minutes,
                     "time_sink": sink or None})
    if not rows:
        return {"ok": False, "reason": "القياس يحتاج نماذج"}
    total = sum(r["minutes"] for r in rows)
    per_minute = round(sum(r["accuracy"] for r in rows) / total, 3) if total else None
    sinks = [r["time_sink"] for r in rows if r["time_sink"]]
    main_sink = max(set(sinks), key=sinks.count) if sinks else None
    return {"ok": True, "rows": rows, "accuracy_per_minute": per_minute,
            "main_time_sink": main_sink}


def deep_understanding_set(questions) -> dict:
    """٩٨٦: عزل الأسئلة التطبيقية والاستنتاجية، وشرح الفكرة بكلمات الطالب أولًا."""
    rows = []
    for q in questions or []:
        if isinstance(q, dict):
            text = _w(q.get("question"))
            kind = _w(q.get("kind"))
        else:
            text, kind = _w(q), ""
        if text and kind in ("تطبيقي", "استنتاجي"):
            rows.append({"question": text, "kind": kind})
    if not rows:
        return {"ok": False, "reason": "التدريب يحتاج أسئلة تطبيقية أو استنتاجية"}
    return {"ok": True, "questions": rows, "explain_in_own_words_first": True,
            "separate_from_memorisation": True}








def spot_distortion(statement: str, wrong_word: str = "", fix: str = "") -> dict:
    """٩٩٨: كشف الكلمة أو القيد الذي جعل العبارة خاطئة وتصويبه."""
    s = _w(statement)
    if not s:
        return {"ok": False, "reason": "الاختبار يحتاج عبارة"}
    w = _w(wrong_word)
    if w and w not in s:
        return {"ok": False, "reason": "الكلمة المحددة غير موجودة في العبارة"}
    return {"ok": True, "statement": s, "wrong_word": w or None,
            "fix": _w(fix) or None, "ask_student": not bool(w)}




def handle_bad_result(result: float = 0, two_points=None) -> dict:
    """١٠٢٦: تحليل هادئ بلا لوم، وخطوات عملية لنقطتين فقط اليوم."""
    try:
        r = float(result)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "النتيجة غير صالحة"}
    if r < 0 or r > 100:
        return {"ok": False, "reason": "النتيجة خارج المدى"}
    pts = _list(two_points)[:2]
    return {"ok": True, "result": r, "calm": True, "no_blame": True,
            "steps_today": pts, "max_points": 2}



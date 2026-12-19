"""منحنى النسيان: لكل مادة ولكل درس ولكل نوع سؤال، وثقته، والفواصل الفعلية، والتراجع المفاجئ، وتذبذب
الأداء مقابل النسيان، والعتبة الشخصية، والفاصل الآمن، وفاصل استقرار الحفظ، والتحديث بعد كل استرجاع.

بنود دفعة ١٥ chatgpt (high): ١٩٩٦–٢٠١٣.
"""
from __future__ import annotations

import re

SCOPE_KINDS = ("مادة", "درس", "نوع سؤال")

MIN_ATTEMPTS = 4


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def _score(value, label: str = "درجة") -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} غير صالحة")
    if not 0 <= v <= 100:
        raise ValueError(f"{label} خارج النطاق")
    return v


def decay_curve(scope: str, kind: str, attempts: list) -> dict:
    """١٩٩٦–١٩٩٨: منحنى مستقل لكل مادة أو درس أو نوع سؤال من بيانات الطالب وحده."""
    if not str(scope or "").strip():
        return {"ok": False, "reason": "المنحنى يحتاج اسمه"}
    k = str(kind or "").strip()
    if k not in SCOPE_KINDS:
        return {"ok": False, "reason": "نطاق منحنى غير معروف", "kind": k}
    rows = []
    for a in attempts or []:
        if not isinstance(a, dict):
            return {"ok": False, "reason": "محاولة غير مفهومة"}
        try:
            gap = float(a.get("gap_days"))
            score = _score(a.get("score"))
        except (TypeError, ValueError):
            return {"ok": False, "reason": "بيانات محاولة غير صالحة"}
        if gap < 0:
            return {"ok": False, "reason": "فاصل سالب"}
        rows.append((gap, score))
    if not rows:
        return {"ok": False, "reason": "لا محاولات مسجلة"}
    rows.sort()
    loss = round((rows[0][1] - rows[-1][1]) / max(rows[-1][0] - rows[0][0], 1), 2)
    return {"ok": True, "scope": str(scope).strip(), "kind": k, "attempts": len(rows),
            "loss_per_day": loss, "mixed_with_others": False}


def curve_confidence(attempts_count, min_attempts: int = MIN_ATTEMPTS) -> dict:
    """٢٠٠٠: موثوقية التقدير بحسب عدد المحاولات المستقلة."""
    try:
        n, m = int(attempts_count), int(min_attempts)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد غير صالح"}
    if n < 0 or m <= 0:
        return {"ok": False, "reason": "عدد غير صالح"}
    reliable = n >= m
    return {"ok": True, "attempts": n, "reliable": reliable,
            "level": "موثوق" if reliable else "مبدئي",
            "strong_customisation": reliable}


def actual_interval(planned_days, actual_days) -> dict:
    """٢٠٠١: الزمن الفعلي بين المحاولات لا الموعد النظري."""
    try:
        p, a = float(planned_days), float(actual_days)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "فاصل غير صالح"}
    if p < 0 or a < 0:
        return {"ok": False, "reason": "فاصل سالب"}
    return {"ok": True, "planned": p, "actual": a,
            "uses_actual": True, "drift": round(a - p, 1)}


def sudden_drop(last_score, personal_range: float, threshold: float = 15) -> dict:
    """٢٠٠٥: الانخفاض المفاجئ يستدعي مراجعة تشخيصية قصيرة لا تعديل الجدول كله."""
    try:
        s = _score(last_score)
        r = float(personal_range)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "بيانات غير صالحة"}
    if r < 0:
        return {"ok": False, "reason": "مدى غير صالح"}
    drop = r - s
    trigger = drop >= threshold
    return {"ok": True, "score": s, "range": r, "drop": round(drop, 1),
            "diagnostic_review": trigger, "change_whole_schedule": False}


def wobble_vs_decay(history: list) -> dict:
    """٢٠٠٦: خطأ منفرد لا يخفض مستوى الإتقان إذا عادت النتائج لطبيعتها."""
    scores = []
    for s in history or []:
        try:
            scores.append(_score(s))
        except ValueError as exc:
            return {"ok": False, "reason": str(exc)}
    if len(scores) < 3:
        return {"ok": False, "reason": "الحكم يحتاج ثلاث محاولات على الأقل"}
    worst = min(scores)
    rest = sorted(scores)[1:]
    recovered = all(s >= worst + 15 for s in rest)
    single_dip = recovered and scores.index(worst) not in (0, len(scores) - 1)
    return {"ok": True, "scores": scores, "wobble": single_dip,
            "lower_mastery": not single_dip}


def personal_threshold(accepted_level, history: list) -> dict:
    """٢٠٠٧: المدة التي يبقى فيها العنصر فوق مستوى الإتقان المقبول."""
    try:
        level = _score(accepted_level, "مستوى مقبول")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    rows = []
    for h in history or []:
        if not isinstance(h, dict):
            return {"ok": False, "reason": "سجل غير مفهوم"}
        try:
            gap = float(h.get("gap_days"))
            score = _score(h.get("score"))
        except (TypeError, ValueError):
            return {"ok": False, "reason": "بيانات غير صالحة"}
        rows.append((gap, score))
    if not rows:
        return {"ok": False, "reason": "لا سجل للمحاولات"}
    above = [g for g, s in rows if s >= level]
    below = [g for g, s in rows if s < level]
    return {"ok": True, "accepted": level,
            "longest_above": max(above) if above else None,
            "first_below": min(below) if below else None}


def safe_interval(min_success, history: list) -> dict:
    """٢٠١١: موعد قبل النقطة التي يظهر عندها تراجع متكرر."""
    try:
        m = _score(min_success, "حد أدنى")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    drops = []
    for h in history or []:
        if not isinstance(h, dict):
            continue
        try:
            gap = float(h.get("gap_days"))
            score = _score(h.get("score"))
        except (TypeError, ValueError):
            return {"ok": False, "reason": "بيانات غير صالحة"}
        if score < m:
            drops.append(gap)
    if not drops:
        return {"ok": True, "safe_days": None, "no_drop_recorded": True}
    safe = max(0.0, min(drops) * 0.8)
    return {"ok": True, "safe_days": round(safe, 1), "no_drop_recorded": False}


def stability_interval(successes: list, min_spaced: int = 2) -> dict:
    """٢٠١٢: الفاصل الطويل يحتاج نجاحات متباعدة، لا نجاحين في جلسة واحدة."""
    if not isinstance(successes, list) or len(successes) < 2:
        return {"ok": False, "reason": "الفاصل يحتاج نجاحين على الأقل"}
    gaps = []
    for s in successes:
        if not isinstance(s, dict):
            return {"ok": False, "reason": "محاولة غير مفهومة"}
        try:
            gaps.append(float(s.get("gap_days")))
        except (TypeError, ValueError):
            return {"ok": False, "reason": "فاصل غير صالح"}
    spaced = sum(1 for g in gaps if g >= 1)
    long_interval = spaced >= min_spaced and gaps == sorted(gaps)
    return {"ok": True, "spaced_successes": spaced, "long_interval": long_interval,
            "same_session_counts": False}


def update_after_retrieval(record: dict, score, gap_days, date: str = "") -> dict:
    """٢٠١٣: التحديث بأحدث نتيجة مع الاحتفاظ بسجل التغييرات."""
    if not isinstance(record, dict):
        return {"ok": False, "reason": "السجل غير مفهوم"}
    try:
        s = _score(score)
        g = float(gap_days)
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    if g < 0:
        return {"ok": False, "reason": "فاصل سالب"}
    history = list(record.get("history") or [])
    history.append({"score": s, "gap_days": g, "date": str(date or "").strip() or None})
    next_gap = round(max(1.0, g * (1.6 if s >= 80 else (1.0 if s >= 60 else 0.6))), 1)
    return {"ok": True, "history": history, "next_gap_days": next_gap,
            "keeps_history": True}

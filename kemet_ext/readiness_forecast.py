"""الثقة والتوقع والجاهزية (TOP-50: ١٤–٢١): متى يكون التوقع غير كافٍ لقرار، ترتيب الدروس بوزن الخطأ،
عبارة «مش كفاية أحكم» عند نقص الأدلة، نطاق الثقة في توقع الدرجة، الفارق بين الثقة الذاتية والنتيجة،
كفاءة المراجعة لكل دقيقة، الذاكرة طويلة المدى للمقرر، والجاهزية التراكمية للامتحان.

بنود TOP-50: ١٧٣٧، ١٧٥٩، ١٧٩٨، ١٨٠٧، ١٨٠٩، ٢٠٦٥، ٢٠٧٩، ٢٠٩٥.
"""
from __future__ import annotations

import re

INSUFFICIENT_PHRASE = "مش كفاية أحكم"
MIN_ATTEMPTS = 3


def _num(value, label: str, lo: float = 0.0, hi: float = 100.0) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} غير صالح")
    if not lo <= v <= hi:
        raise ValueError(f"{label} خارج المدى")
    return v








def confidence_range(scores, factors=None) -> dict:
    """١٨٠٧: حد أدنى وأعلى متوقع للدرجة، والعوامل التي توسّع الفارق."""
    try:
        vals = [_num(s, "درجة") for s in (scores or [])]
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    if not vals:
        return {"ok": False, "reason": "النطاق يحتاج نتائج سابقة"}
    low, high = min(vals), max(vals)
    spread = round(high - low, 2)
    fs = [str(f).strip() for f in (factors or []) if str(f).strip()]
    return {"ok": True, "low": low, "high": high, "spread": spread,
            "wide": spread > 15, "widening_factors": fs,
            "label_as_forecast": True}


def self_confidence_gap(estimated, actual) -> dict:
    """١٨٠٩: الفارق بين الثقة الذاتية والنتيجة الفعلية، والدرس الذي يبدأ به."""
    rows = []
    for e, a in zip(estimated or [], actual or []):
        if not isinstance(e, dict):
            continue
        lesson = str(e.get("lesson") or "").strip()
        if not lesson:
            continue
        try:
            est = _num(e.get("confidence"), "الثقة")
            act = _num(a.get("score") if isinstance(a, dict) else a, "النتيجة")
        except ValueError:
            return {"ok": False, "reason": "قيمة غير صالحة"}
        rows.append({"lesson": lesson, "gap": round(est - act, 2)})
    if not rows:
        return {"ok": False, "reason": "المقارنة تحتاج تقديرًا ونتيجة"}
    over = [r for r in rows if r["gap"] >= 20]
    return {"ok": True, "rows": rows, "overconfident": over,
            "start_with": over[0]["lesson"] if over else None}




def long_term_memory(retention_samples) -> dict:
    """٢٠٧٩: الاحتفاظ بين الوحدات القديمة والحديثة عبر فترات مختلفة."""
    rows = []
    for s in retention_samples or []:
        if not isinstance(s, dict):
            continue
        unit = str(s.get("unit") or "").strip()
        if not unit:
            continue
        try:
            r = _num(s.get("retention"), "الاحتفاظ")
            days = _num(s.get("days"), "الأيام", 0, 3650)
        except ValueError:
            return {"ok": False, "reason": "قيمة غير صالحة"}
        rows.append({"unit": unit, "retention": r, "days": days})
    if len(rows) < 2:
        return {"ok": False, "reason": "المؤشر يحتاج عينتين على الأقل"}
    old = [r for r in rows if r["days"] >= 30]
    new = [r for r in rows if r["days"] < 30]
    avg = lambda xs: round(sum(x["retention"] for x in xs) / len(xs), 2) if xs else None
    return {"ok": True, "samples": len(rows), "old_avg": avg(old), "new_avg": avg(new),
            "drop": (round(avg(old) - avg(new), 2) if old and new else None)}



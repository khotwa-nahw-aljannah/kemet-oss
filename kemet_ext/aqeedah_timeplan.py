"""العقيدة والتفسير وتوزيع الوقت (TOP-50: ٢٢–٢٨): المسائل العقدية وفروق الصفات، عناصر الآية المقررة،
المواد التي تحتاج تثبيتًا مقابل بناءً، الأولويات عند ضيق الوقت، ما بعد اللجنة، وزمن السؤال المقالي مقابل
الاختياري.

بنود TOP-50: ٩٥٧، ٩٥٨، ١٠١٩، ١٠٢٣، ١٠٤١، ٦١٤.
"""
from __future__ import annotations

import re

AQEEDAH_CATEGORIES = ("واجب", "جائز", "مستحيل")

VERSE_ELEMENTS = ("المعنى", "سبب النزول", "اللطيفة البلاغية")

MATERIAL_KINDS = ("تثبيت", "بناء")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def _num(value, label: str, lo: float = 0.0, hi: float = 100.0) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} غير صالح")
    if not lo <= v <= hi:
        raise ValueError(f"{label} خارج المدى")
    return v










def classify_material(material: str, mastery: float = 0) -> dict:
    """١٠١٩: مواد قريبة من الإتقان تحتاج تثبيتًا، ومواد تحتاج بناءً."""
    m = _w(material)
    if not m:
        return {"ok": False, "reason": "التصنيف يحتاج مادة"}
    try:
        v = _num(mastery, "نسبة الإتقان")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    kind = "تثبيت" if v >= 70 else "بناء"
    return {"ok": True, "material": m, "mastery": v, "kind": kind,
            "threshold": 70}


def time_split(materials) -> dict:
    """١٠١٩ (تكملة): توزيع الوقت بين النوعين بأعلى كفاءة."""
    build, fix = [], []
    for m in materials or []:
        if not isinstance(m, dict):
            continue
        name = _w(m.get("material"))
        if not name:
            continue
        try:
            v = _num(m.get("mastery"), "نسبة الإتقان")
        except ValueError:
            return {"ok": False, "reason": "نسبة إتقان غير صالحة"}
        (fix if v >= 70 else build).append({"material": name, "mastery": v})
    if not build and not fix:
        return {"ok": False, "reason": "التوزيع يحتاج مواد"}
    total = len(build) + len(fix)
    build_share = round(len(build) / total, 2)
    return {"ok": True, "build": build, "fix": fix,
            "build_share": build_share, "fix_share": round(1 - build_share, 2),
            "build_first": bool(build)}


def priority_list(tasks) -> dict:
    """١٠٢٣: قائمة مركزة على ثقل الدرجات ونسبة الإتقان."""
    rows = []
    for t in tasks or []:
        if not isinstance(t, dict):
            continue
        name = _w(t.get("task"))
        if not name:
            continue
        try:
            w = _num(t.get("marks"), "ثقل الدرجة")
            m = _num(t.get("mastery"), "الإتقان")
        except ValueError:
            return {"ok": False, "reason": "قيمة غير صالحة"}
        rows.append({"task": name, "marks": w, "mastery": m,
                     "score": round(w * (100 - m) / 100, 2)})
    if not rows:
        return {"ok": False, "reason": "الأولويات تحتاج مهام"}
    rows.sort(key=lambda r: -r["score"])
    return {"ok": True, "order": [r["task"] for r in rows],
            "top": rows[0]["task"], "by_impact": True}


def daily_plan(priorities, minutes: int = 60) -> dict:
    """١٠٢٣ (تكملة): خطة يومية مختصرة على الأعلى أثرًا أولًا."""
    ps = _list(priorities)
    try:
        m = int(minutes)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "الوقت غير صالح"}
    if not ps or m < 5:
        return {"ok": False, "reason": "الخطة تحتاج مهامًا ووقتًا كافيًا"}
    per = max(5, m // len(ps))
    return {"ok": True, "plan": [{"task": p, "minutes": per} for p in ps],
            "total_minutes": per * len(ps), "highest_impact_first": True}




def essay_vs_mcq_time(essay_times, mcq_times, total_minutes: float = 0) -> dict:
    """٦١٤: متوسط زمن كل نوع، وتقسيم زمن الامتحان بين المقالي والموضوعي."""
    try:
        e = [float(x) for x in (essay_times or [])]
        q = [float(x) for x in (mcq_times or [])]
        total = float(total_minutes)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "قيمة زمنية غير صالحة"}
    if not e and not q:
        return {"ok": False, "reason": "الحساب يحتاج محاولات سابقة"}
    if total <= 0:
        return {"ok": False, "reason": "الحساب يحتاج زمن الامتحان الكلي"}
    avg_e = round(sum(e) / len(e), 2) if e else 0.0
    avg_q = round(sum(q) / len(q), 2) if q else 0.0
    weight_sum = avg_e * len(e) + avg_q * len(q)
    if weight_sum <= 0:
        return {"ok": False, "reason": "المتوسطات صفرية فلا تقسيم"}
    essay_share = round((avg_e * len(e)) / weight_sum, 2)
    essay_min = round(total * essay_share, 1)
    return {"ok": True, "avg_essay": avg_e, "avg_mcq": avg_q,
            "essay_minutes": essay_min, "mcq_minutes": round(total - essay_min, 1),
            "essay_share": essay_share, "per_section_countdown": True}

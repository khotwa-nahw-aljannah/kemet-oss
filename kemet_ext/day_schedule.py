"""تنظيم اليوم الدراسي (chatgpt batch 03 medium): مخطط اليوم، حساب الوقت الضائع، مخطط
الانتقالات، جدولة الفواصل، خريطة الطاقة اليومية، إدارة وقت الحصة، تنظيم أيام الدروس، وخطة
يوم الطوارئ.

بنود: ٢١١، ٢١٢، ٢١٣، ٢١٥، ٢١٦، ٢١٧، ٢١٩، ٢٢٠.
"""
from __future__ import annotations

import re


def _w(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _int(value, label: str, minimum: int = 0) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} لازم رقم")
    if n < minimum:
        raise ValueError(f"{label} لازم {minimum} على الأقل")
    return n


def day_plan(items) -> dict:
    """٢١١: مخطط اليوم الدراسي — كل بند بمدته، والمجموع يقابل الوقت المتاح."""
    rows = []
    for it in items or []:
        if not isinstance(it, dict):
            continue
        name = _w(it.get("name"))
        try:
            minutes = _int(it.get("minutes"), "مدة البند")
        except ValueError as e:
            return {"ok": False, "verdict": str(e)}
        if name:
            rows.append({"item": name, "minutes": minutes})
    if not rows:
        return {"ok": False, "verdict": "محتاج بنود اليوم بمددها"}
    total = sum(r["minutes"] for r in rows)
    return {"ok": True, "plan": rows, "total_minutes": total,
            "verdict": f"{len(rows)} بند في {total} دقيقة"}


def lost_time(planned_minutes, actual_minutes, reasons=None) -> dict:
    """٢١٢: حساب الوقت الضائع — الفرق وأسبابه، بلا لوم."""
    try:
        p = _int(planned_minutes, "المخطط")
        a = _int(actual_minutes, "المنفذ")
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    diff = p - a
    rs = [r for r in (reasons or []) if _w(r)]
    if diff <= 0:
        return {"ok": True, "lost": 0, "extra": abs(diff), "reasons": rs,
                "verdict": "مفيش وقت ضائع" + (f" — في {abs(diff)} دقيقة زيادة" if diff < 0 else "")}
    if not rs:
        return {"ok": True, "lost": diff, "reasons": [],
                "verdict": f"ضاع {diff} دقيقة — محتاج أعرف السبب"}
    return {"ok": True, "lost": diff, "reasons": rs,
            "rule": "الوقت الضائع بيتقاس ويتحل بخطة، مش بلوم",
            "verdict": f"ضاع {diff} دقيقة بسبب: {'، '.join(rs)}"}


def transitions_plan(lessons) -> dict:
    """٢١٣: مخطط الانتقالات — وقت بين كل حصة واللي بعدها."""
    rows = []
    for l in lessons or []:
        if not isinstance(l, dict):
            continue
        name = _w(l.get("name") or l.get("lesson"))
        try:
            gap = _int(l.get("gap_minutes", 0), "وقت الانتقال")
        except ValueError as e:
            return {"ok": False, "verdict": str(e)}
        if name:
            rows.append({"lesson": name, "gap_minutes": gap})
    if not rows:
        return {"ok": False, "verdict": "محتاج الحصص وأوقات الانتقال"}
    tight = [r["lesson"] for r in rows if r["gap_minutes"] < 5]
    return {"ok": True, "transitions": rows, "tight": tight,
            "verdict": (f"{len(tight)} انتقال أقل من ٥ دقايق" if tight
                        else "الانتقالات مريحة")}


def breaks_schedule(study_minutes, break_minutes: int = 10,
                    break_every: int = 45) -> dict:
    """٢١٥: جدولة الفواصل داخل جلسة طويلة."""
    try:
        s = _int(study_minutes, "مدة الجلسة", 1)
        b = _int(break_minutes, "مدة الفاصل")
        e = _int(break_every, "كل كام دقيقة", 10)
    except ValueError as err:
        return {"ok": False, "verdict": str(err)}
    marks = list(range(e, s, e))
    return {"ok": True, "breaks_at": marks, "break_minutes": b,
            "total_break": b * len(marks),
            "verdict": f"{len(marks)} فاصل كل {e} دقيقة"}


def energy_map(slots) -> dict:
    """٢١٦: خريطة الطاقة اليومية — المهام الصعبة في وقت التركيز الأعلى."""
    rows = []
    for s in slots or []:
        if not isinstance(s, dict):
            continue
        period = _w(s.get("period"))
        level = _w(s.get("level"))
        if not period:
            continue
        if level not in ("عالي", "متوسط", "منخفض"):
            return {"ok": False, "verdict": "مستوى الطاقة لازم: عالي أو متوسط أو منخفض"}
        rows.append({"period": period, "level": level})
    if not rows:
        return {"ok": False, "verdict": "محتاج فترات اليوم ومستوى الطاقة"}
    best = [r["period"] for r in rows if r["level"] == "عالي"]
    return {"ok": True, "slots": rows, "deep_work": best,
            "verdict": ("أوقات التركيز: " + "، ".join(best)) if best
                       else "مفيش فترة طاقة عالية مسجلة"}


def lesson_time(activity_minutes, questions: int = 0, minutes_per_question: int = 3) -> dict:
    """٢١٧: إدارة وقت الحصة — شرح ووقت أسئلة وهامش."""
    try:
        a = _int(activity_minutes, "مدة النشاط", 1)
        q = _int(questions, "عدد الأسئلة")
        m = _int(minutes_per_question, "دقايق السؤال", 1)
    except ValueError as err:
        return {"ok": False, "verdict": str(err)}
    qtime = q * m
    total = a + qtime
    return {"ok": True, "activity": a, "questions_minutes": qtime, "total": total,
            "verdict": f"{a} دقيقة شرح و{qtime} دقيقة أسئلة = {total}"}


def lesson_days(lessons) -> dict:
    """٢١٩: تنظيم أيام الدروس — توزيع الدروس على الأيام بلا تكديس يوم واحد."""
    rows = []
    for l in lessons or []:
        if not isinstance(l, dict):
            continue
        name = _w(l.get("lesson"))
        day = _w(l.get("day"))
        if name and day:
            rows.append({"lesson": name, "day": day})
    if not rows:
        return {"ok": False, "verdict": "محتاج دروس بأيامها"}
    per_day = {}
    for r in rows:
        per_day[r["day"]] = per_day.get(r["day"], 0) + 1
    crowded = [d for d, n in per_day.items() if n > 4]
    return {"ok": True, "days": per_day, "crowded": crowded,
            "verdict": (f"أيام مزدحمة: {'، '.join(crowded)}" if crowded
                        else "التوزيع متوازن")}


def emergency_day(reason: str, must_do=None) -> dict:
    """٢٢٠: خطة يوم الطوارئ — الحد الأدنى اللي يحفظ الاستمرارية."""
    r = _w(reason)
    if not r:
        return {"ok": False, "verdict": "محتاج سبب يوم الطوارئ"}
    items = [i for i in (must_do or []) if _w(i)][:2]
    if not items:
        return {"ok": True, "reason": r, "items": ["مراجعة ١٠ دقايق لدرس واحد"],
                "verdict": "خطة طوارئ دنيا: ١٠ دقايق مراجعة"}
    return {"ok": True, "reason": r, "items": items,
            "rule": "يوم الطوارئ للاستمرار مش للتعويض",
            "verdict": f"طوارئ ({r}): {'، '.join(items)}"}

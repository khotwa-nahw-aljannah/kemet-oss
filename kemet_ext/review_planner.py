"""مخطط المراجعة (gemini batch 07 medium): تصفية اليوم بالوقت المتاح، الدروس المهملة، محطات الدرس
الطويل، المزامنة مع المواعيد، جلسة الدروس المتباينة، الجاهزية للمرحلة المتقدمة، التثبيت الفوري، قائمة
نهاية الأسبوع، أيام الصمود، الدروس المشتركة في قاعدة، ملخص اليوم، الأكثر تأثرًا بالانقطاع، الفارق الزمني
بين الجولات، سقف الفاصل للمتقن، المتشابهات، ومراجعة ما قبل النوم.

بنود: ٦٤٨، ٦٥١، ٦٥٢، ٦٥٥، ٦٥٧، ٦٥٨، ٦٦٠، ٦٦٣، ٦٦٥، ٦٦٨، ٦٧١، ٦٧٢، ٧٤٦، ٧٤٧، ٧٥١، ٧٦٠.
"""
from __future__ import annotations

import re

SAFE_ABSENCE_DAYS = 14


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def _int(value, label: str, minimum: int = 0) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} غير صالح")
    if n < minimum:
        raise ValueError(f"{label} غير صالح")
    return n


def filter_by_time(minutes: int, items) -> dict:
    """٦٤٨: محدد مدة سريع يرشّح الدروس المناسبة للمدة."""
    try:
        m = _int(minutes, "المدة", 1)
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    rows = []
    for it in items or []:
        if not isinstance(it, dict):
            continue
        lesson = _w(it.get("lesson"))
        try:
            need = _int(it.get("minutes"), "زمن الدرس", 1)
        except ValueError:
            return {"ok": False, "reason": "زمن درس غير صالح"}
        if lesson:
            rows.append({"lesson": lesson, "minutes": need})
    if not rows:
        return {"ok": False, "reason": "الترشيح يحتاج دروسًا"}
    fits = [r["lesson"] for r in rows if r["minutes"] <= m]
    return {"ok": True, "available": m, "fits": fits,
            "presets": [10, 30], "uses_preset": m in (10, 30)}


def neglected_lessons(lessons, threshold_days: int = SAFE_ABSENCE_DAYS) -> dict:
    """٦٥١: الدروس التي تجاوزت مدة غياب آمنة دون استرجاع."""
    rows = []
    for l in lessons or []:
        if not isinstance(l, dict):
            continue
        name = _w(l.get("lesson"))
        try:
            d = _int(l.get("days_since"), "أيام منذ آخر مراجعة")
        except ValueError:
            return {"ok": False, "reason": "أيام غير صالحة"}
        if name:
            rows.append({"lesson": name, "days_since": d})
    if not rows:
        return {"ok": False, "reason": "الحساب يحتاج دروسًا"}
    try:
        th = _int(threshold_days, "الحد الآمن", 1)
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    late = [r["lesson"] for r in rows if r["days_since"] > th]
    return {"ok": True, "threshold": th, "neglected": late, "alert": bool(late)}


def lesson_stations(lesson: str, headings) -> dict:
    """٦٥٢: تقسيم الدرس الطويل إلى محطات مستقلة تُقيَّم منفصلة."""
    l = _w(lesson)
    hs = _list(headings)
    if not l:
        return {"ok": False, "reason": "التقسيم يحتاج درسًا"}
    if len(hs) < 2:
        return {"ok": False, "reason": "المحطات تحتاج عنوانين على الأقل"}
    return {"ok": True, "lesson": l,
            "stations": [{"title": h, "independent": True} for h in hs],
            "mastery_map_per_station": True}


def sync_schedule(schedule, upcoming) -> dict:
    """٦٥٥: ربط جدول المراجعة بمواعيد الدروس والامتحانات ورفع أولوية القريب."""
    items = []
    for s in schedule or []:
        if not isinstance(s, dict):
            continue
        lesson = _w(s.get("lesson"))
        try:
            days = _int(s.get("days_ahead", 99), "أيام الموعد")
        except ValueError:
            return {"ok": False, "reason": "موعد غير صالح"}
        if lesson:
            items.append({"lesson": lesson, "days_ahead": days})
    if not items:
        return {"ok": False, "reason": "المزامنة تحتاج دروسًا"}
    soon = [u for u in (_w(x) for x in (upcoming or [])) if u]
    items.sort(key=lambda r: r["days_ahead"])
    return {"ok": True, "order": [r["lesson"] for r in items],
            "upcoming": soon, "raise_priority": bool(soon)}


def mixed_session(lesson_points) -> dict:
    """٦٥٧: جلسة قصيرة تجمع ثلاث نقاط من دروس أو فروع مختلفة."""
    pts = []
    for p in lesson_points or []:
        if not isinstance(p, dict):
            continue
        lesson = _w(p.get("lesson"))
        point = _w(p.get("point"))
        if lesson and point:
            pts.append({"lesson": lesson, "point": point})
    if len(pts) != 3:
        return {"ok": False, "reason": "الجلسة تحتاج ثلاث نقاط بالضبط", "count": len(pts)}
    lessons = {p["lesson"] for p in pts}
    return {"ok": True, "points": pts, "distinct_lessons": len(lessons),
            "varied": len(lessons) > 1, "clear_transition": True}


def advanced_ready(lesson: str, rounds_stable: int = 0) -> dict:
    """٦٥٨: الدروس المستقرة عبر جولات متتالية تقلّل تكرارها وتباعد مراجعتها."""
    l = _w(lesson)
    if not l:
        return {"ok": False, "reason": "التحديد يحتاج درسًا"}
    try:
        n = _int(rounds_stable, "جولات مستقرة")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    ready = n >= 3
    return {"ok": True, "lesson": l, "stable_rounds": n, "ready": ready,
            "reduce_repetition": ready, "long_spaced_review": ready}


def instant_review(lesson: str, same_day: bool = True) -> dict:
    """٦٦٠: تثبيت سريع عقب شرح صعب، ومراجعة أولى في نفس اليوم أو التالي."""
    l = _w(lesson)
    if not l:
        return {"ok": False, "reason": "التثبيت يحتاج درسًا"}
    return {"ok": True, "lesson": l, "first_review": "نفس اليوم" if same_day else "غدًا",
            "added_to_cycle": True, "student_choice": True}


def weekend_list(week_errors) -> dict:
    """٦٦٣: قائمة نهاية الأسبوع من تعثرات الأسبوع مرتبة بالتكرار."""
    counts = {}
    for e in week_errors or []:
        if isinstance(e, dict):
            item = _w(e.get("item"))
        else:
            item = _w(e)
        if item:
            counts[item] = counts.get(item, 0) + 1
    if not counts:
        return {"ok": False, "reason": "القائمة تحتاج تعثرات"}
    ordered = sorted(counts, key=lambda k: -counts[k])
    return {"ok": True, "list": ordered, "counts": counts, "by_frequency": True}


def resilience_days(lesson: str, recall_days) -> dict:
    """٦٦٥: الفترة التقديرية لبقاء الدرس في حالة إتقان وموعد المراجعة القادمة."""
    l = _w(lesson)
    if not l:
        return {"ok": False, "reason": "العدّاد يحتاج درسًا"}
    try:
        days = [_int(d, "أيام الاسترجاع") for d in (recall_days or [])]
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    if not days:
        return {"ok": False, "reason": "العدّاد يحتاج سجل استرجاع"}
    span = max(days) - min(days) if len(days) > 1 else days[0]
    next_due = max(days) + max(1, span)
    return {"ok": True, "lesson": l, "history": days, "span": span,
            "next_due_after_days": next_due, "estimated": True}


def shared_rule_group(rule: str, lessons) -> dict:
    """٦٦٨: تجميع الدروس المشتركة في قاعدة واحدة للمراجعة المجمعة."""
    r = _w(rule)
    ls = _list(lessons)
    if not r:
        return {"ok": False, "reason": "التجميع يحتاج القاعدة"}
    if len(ls) < 2:
        return {"ok": False, "reason": "التجميع يحتاج درسين على الأقل"}
    return {"ok": True, "rule": r, "lessons": ls,
            "grouped_review": True, "show_applications_together": True}


def daily_summary(reviewed) -> dict:
    """٦٧١: ملخص ما تمت مراجعته اليوم مع موعد المراجعة التالية."""
    rows = []
    for r in reviewed or []:
        if not isinstance(r, dict):
            continue
        lesson = _w(r.get("lesson"))
        state = _w(r.get("state"))
        nxt = _w(r.get("next"))
        if lesson:
            rows.append({"lesson": lesson, "state": state or None, "next": nxt or None})
    if not rows:
        return {"ok": False, "reason": "الملخص يحتاج جلسات مراجعة"}
    return {"ok": True, "count": len(rows), "items": rows,
            "missing_next": [r["lesson"] for r in rows if not r["next"]]}


def gap_affected(lessons) -> dict:
    """٦٧٢: الدروس الأسرع نسيانًا بعد فترات الانقطاع تُقلَّل الفجوة بينها."""
    rows = []
    for l in lessons or []:
        if not isinstance(l, dict):
            continue
        name = _w(l.get("lesson"))
        try:
            drop = float(l.get("drop"))
        except (TypeError, ValueError):
            return {"ok": False, "reason": "قيمة تراجع غير صالحة"}
        if name:
            rows.append({"lesson": name, "drop": drop})
    if not rows:
        return {"ok": False, "reason": "المقارنة تحتاج دروسًا"}
    rows.sort(key=lambda r: -r["drop"])
    return {"ok": True, "order": [r["lesson"] for r in rows],
            "shorten_gap": [r["lesson"] for r in rows[:2]]}


def max_interval_cap(days_since: int, cap_days: int = 21) -> dict:
    """٧٤٧: سقف للفاصل بين المراجعات حتى للمتقن، وتذكير قبل بلوغه."""
    try:
        d = _int(days_since, "أيام منذ آخر مراجعة")
        c = _int(cap_days, "سقف الفاصل", 1)
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    return {"ok": True, "days_since": d, "cap": c, "due": d >= c,
            "remind_before": d >= c - 3}


def similar_verses(pairs) -> dict:
    """٧٥١: المتشابهات مع سياق كل آية، واختبار ربط كل صياغة بسياقها."""
    rows = []
    for p in pairs or []:
        if not isinstance(p, dict):
            continue
        text = _w(p.get("text"))
        context = _w(p.get("context"))
        if not text:
            continue
        rows.append({"text": text, "context": context or None})
    if len(rows) < 2:
        return {"ok": False, "reason": "المتشابهات تحتاج آيتين على الأقل"}
    missing = [r["text"] for r in rows if not r["context"]]
    return {"ok": True, "pairs": rows, "missing_context": missing,
            "test_linking": True}


def retrieval_speed(first_seconds, second_seconds) -> dict:
    """سرعة الاسترجاع بين محاولتين: الفارق وحكمه."""
    try:
        a = float(first_seconds)
        b = float(second_seconds)
    except (TypeError, ValueError):
        return {"known": False, "reason": "زمن غير صالح"}
    if a <= 0 or b <= 0:
        return {"known": False, "reason": "زمن غير صالح"}
    delta = round(b - a, 2)
    if delta < 0:
        verdict = "أسرع من المحاولة الأولى"
    elif delta > 0:
        verdict = "أبطأ، التكرار مش بينفع لسه"
    else:
        verdict = "نفس الزمن"
    return {"known": True, "first": a, "second": b, "delta": delta,
            "verdict": verdict}


def long_term_plan(lesson, exam_date: str = "", today: str = "") -> dict:
    """مراجعات قصيرة متباعدة لدرس متقن قبل امتحان بعيد."""
    import datetime as _dt
    title = lesson.get("title") if isinstance(lesson, dict) else str(lesson or "")
    title = _w(title)
    if not title:
        return {"ok": False, "reason": "الخطة تحتاج درسًا"}
    try:
        exam = _dt.date.fromisoformat(_w(exam_date))
        now = _dt.date.fromisoformat(_w(today))
    except ValueError:
        return {"ok": False, "reason": "تاريخ غير صالح"}
    gap = (exam - now).days
    if gap <= 0:
        return {"ok": True, "lesson": title, "gap_days": gap, "plan": [],
                "verdict": "المراجعة فورية اليوم"}
    plan = []
    for frac in (0.25, 0.5, 0.75, 1.0):
        d = now + _dt.timedelta(days=round(gap * frac))
        plan.append({"date": d.isoformat(), "minutes": 10})
    return {"ok": True, "lesson": title, "gap_days": gap, "plan": plan,
            "verdict": "مراجعات قصيرة متباعدة"}


def pre_sleep_review(errors, now_hour: int = 0) -> dict:
    """مراجعة ما قبل النوم لأكثر الأخطاء تكرارًا."""
    try:
        h = int(now_hour)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "الساعة غير صالحة"}
    counts = {}
    for e in errors or []:
        lesson = _w(e.get("lesson")) if isinstance(e, dict) else _w(e)
        if lesson:
            counts[lesson] = counts.get(lesson, 0) + 1
    due = h >= 21 and bool(counts)
    items = [{"lesson": k, "times": v} for k, v in
             sorted(counts.items(), key=lambda kv: -kv[1])]
    return {"ok": True, "due": due, "hour": h, "items": items}



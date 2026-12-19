"""خطط اليوم المزدحم: وسم غير مؤكد عند التعارض، حد التحليل عند قلة السجل، جدول ساعة واحدة، خطة ما بعد
الدروس، إعادة توزيع اليوم، أهم مهمتين، خطة يوم فيه امتحان، مهمة العشرين دقيقة، خطة إنقاذ ليلة مزدحمة،
أولوية اليوم حسب أقرب موعد، اختصار المهمة إلى خطوة افتتاحية، وقاعدة الدقائق الخمس.

بنود دفعة ١٥ جيميناي (high): ١٨٢٦–١٨٥١.
"""
from __future__ import annotations

import re

PLAN_KINDS = ("ساعة واحدة", "ما بعد الدروس", "امتحان قريب", "إنقاذ ليلة")

DEFAULT_OPENING_MINUTES = 5

WEEKDAYS = ("السبت", "الأحد", "الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def _int(value, label: str, minimum: int = 0) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} غير صالح")
    if n < minimum:
        raise ValueError(f"{label} غير صالح")
    return n


def uncertain_mark(conflict: bool, note: str = "") -> dict:
    """١٨٢٦: التعارض بين المصادر يوسم التحليل بأنه غير مؤكد."""
    if not conflict:
        return {"ok": True, "marked_uncertain": False, "note": str(note or "").strip() or None}
    return {"ok": True, "marked_uncertain": True, "label": "غير مؤكد",
            "note": str(note or "").strip() or "المصادر متعارضة"}


def analysis_limit(records) -> dict:
    """١٨٢٧: حد التحليل يُوضح عند قلة السجل."""
    try:
        n = _int(records, "عدد السجلات")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    limited = n < 5
    return {"ok": True, "records": n, "limited": limited,
            "text": "السجل قليل، فالتحليل حدوده واضحة" if limited else None}


def hour_plan(tasks: list, minutes: int = 60) -> dict:
    """١٨٢٨: جدول ساعة واحدة بلا تجاوز الوقت."""
    try:
        budget = _int(minutes, "دقائق", 10)
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    chosen, used = [], 0
    for t in tasks or []:
        if not isinstance(t, dict):
            continue
        title = str(t.get("title", "")).strip()
        try:
            cost = _int(t.get("minutes"), "مدة", 1)
        except ValueError:
            continue
        if title and used + cost <= budget:
            chosen.append({"title": title, "minutes": cost})
            used += cost
    if not chosen:
        return {"ok": False, "reason": "لا مهام تناسب الوقت المتاح"}
    return {"ok": True, "plan": chosen, "used_minutes": used,
            "left_minutes": budget - used, "over_budget": False}


def after_lessons(lesson_end: str, energy: str, tasks: list) -> dict:
    """١٨٢٩: خطة ما بعد الدروس حسب الطاقة المتاحة."""
    if not str(lesson_end or "").strip():
        return {"ok": False, "reason": "الخطة تحتاج وقت نهاية الدروس"}
    e = str(energy or "").strip()
    if e not in ("مرتفعة", "متوسطة", "منخفضة"):
        return {"ok": False, "reason": "طاقة غير معروفة", "energy": e}
    caps = {"مرتفعة": 3, "متوسطة": 2, "منخفضة": 1}
    clean = [str(t).strip() for t in (tasks or []) if str(t).strip()]
    return {"ok": True, "lesson_end": str(lesson_end).strip(), "energy": e,
            "plan": clean[:caps[e]], "postponed": clean[caps[e]:]}


def redistribute(lost_morning: bool, tasks: list, evening_cap: int = 3) -> dict:
    """١٨٣٠: إعادة توزيع اليوم عند ضياع الصباح."""
    clean = [str(t).strip() for t in (tasks or []) if str(t).strip()]
    if not clean:
        return {"ok": False, "reason": "لا مهام لإعادة التوزيع"}
    try:
        cap = _int(evening_cap, "سعة مسائية", 1)
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    if not lost_morning:
        return {"ok": True, "plan": clean, "postponed": [], "redistributed": False}
    return {"ok": True, "plan": clean[:cap], "postponed": clean[cap:],
            "redistributed": True}


def top_two(tasks: list) -> dict:
    """١٨٣١: أهم مهمتين فقط في يوم مضغوط."""
    rows = []
    for t in tasks or []:
        if not isinstance(t, dict):
            continue
        title = str(t.get("title", "")).strip()
        try:
            weight = float(t.get("weight", 0))
        except (TypeError, ValueError):
            return {"ok": False, "reason": "وزن غير صالح"}
        if title:
            rows.append({"title": title, "weight": weight})
    if len(rows) < 2:
        return {"ok": False, "reason": "القائمة تحتاج مهمتين على الأقل"}
    rows.sort(key=lambda r: -r["weight"])
    return {"ok": True, "top": [r["title"] for r in rows[:2]],
            "rest_deferred": [r["title"] for r in rows[2:]]}


def exam_eve_plan(exam: str, revision_items: list, sleep_hour: str = "") -> dict:
    """١٨٣٣: خطة يوم فيه امتحان أو تسميع قريب بلا إدخال مواد جديدة."""
    if not str(exam or "").strip():
        return {"ok": False, "reason": "الخطة تحتاج اسم الامتحان"}
    items = [str(i).strip() for i in (revision_items or []) if str(i).strip()]
    if not items:
        return {"ok": False, "reason": "لا عناصر مراجعة"}
    return {"ok": True, "exam": str(exam).strip(), "items": items,
            "new_material": False, "sleep_hour": str(sleep_hour or "").strip() or None}


def twenty_minute_task(task: str, steps: list = None) -> dict:
    """١٨٣٨: مهمة سريعة في عشرين دقيقة بخطوة واحدة واضحة."""
    if not str(task or "").strip():
        return {"ok": False, "reason": "المهمة تحتاج عنوانها"}
    return {"ok": True, "task": str(task).strip(), "minutes": 20,
            "steps": [str(s).strip() for s in (steps or []) if str(s).strip()] or [str(task).strip()]}


def rescue_plan(remaining_minutes, tasks: list) -> dict:
    """١٨٤٤: خطة إنقاذ ليلة مزدحمة: الأقل عددًا والأعلى أثرًا فقط."""
    try:
        budget = _int(remaining_minutes, "دقائق متاحة", 5)
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    rows = []
    for t in tasks or []:
        if not isinstance(t, dict):
            continue
        title = str(t.get("title", "")).strip()
        try:
            cost = _int(t.get("minutes"), "مدة", 1)
            weight = float(t.get("weight", 1))
        except (TypeError, ValueError):
            continue
        if title:
            rows.append({"title": title, "minutes": cost, "weight": weight})
    if not rows:
        return {"ok": False, "reason": "لا مهام للإنقاذ"}
    rows.sort(key=lambda r: (-r["weight"] / r["minutes"], r["minutes"]))
    plan, used = [], 0
    for r in rows:
        if used + r["minutes"] <= budget:
            plan.append(r["title"])
            used += r["minutes"]
    if not plan:
        return {"ok": False, "reason": "لا مهمة تكتمل في الوقت الباقي"}
    return {"ok": True, "plan": plan, "used_minutes": used,
            "everything_else_deferred": True}


def nearest_due(tasks: list) -> dict:
    """١٨٤٨: أولوية اليوم حسب أقرب موعد."""
    rows = []
    for t in tasks or []:
        if not isinstance(t, dict):
            continue
        title = str(t.get("title", "")).strip()
        due = str(t.get("due", "")).strip()
        if title and due:
            rows.append({"title": title, "due": due})
    if not rows:
        return {"ok": False, "reason": "لا مهام بمواعيد"}
    order = {_norm(d): n for n, d in enumerate(WEEKDAYS)}
    unknown = [r["due"] for r in rows if _norm(r["due"]) not in order]
    if unknown:
        return {"ok": False, "reason": "موعد غير معروف", "due": unknown[0]}
    rows.sort(key=lambda r: order[_norm(r["due"])])
    return {"ok": True, "order": [r["title"] for r in rows],
            "first": rows[0]["title"], "by_due": True}


def opening_step(task: str, step: str = "") -> dict:
    """١٨٥٠: المهمة تُختصر إلى خطوة افتتاحية واحدة."""
    if not str(task or "").strip():
        return {"ok": False, "reason": "الاختصار يحتاج المهمة"}
    return {"ok": True, "task": str(task).strip(),
            "opening_step": str(step or "").strip() or "افتح الدرس واقرأ أول سطرين فقط",
            "single_step": True}


def five_minute_rule(task: str, minutes: int = DEFAULT_OPENING_MINUTES) -> dict:
    """١٨٥١: قاعدة الدقائق الخمس للبدء، والمهمة تكبر بعد البدء لا قبله."""
    if not str(task or "").strip():
        return {"ok": False, "reason": "القاعدة تحتاج المهمة"}
    try:
        m = _int(minutes, "دقائق", 1)
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    return {"ok": True, "task": str(task).strip(), "start_minutes": m,
            "extend_after_start": True}

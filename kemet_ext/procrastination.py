"""التسويف: كسر حلقة التأنيب، رصد أوقات التسويف، التسويف المقنّع بالتحضير، المهمة المؤجلة أكثر من
مرة، تصغير المهمة، تجنب الوعود الضخمة، الخوف من الخطأ، إيقاع العودة الخفيف، غموض المطلوب، عادة البدء
الثابتة، تراكم الدروس، رهبة المادة الثقيلة، خطوة واحدة قابلة للنجاح، العودة بلا مقدمات، قرب التسليم،
أثر الإرهاق، عبء العودة بعد يوم تأجيل، والتعثر المتكرر في مادة.

بنود دفعة ١٥ جيميناي (high): ١٩١٧–١٩٧٥.
"""
from __future__ import annotations

import re

DELAY_CAUSES = ("صعوبة", "غموض", "طول")

PREP_LIMIT_MINUTES = 10

RECOVERY_DAYS = 3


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


def guilt_loop(step: str) -> dict:
    """١٩١٧: وصف هادئ بلا جلد ذات، ثم خطوة صغيرة فورية بلا انتظار المزاج."""
    s = str(step or "").strip()
    if not s:
        return {"ok": False, "reason": "الحلقة تحتاج خطوة صغيرة"}
    return {"ok": True, "step": s, "self_blame": False,
            "wait_for_mood": False}


def delay_pattern(entries: list) -> dict:
    """١٩١٨: متى يتكرر التسويف (وقت أو مادة) بلا أحكام قاسية."""
    times, subjects = {}, {}
    for e in entries or []:
        if not isinstance(e, dict):
            continue
        t = str(e.get("time", "")).strip()
        s = str(e.get("subject", "")).strip()
        if t:
            times[t] = times.get(t, 0) + 1
        if s:
            subjects[s] = subjects.get(s, 0) + 1
    if not times and not subjects:
        return {"ok": False, "reason": "لا سجل تسويف"}
    top_time = max(times, key=times.get) if times else None
    top_subject = max(subjects, key=subjects.get) if subjects else None
    return {"ok": True, "top_time": top_time, "top_subject": top_subject,
            "harsh_judgement": False, "adjust_that_slot": top_time is not None}


def disguised_prep(prep_minutes, work_minutes, cap: int = PREP_LIMIT_MINUTES) -> dict:
    """١٩١٩: التحضير الزائد يُكشف ويُسقف، والبدء بالمتاح لا بالنسخة المثالية."""
    try:
        p = _int(prep_minutes, "دقائق تحضير")
        w = _int(work_minutes, "دقائق تنفيذ")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    disguised = p > w or p > cap
    return {"ok": True, "prep": p, "work": w, "disguised_delay": disguised,
            "prep_cap": cap, "start_with_available": disguised}


def repeated_delay(task: str, times: int, cause: str) -> dict:
    """١٩٢٠: مهمة تأجلت أكثر من مرة: السبب ثم تصغير أو تقسيم أو تبديل وقت."""
    if not str(task or "").strip():
        return {"ok": False, "reason": "الرصد يحتاج المهمة"}
    try:
        n = _int(times, "عدد مرات التأجيل")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    c = str(cause or "").strip()
    if c not in DELAY_CAUSES:
        return {"ok": False, "reason": "سبب تأجيل غير معروف", "cause": c}
    action = {"صعوبة": "قسّمها", "غموض": "وضّح المطلوب", "طول": "صغّرها"}[c]
    return {"ok": True, "task": str(task).strip(), "times": n, "cause": c,
            "action": action, "repeated": n > 1}


def shrink_task(task: str, first_step: str, minutes: int = 10) -> dict:
    """١٩٢١: خطوة أولى صغيرة بوقت محدد، بلا شرط إنهاء المهمة كلها."""
    if not str(task or "").strip() or not str(first_step or "").strip():
        return {"ok": False, "reason": "التصغير يحتاج المهمة وخطوتها الأولى"}
    try:
        m = _int(minutes, "دقائق", 1)
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    return {"ok": True, "task": str(task).strip(), "first_step": str(first_step).strip(),
            "minutes": m, "requires_full_task": False}


def recovery_promise(backlog: int, days: int = RECOVERY_DAYS) -> dict:
    """١٩٢٣: خطة تعويض تدريجية بدل وعد ضخم بعد التسويف."""
    try:
        b = _int(backlog, "عدد المهام")
        d = _int(days, "أيام", 1)
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    if b == 0:
        return {"ok": False, "reason": "لا مهام للتعويض"}
    per_day = -(-b // d)
    return {"ok": True, "per_day": per_day, "days": d, "gradual": True,
            "max_effort_immediately": False}


def fear_of_error(attempt: str, complete: bool = False) -> dict:
    """١٩٢٥: محاولة أولية حتى لو ناقصة، والخطأ جزء طبيعي من التدريب."""
    a = str(attempt or "").strip()
    if not a:
        return {"ok": False, "reason": "التسويف يحتاج محاولة أولية"}
    return {"ok": True, "attempt": a, "may_be_incomplete": not complete,
            "error_is_normal": True}


def comeback_rhythm(light_dose: str, easy_subject: str, ramp_days: int = 3) -> dict:
    """١٩٢٨: جرعة عودة خفيفة ثم رفع تدريجي."""
    if not str(light_dose or "").strip() or not str(easy_subject or "").strip():
        return {"ok": False, "reason": "العودة تحتاج جرعة خفيفة ومادة سهلة الدخول"}
    try:
        d = _int(ramp_days, "أيام", 1)
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    return {"ok": True, "light_dose": str(light_dose).strip(),
            "subject": str(easy_subject).strip(), "ramp_days": d,
            "heavy_pressure": False}


def vague_requirement(vague: str, concrete_action: str, page: str = "") -> dict:
    """١٩٣١: الغموض يُترجم إلى فعل محدد وصفحة محددة."""
    v = str(vague or "").strip()
    if not v:
        return {"ok": False, "reason": "لا مطلوب غامض بلا نص"}
    a = str(concrete_action or "").strip()
    if not a:
        return {"ok": False, "reason": "المطلوب يحتاج فعلًا محددًا"}
    return {"ok": True, "vague": v, "action": a,
            "page": str(page or "").strip() or None, "start_after_clarity": True}


def start_habit(time: str, cue: str) -> dict:
    """١٩٣٧: وقت ثابت وعلامة يومية، والخطوة الأولى لا تُؤجل تلقائيًا."""
    if not re.fullmatch(r"\d{1,2}:\d{2}", str(time or "").strip()):
        return {"ok": False, "reason": "الوقت غير صالح", "time": time}
    if not str(cue or "").strip():
        return {"ok": False, "reason": "العادة تحتاج علامة يومية"}
    return {"ok": True, "time": str(time).strip(), "cue": str(cue).strip(),
            "auto_postpone": False}


def backlog_delay(lessons: list) -> dict:
    """١٩٣٨: درس واحد فقط الآن، وتسلسل هادئ للبقية."""
    clean = [str(l).strip() for l in (lessons or []) if str(l).strip()]
    if not clean:
        return {"ok": False, "reason": "لا دروس متراكمة"}
    return {"ok": True, "start_with": clean[0], "ignored_for_now": clean[1:],
            "sequence": clean[1:], "control_first": True}


def heavy_subject(subject: str, smallest_step: str, best_time: str = "") -> dict:
    """١٩٣٩: أصغر خطوة في المادة الثقيلة في وقت أهدأ."""
    if not str(subject or "").strip() or not str(smallest_step or "").strip():
        return {"ok": False, "reason": "الخطة تحتاج المادة وأصغر خطوة"}
    return {"ok": True, "subject": str(subject).strip(),
            "smallest_step": str(smallest_step).strip(),
            "best_time": str(best_time or "").strip() or None, "regular_dose": True}


def one_success_step(step: str, next_step: str = "") -> dict:
    """١٩٤٥: خطوة واحدة قابلة للنجاح الآن، ثم الخطوة التالية بهدوء."""
    s = str(step or "").strip()
    if not s:
        return {"ok": False, "reason": "البدء يحتاج خطوة واحدة"}
    return {"ok": True, "step": s, "conditions": 0,
            "next_step": str(next_step or "").strip() or None}


def no_preamble_return(first_step: str) -> dict:
    """١٩٤٨: العودة بلا مقدمات طويلة، والتركيز على الدقائق القادمة."""
    s = str(first_step or "").strip()
    if not s:
        return {"ok": False, "reason": "العودة تحتاج أول خطوة عملية"}
    return {"ok": True, "first_step": s, "long_preamble": False,
            "focus": "الدقائق القادمة"}


def near_deadline(items: list) -> dict:
    """١٩٥١: العنصر الأعلى أثرًا قبل الموعد مباشرة، وتجنب التفاصيل الثانوية."""
    rows = []
    for it in items or []:
        if not isinstance(it, dict):
            continue
        title = str(it.get("title", "")).strip()
        try:
            impact = float(it.get("impact", 0))
        except (TypeError, ValueError):
            return {"ok": False, "reason": "أثر غير صالح"}
        if title:
            rows.append({"title": title, "impact": impact})
    if not rows:
        return {"ok": False, "reason": "لا عناصر للاختيار"}
    rows.sort(key=lambda r: -r["impact"])
    return {"ok": True, "start_with": rows[0]["title"],
            "secondary": [r["title"] for r in rows[1:]]}


def fatigue_or_delay(hours_slept, delay_days) -> dict:
    """١٩٥٣: التمييز بين تسويف معتاد وإرهاق يحتاج راحة."""
    try:
        h = float(hours_slept)
        d = _int(delay_days, "أيام تأجيل")
    except (TypeError, ValueError):
        return {"ok": False, "reason": "بيانات غير صالحة"}
    exhausted = h < 6
    return {"ok": True, "hours_slept": h, "delay_days": d,
            "exhausted": exhausted,
            "recommend": "راحة حقيقية" if exhausted else "خطوة صغيرة الآن"}


def after_full_day_off(backlog: int, easy_task: str) -> dict:
    """١٩٦٧: اليوم التالي يبدأ بخطوة صغيرة بلا محاسبة، والمؤجل يُوزع تدريجيًا."""
    try:
        b = _int(backlog, "عدد المهام")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    if not str(easy_task or "").strip():
        return {"ok": False, "reason": "العودة تحتاج مهمة سهلة البدء"}
    return {"ok": True, "first": str(easy_task).strip(), "backlog": b,
            "self_accounting": False, "distribute_gradually": True}


def repeated_stumble(subject: str, short_steps: list, stuck_point: str = "") -> dict:
    """١٩٧٢: تجزئة المادة المتعثرة مع توضيح مركّز عند النقطة العالقة."""
    if not str(subject or "").strip():
        return {"ok": False, "reason": "الخطة تحتاج اسم المادة"}
    steps = [str(s).strip() for s in (short_steps or []) if str(s).strip()]
    if not steps:
        return {"ok": False, "reason": "الخطة تحتاج خطوات قصيرة"}
    return {"ok": True, "subject": str(subject).strip(), "steps": steps,
            "stuck_point": str(stuck_point or "").strip() or None,
            "ask_for_focused_clarification": bool(str(stuck_point or "").strip())}

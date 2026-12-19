"""جدول الدروس والمدرسين: بطاقة كل مدرس، مواعيد السناتر، تأكيد الطالب، الحضور والأونلاين، الكشف
الشهري، الغياب مقابل التأجيل، التعويض، إلغاء المدرس، تعارض الحصص، والموعد الاستثنائي.

بنود دفعة ١٤ chatgpt (high): ١٧٩٦–١٨١١.
"""
from __future__ import annotations

import re

ATTENDANCE = ("حاضر", "غائب", "مؤجل", "ألغاه المدرس")

ATTEND_MODES = ("حضور", "أونلاين")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def _minutes(clock: str) -> int:
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", str(clock or "").strip())
    if not m:
        raise ValueError("وقت غير صالح")
    h, mi = int(m.group(1)), int(m.group(2))
    if h > 23 or mi > 59:
        raise ValueError("وقت غير صالح")
    return h * 60 + mi


def teacher_card(name: str, subject: str, contact: str = "") -> dict:
    """١٧٩٦: بطاقة مستقلة لكل مدرس، وكل ملزمة أو واجب يُسند إليها."""
    if not str(name or "").strip() or not str(subject or "").strip():
        return {"ok": False, "reason": "البطاقة تحتاج اسم المدرس والمادة"}
    return {"ok": True, "teacher": str(name).strip(), "subject": str(subject).strip(),
            "contact": str(contact or "").strip() or None, "independent_card": True}


def assign_to_teacher(teacher: dict, kind: str, title: str) -> dict:
    """١٧٩٦: الإسناد تلقائي لبطاقة المدرس لا مخلوطًا بين مدرسين."""
    if not isinstance(teacher, dict) or not teacher.get("teacher"):
        return {"ok": False, "reason": "لا بطاقة مدرس للإسناد"}
    if not str(title or "").strip():
        return {"ok": False, "reason": "لا عنصر بلا عنوان"}
    return {"ok": True, "teacher": teacher["teacher"], "kind": str(kind or "").strip(),
            "title": str(title).strip()}


def center_slot(center: str, branch: str, group: str, day: str, start: str) -> dict:
    """١٧٩٧: اسم السنتر والفرع والمجموعة والموعد في جدول واحد."""
    for value, label in ((center, "السنتر"), (group, "المجموعة"), (day, "اليوم")):
        if not str(value or "").strip():
            return {"ok": False, "reason": f"الموعد يحتاج {label}"}
    try:
        _minutes(start)
    except ValueError:
        return {"ok": False, "reason": "وقت غير صالح", "start": start}
    return {"ok": True, "center": str(center).strip(), "branch": str(branch or "").strip() or None,
            "group": str(group).strip(), "day": str(day).strip(), "start": str(start).strip()}


def weekly_table(slots: list) -> dict:
    """١٧٩٧: جدول أسبوعي موحد مع تمييز الدروس المتقاربة."""
    clean = [s for s in (slots or []) if isinstance(s, dict) and s.get("ok")]
    if not clean:
        return {"ok": False, "reason": "لا مواعيد لعرضها"}
    by_day = {}
    for s in clean:
        by_day.setdefault(s["day"], []).append(s)
    for day in by_day:
        by_day[day].sort(key=lambda x: _minutes(x["start"]))
    close = []
    for day, rows in by_day.items():
        for a, b in zip(rows, rows[1:]):
            if _minutes(b["start"]) - _minutes(a["start"]) <= 60:
                close.append({"day": day, "pair": [a["start"], b["start"]]})
    return {"ok": True, "days": by_day, "close_pairs": close, "unified": True}


def confirm_slot(reminder_sent: bool, confirmed_at: str = "", changed: bool = False) -> dict:
    """١٧٩٨: آخر موعد أكده الطالب يُحفظ بتاريخه."""
    if not reminder_sent:
        return {"ok": False, "reason": "لا تأكيد بلا تذكير أُرسل"}
    if changed:
        return {"ok": True, "confirmed": False, "changed": True,
                "note": "الطالب أبلغ عن تغيير الموعد"}
    if not str(confirmed_at or "").strip():
        return {"ok": False, "reason": "التأكيد يحتاج تاريخه"}
    return {"ok": True, "confirmed": True, "confirmed_at": str(confirmed_at).strip()}


def attendance_mode(mode: str, place: str = "", link: str = "") -> dict:
    """١٨٠٠: الحضور والأونلاين مفصولان، ولكل نوع وصف مكانه."""
    m = str(mode or "").strip()
    if m not in ATTEND_MODES:
        return {"ok": False, "reason": "نوع حضور غير معروف", "mode": m}
    if m == "حضور" and not str(place or "").strip():
        return {"ok": False, "reason": "درس الحضور يحتاج مكانًا"}
    if m == "أونلاين" and not str(link or "").strip():
        return {"ok": False, "reason": "درس الأونلاين يحتاج رابط منصة"}
    return {"ok": True, "mode": m, "place": str(place or "").strip() or None,
            "link": str(link or "").strip() or None}


def monthly_attendance(records: list, teacher: str = "") -> dict:
    """١٨٠٢: كشف شهري نصي لحالات الحضور والغياب والتأجيل."""
    if not str(teacher or "").strip():
        return {"ok": False, "reason": "الكشف يحتاج اسم المدرس"}
    counts = {k: 0 for k in ATTENDANCE}
    for r in records or []:
        state = str((r or {}).get("state", "")).strip() if isinstance(r, dict) else ""
        if state not in ATTENDANCE:
            return {"ok": False, "reason": "حالة حضور غير معروفة", "state": state}
        counts[state] += 1
    lines = [f"{teacher}: " + "، ".join(f"{k} {v}" for k, v in counts.items() if v)]
    return {"ok": True, "teacher": teacher, "counts": counts, "text": lines[0]}


def mark_attendance(state: str) -> dict:
    """١٨٠٤: التأجيل ليس غيابًا ولا يُحتسب ضمنه."""
    s = str(state or "").strip()
    if s not in ATTENDANCE:
        return {"ok": False, "reason": "حالة غير معروفة", "state": s}
    return {"ok": True, "state": s, "counts_as_absence": s == "غائب"}


def compensate(original_slot: str, new_slot: str) -> dict:
    """١٨٠٥: الحصة الفائتة تُربط بموعد تعويضها في بطاقة واحدة."""
    if not str(original_slot or "").strip() or not str(new_slot or "").strip():
        return {"ok": False, "reason": "التعويض يحتاج الحصة الأصلية والبديلة"}
    return {"ok": True, "original": str(original_slot).strip(),
            "replacement": str(new_slot).strip(), "one_card": True}


def teacher_cancel(slot: str, reported_at: str) -> dict:
    """١٨٠٨: إلغاء المدرس يزيل التنبيه ويُبقي السجل."""
    if not str(slot or "").strip() or not str(reported_at or "").strip():
        return {"ok": False, "reason": "الإلغاء يحتاج الموعد وتاريخ الإبلاغ"}
    return {"ok": True, "slot": str(slot).strip(), "reported_at": str(reported_at).strip(),
            "state": "ألغاه المدرس", "reminder_active": False, "kept_in_log": True}


def conflict_check(new_slot: dict, existing: list) -> dict:
    """١٨١٠: تداخل الفترات يُكشف قبل الحفظ بأسماء المدرسين."""
    if not isinstance(new_slot, dict):
        return {"ok": False, "reason": "الموعد الجديد غير مفهوم"}
    try:
        n_start = _minutes(new_slot.get("start"))
        n_end = _minutes(new_slot.get("end"))
    except ValueError:
        return {"ok": False, "reason": "وقت الموعد الجديد غير صالح"}
    if n_end <= n_start:
        return {"ok": False, "reason": "نهاية الموعد قبل بدايته"}
    clashes = []
    for s in existing or []:
        if not isinstance(s, dict):
            continue
        if _norm(s.get("day")) != _norm(new_slot.get("day")):
            continue
        try:
            o_start = _minutes(s.get("start"))
            o_end = _minutes(s.get("end"))
        except ValueError:
            continue
        if n_start < o_end and o_start < n_end:
            clashes.append({"teacher": str(s.get("teacher", "")).strip(),
                            "start": s.get("start"), "end": s.get("end")})
    return {"ok": True, "conflict": bool(clashes), "clashes": clashes}


def exceptional_slot(teacher: str, subject: str, topic: str, start: str) -> dict:
    """١٨١١: حصة إضافية منفردة لا تعدّل الجدول الدوري."""
    for value, label in ((teacher, "المدرس"), (subject, "المادة"), (topic, "الدرس")):
        if not str(value or "").strip():
            return {"ok": False, "reason": f"الموعد الاستثنائي يحتاج {label}"}
    try:
        _minutes(start)
    except ValueError:
        return {"ok": False, "reason": "وقت غير صالح", "start": start}
    return {"ok": True, "teacher": str(teacher).strip(), "subject": str(subject).strip(),
            "topic": str(topic).strip(), "start": str(start).strip(),
            "modifies_weekly": False, "one_off": True}

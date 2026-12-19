"""أدوات المدرس (chatgpt batch 05 medium): مختبر إعداد الحصة، محاكي سؤال الطالب، مترجم خبرة
المدرس، محلل تفاعل الفصل، مخطط المراجعة الجماعية، مسرح الشرح، مخطط الحصة البديلة، توزيع
المشاركة، ورشة السؤال، تصميم النشاط المنزلي، سجل التجارب، مراجعة ليلة جماعية، شرح لغير
المتخصص، إدارة الاعتراضات، ومخطط اللقاء التعريفي.

بنود: ٥٠١–٥١٥ (chatgpt 05).
"""
from __future__ import annotations

import re


def _w(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def lesson_lab(objectives, activities, minutes: int = 45) -> dict:
    """٥٠١: مختبر إعداد الحصة — هدف لكل نشاط، ومجموع الوقت مضبوط."""
    objs = _list(objectives)
    acts = _list(activities)
    if not objs:
        return {"ok": False, "verdict": "محتاج أهداف الحصة"}
    if not acts:
        return {"ok": False, "verdict": "محتاج أنشطة الحصة"}
    try:
        m = int(minutes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "مدة الحصة لازم رقم"}
    if m < 10:
        return {"ok": False, "verdict": "مدة الحصة قصيرة جدًا"}
    per = round(m / len(acts), 1)
    return {"ok": True, "objectives": objs, "activities": acts, "minutes_each": per,
            "verdict": f"{len(acts)} نشاط في {m} دقيقة = {per} لكل نشاط"}


def student_question_sim(lesson: str, expected=None) -> dict:
    """٥٠٢: محاكي سؤال الطالب — المدرس يتدرب على أسئلة متوقعة."""
    l = _w(lesson)
    if not l:
        return {"ok": False, "verdict": "محتاج الدرس"}
    ex = _list(expected)
    if not ex:
        return {"ok": True, "lesson": l,
                "verdict": "محتاج الأسئلة المتوقعة عشان المحاكاة تبقى مفيدة"}
    return {"ok": True, "lesson": l, "questions": ex,
            "verdict": f"محاكاة بـ{len(ex)} سؤال متوقع على {l}"}


def experience_translate(note: str, audience: str = "طالب") -> dict:
    """٥٠٣: مترجم خبرة المدرس — الخبرة تتحول لكلام يفهمه الطالب."""
    n = _w(note)
    if not n:
        return {"ok": False, "verdict": "محتاج ملاحظة المدرس"}
    a = _w(audience) or "طالب"
    return {"ok": True, "note": n, "audience": a,
            "plain": f"الخلاصة: {n}",
            "verdict": f"الملاحظة اتترجمت لـ{a}"}


def class_interaction(participation) -> dict:
    """٥٠٤: محلل تفاعل الفصل — مين شارك ومين سكت من غير أسماء معلنة."""
    rows = []
    for p in participation or []:
        if not isinstance(p, dict):
            continue
        try:
            n = int(p.get("answers") or 0)
        except (TypeError, ValueError):
            return {"ok": False, "verdict": "عدد المشاركات لازم رقم"}
        rows.append({"student": _w(p.get("student")) or "طالب", "answers": n})
    if not rows:
        return {"ok": False, "verdict": "محتاج بيانات المشاركة"}
    silent = [r["student"] for r in rows if r["answers"] == 0]
    return {"ok": True, "participants": len(rows), "silent": silent,
            "rule": "الأسماء تفضل في تقرير المدرس مش قدام الفصل",
            "verdict": f"{len(rows)} طالب، و{len(silent)} لسه ما شاركش"}


def mass_review(topics, students: int = 1) -> dict:
    """٥٠٥: مخطط المراجعة الجماعية — موضوع لكل جلسة ووقت محدد."""
    ts = _list(topics)
    if not ts:
        return {"ok": False, "verdict": "محتاج مواضيع المراجعة"}
    try:
        s = int(students)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الطلاب لازم رقم"}
    if s < 1:
        return {"ok": False, "verdict": "عدد الطلاب لازم موجب"}
    return {"ok": True, "sessions": [{"topic": t, "minutes": 20} for t in ts],
            "students": s,
            "verdict": f"{len(ts)} جلسة مراجعة لـ{s} طالب"}


def explain_rehearsal(steps) -> dict:
    """٥٠٦: مسرح الشرح — المدرس يتدرب على ترتيب خطوات الشرح."""
    st = _list(steps)
    if len(st) < 2:
        return {"ok": False, "verdict": "محتاج خطوتين على الأقل"}
    return {"ok": True, "steps": st,
            "check": ["التقديم بسؤال", "الشرح بمثال", "تحقق فهم في الآخر"],
            "verdict": f"بروفة شرح من {len(st)} خطوة"}


def substitute_lesson(reason: str, core_objective: str = "") -> dict:
    """٥٠٧: الحصة البديلة — الحد الأدنى من الهدف لو المدرس غاب."""
    r = _w(reason)
    if not r:
        return {"ok": False, "verdict": "محتاج سبب الحصة البديلة"}
    c = _w(core_objective)
    if not c:
        return {"ok": True, "reason": r,
                "verdict": "محتاج الهدف الأساسي اللي لازم يتحقق في الحصة البديلة"}
    return {"ok": True, "reason": r, "objective": c,
            "plan": ["تثبيت الهدف الأساسي", "تمرين قصير", "واجب خفيف"],
            "verdict": f"حصة بديلة تحقق: {c}"}


def participation_distribution(students, questions: int = 3) -> dict:
    """٥٠٨: توزيع المشاركة — دور لكل طالب على عدد الأسئلة."""
    st = _list(students)
    if not st:
        return {"ok": False, "verdict": "محتاج أسماء الطلاب"}
    try:
        q = int(questions)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الأسئلة لازم رقم"}
    if q < 1:
        return {"ok": False, "verdict": "عدد الأسئلة لازم موجب"}
    plan = [{"student": st[i % len(st)], "question": (i % q) + 1} for i in range(max(q, len(st)))]
    covered = {p["student"] for p in plan}
    return {"ok": True, "plan": plan, "not_covered": [s for s in st if s not in covered],
            "verdict": f"{len(covered)} من {len(st)} لهم دور"}


def question_workshop(questions) -> dict:
    """٥٠٩: ورشة السؤال — السؤال يتحسن بعناصر واضحة."""
    qs = _list(questions)
    if not qs:
        return {"ok": False, "verdict": "محتاج أسئلة الورشة"}
    weak = [q for q in qs if len(q.split()) < 4]
    return {"ok": True, "questions": qs, "needs_rewrite": weak,
            "rule": "سؤال واضح: مطلوب + قيد + درجة",
            "verdict": f"{len(weak)} سؤال محتاج إعادة صياغة"}


def home_activity(lesson: str, minutes: int = 15) -> dict:
    """٥١٠: النشاط المنزلي — نشاط قصير مرتبط بالدرس مش واجب طويل."""
    l = _w(lesson)
    if not l:
        return {"ok": False, "verdict": "محتاج الدرس"}
    try:
        m = int(minutes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الدقايق لازم رقم"}
    if not 5 <= m <= 40:
        return {"ok": False, "verdict": "النشاط المنزلي بين ٥ و٤٠ دقيقة"}
    return {"ok": True, "lesson": l, "minutes": m,
            "shape": ["٣ أسئلة قصيرة", "مثال من الحياة", "سؤال واحد للشرح"],
            "verdict": f"نشاط منزلي {m} دقيقة على {l}"}


def experiment_log(entries) -> dict:
    """٥١١: سجل تجارب المدرس — إيه اللي نجح في الفصل."""
    rows = []
    for e in entries or []:
        if isinstance(e, dict) and _w(e.get("what")):
            rows.append({"what": _w(e.get("what")), "worked": bool(e.get("worked", False)),
                         "note": _w(e.get("note"))})
    if not rows:
        return {"ok": False, "verdict": "محتاج تجارب مسجلة"}
    worked = [r["what"] for r in rows if r["worked"]]
    return {"ok": True, "log": rows, "worked": worked,
            "verdict": f"{len(worked)} تجربة نجحت من {len(rows)}"}


def group_eve_review(topics, minutes: int = 60) -> dict:
    """٥١٢: مراجعة ليلة جماعية — توزيع المواضيع على وقت متاح."""
    ts = _list(topics)
    if not ts:
        return {"ok": False, "verdict": "محتاج مواضيع المراجعة"}
    try:
        m = int(minutes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الدقايق لازم رقم"}
    if m < 10:
        return {"ok": False, "verdict": "الوقت قصير جدًا"}
    per = round(m / len(ts), 1)
    return {"ok": True, "plan": [{"topic": t, "minutes": per} for t in ts],
            "verdict": f"{len(ts)} موضوع في {m} دقيقة = {per} لكل موضوع"}


def explain_for_layman(concept: str, analogy: str = "") -> dict:
    """٥١٣: شرح لغير المتخصص — تشبيه ومصطلحات بسيطة."""
    c = _w(concept)
    if not c:
        return {"ok": False, "verdict": "محتاج المفهوم"}
    a = _w(analogy)
    if not a:
        return {"ok": True, "concept": c,
                "verdict": "محتاج تشبيه من الحياة عشان الشرح يبقى لغير المتخصص"}
    return {"ok": True, "concept": c, "analogy": a,
            "verdict": f"{c} مشروح بتشبيه: {a}"}


def objection_handling(objections) -> dict:
    """٥١٤: إدارة الاعتراضات — كل اعتراض وردّه الهادي."""
    rows = []
    for o in objections or []:
        if isinstance(o, dict) and _w(o.get("objection")):
            rows.append({"objection": _w(o.get("objection")), "reply": _w(o.get("reply"))})
    if not rows:
        return {"ok": False, "verdict": "محتاج اعتراضات وردودها"}
    without = [r["objection"] for r in rows if not r["reply"]]
    return {"ok": True, "objections": rows, "unanswered": without,
            "verdict": (f"{len(without)} اعتراض بلا رد" if without
                        else f"{len(rows)} اعتراض بردودها")}


def orientation_plan(agenda) -> dict:
    """٥١٥: مخطط اللقاء التعريفي — أجندة بوقت لكل بند."""
    ag = _list(agenda)
    if not ag:
        return {"ok": False, "verdict": "محتاج أجندة اللقاء"}
    plan = [{"item": a, "minutes": 5} for a in ag]
    return {"ok": True, "plan": plan, "total_minutes": 5 * len(ag),
            "verdict": f"لقاء تعريفي في {5 * len(ag)} دقيقة"}

"""الأسرة والمدرس والفريق (chatgpt batch 03 medium): بوابة ولي الأمر بموافقة الطالب، التقرير
الأسبوعي، مشاركة النتائج بإذن محدد، إشعار الإنجاز، دليل دعم الأسرة، تقرير الغياب، خطة اجتماع
الأسرة، رسالة المدرس، ملاحظات المدرس، استقبال ملفاته، دفتر الحصص، مساحة الفصل، استبيان الفهم،
خطة الواجب، حصص التعويض، شروحات الطلاب، جلسة مذاكرة جماعية، تقسيم البحث، دمج أعمال الفريق،
محضر الاتفاق، المراجعة الزميلية، قاموس الفصل، مناقشة سؤال جماعية، مجموعات متوازنة، وتبادل
الكتب المسموح.

بنود: ٢٣١–٢٦٠ (chatgpt 03).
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


def parent_gate(consent: bool, shared_fields, max_reports_per_week: int = 2) -> dict:
    """٢٣١ و٢٣٩: بوابة ولي الأمر — بلا موافقة الطالب مفيش مشاركة، والوتيرة محدودة."""
    fields = _list(shared_fields)
    if not consent:
        return {"ok": True, "open": False,
                "verdict": "مفيش موافقة الطالب — مفيش بوابة ولا مشاركة"}
    if not fields:
        return {"ok": False, "verdict": "محتاج تحديد الحقول المسموح بمشاركتها"}
    try:
        rate = int(max_reports_per_week)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "وتيرة التقارير لازم رقم"}
    if rate < 1:
        return {"ok": False, "verdict": "وتيرة التقارير لازم ١ على الأقل"}
    return {"ok": True, "open": True, "fields": fields, "reports_per_week": rate,
            "verdict": f"البوابة مفتوحة على {len(fields)} حقل، وتقرير {rate} مرة أسبوعيًا كحد أقصى"}


def weekly_family_report(indicators, consent: bool) -> dict:
    """٢٣٢: تقرير الأسرة الأسبوعي من المؤشرات اللي وافق الطالب على مشاركتها بس."""
    if not consent:
        return {"ok": True, "sent": False, "verdict": "مفيش موافقة — مفيش تقرير"}
    rows = []
    for i in indicators or []:
        if isinstance(i, dict) and _w(i.get("name")) and i.get("shared"):
            rows.append({"name": _w(i.get("name")), "value": i.get("value")})
    if not rows:
        return {"ok": False, "verdict": "مفيش مؤشرات موافق على مشاركتها"}
    need_support = [r["name"] for r in rows if str(r.get("value")).strip() in ("ضعيف", "ناقص")]
    return {"ok": True, "sent": True, "report": rows, "needs_support": need_support,
            "verdict": f"تقرير بـ{len(rows)} مؤشر" +
                       (f"، ومحتاج دعم في: {'، '.join(need_support)}" if need_support else "")}


def share_results(consent: bool, recipient: str, fields) -> dict:
    """٢٣٤: إذن مشاركة النتائج — المستلم والحقول محددين، والإذن قابل للإلغاء."""
    if not consent:
        return {"ok": True, "shared": False,
                "verdict": "مفيش إذن محدد — مفيش مشاركة درجات"}
    r = _w(recipient)
    fs = _list(fields)
    if not r:
        return {"ok": False, "verdict": "محتاج تحديد المستلم"}
    if not fs:
        return {"ok": False, "verdict": "محتاج تحديد المعلومات المشاركة"}
    return {"ok": True, "shared": True, "recipient": r, "fields": fs, "revocable": True,
            "verdict": f"مشاركة {len(fs)} حقل مع {r} — والإذن يتلغي في أي وقت"}


def achievement_notice(achievement: str, consent: bool) -> dict:
    """٢٣٨: إشعار إنجاز للأسرة بموافقة الطالب، مش الأخبار السلبية بس."""
    a = _w(achievement)
    if not a:
        return {"ok": False, "verdict": "محتاج الإنجاز اللي هيتشارك"}
    if not consent:
        return {"ok": True, "sent": False, "verdict": "مفيش موافقة — مفيش إشعار"}
    return {"ok": True, "sent": True, "message": f"إنجاز: {a}",
            "verdict": "إشعار إنجاز موجز جاهز للأسرة"}


def family_support_guide(difficulty: str) -> dict:
    """٢٣٥: دليل دعم الأسرة — إرشاد عملي وأسئلة حوار غير ضاغطة."""
    d = _w(difficulty)
    guides = {"نسيان": ("مراجعة قصيرة متكررة", ["تحب أراجع معاك ٥ دقايق؟"]),
              "فهم": ("إعادة شرح بمثال من الحياة", ["إيه الجزء اللي مش واضح بالظبط؟"]),
              "تنظيم": ("جدول صغير مكتوب", ["نبدأ بأنهي مادة النهاردة؟"]),
              "قلق": ("تهدئة قبل المذاكرة", ["تحب نتكلم شوية قبل ما تبدأ؟"])}
    if d not in guides:
        return {"ok": False, "verdict": "نوع الصعوبة لازم: " + "، ".join(guides)}
    tip, questions = guides[d]
    return {"ok": True, "difficulty": d, "tip": tip, "questions": questions,
            "rule": "دعم بلا ضغط ولا مقارنة", "verdict": f"دعم {d}: {tip}"}


def absence_report(absent_days, affected_lessons) -> dict:
    """٢٣٦: تقرير الغياب والدروس المتأثرة وقائمة التعويض."""
    days = _list(absent_days)
    lessons = _list(affected_lessons)
    if not days:
        return {"ok": False, "verdict": "محتاج أيام الغياب"}
    if not lessons:
        return {"ok": False, "verdict": "محتاج الدروس المتأثرة"}
    return {"ok": True, "days": days, "lessons": lessons, "makeup": lessons,
            "verdict": f"{len(days)} يوم غياب أثّر على {len(lessons)} درس محتاج تعويض"}


def family_meeting_plan(points) -> dict:
    """٢٣٧: خطة اجتماع أسرة منظمة — نقاط، وقت لكل نقطة، وسجل اتفاقات."""
    ps = _list(points)
    if not ps:
        return {"ok": False, "verdict": "محتاج نقاط الاجتماع"}
    agenda = [{"point": p, "minutes": 5} for p in ps]
    return {"ok": True, "agenda": agenda, "total_minutes": 5 * len(ps),
            "agreements": [],
            "rule": "الاتفاقات تتسجل بموافقة الجميع — مفيش قرار مفروض",
            "verdict": f"اجتماع بـ{len(ps)} نقطة في {5 * len(ps)} دقيقة"}


def teacher_message(lesson: str, difficulty: str, teacher: str = "") -> dict:
    """٢٤٠ و٢٤٤: رسالة للمدرس تحدد موضع الصعوبة وتطلب شرحًا إضافيًا بأدب."""
    l, d = _w(lesson), _w(difficulty)
    if not l or not d:
        return {"ok": False, "verdict": "محتاج الدرس وموضع الصعوبة"}
    who = _w(teacher) or "حضرتك"
    msg = (f"السلام عليكم {who}، عندي صعوبة في «{d}» داخل درس {l}، "
           f"ممكن حضرتك توضحها لي؟ وشكرًا.")
    return {"ok": True, "message": msg,
            "verdict": "رسالة محددة ومهذبة جاهزة للإرسال"}


def teacher_notes(note: str, subject: str = "", lesson: str = "", notes=None) -> dict:
    """٢٤١: دفتر ملاحظات المدرس — كل ملاحظة مربوطة بمادة ودرس وقابلة للبحث."""
    n = _w(note)
    if not n:
        return {"ok": False, "verdict": "محتاج نص الملاحظة"}
    store = list(notes or []) + [{"note": n, "subject": _w(subject), "lesson": _w(lesson)}]
    return {"ok": True, "notes": store, "count": len(store),
            "verdict": f"الملاحظة اتسجلت ({len(store)} ملاحظة)"}


def file_intake(filename: str, subject: str = "", date: str = "") -> dict:
    """٢٤٢: استقبال ملفات المدرس وتصنيفها بالمادة والتاريخ."""
    f = _w(filename)
    if not f:
        return {"ok": False, "verdict": "محتاج اسم الملف"}
    s = _w(subject)
    if not s:
        return {"ok": False, "verdict": "محتاج المادة قبل التصنيف"}
    d = _w(date)
    if d and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
        return {"ok": False, "verdict": "التاريخ لازم YYYY-MM-DD"}
    return {"ok": True, "file": f, "subject": s, "date": d,
            "folder": f"{s}/{'بدون تاريخ' if not d else d}",
            "verdict": f"{f} اتصنف في {s}"}


def lesson_log(title: str, points, homework: str = "") -> dict:
    """٢٤٣: دفتر الحصص — عنوان الحصة ونقاط الطالب والواجب المرتبط."""
    t = _w(title)
    ps = _list(points)
    if not t:
        return {"ok": False, "verdict": "محتاج عنوان الحصة"}
    if not ps:
        return {"ok": False, "verdict": "محتاج نقاط الحصة"}
    return {"ok": True, "title": t, "points": ps, "homework": _w(homework),
            "verdict": f"حصة «{t}» بـ{len(ps)} نقطة"}


def class_space(subject: str, files, pinned=None) -> dict:
    """٢٤٥ و٢٥٠: مساحة الفصل — ملفات مصنفة، والمثبت والمعتمد من المشرف بس."""
    s = _w(subject)
    fs = _list(files)
    if not s:
        return {"ok": False, "verdict": "محتاج المادة"}
    if not fs:
        return {"ok": False, "verdict": "محتاج ملفات المساحة"}
    pin = [p for p in _list(pinned) if p in fs]
    return {"ok": True, "subject": s, "files": fs, "pinned": pin,
            "verdict": f"مساحة {s}: {len(fs)} ملف، منهم {len(pin)} مثبت"}


def pulse_survey(question: str, responses) -> dict:
    """٢٤٦: استبيان فهم الحصة — ملخص النقاط اللي محتاجة إعادة توضيح."""
    q = _w(question)
    if not q:
        return {"ok": False, "verdict": "محتاج سؤال الاستبيان"}
    rs = [_w(r.get("answer") if isinstance(r, dict) else r) for r in (responses or [])]
    rs = [r for r in rs if r]
    if not rs:
        return {"ok": False, "verdict": "مفيش إجابات"}
    unclear = [r for r in rs if r in ("مش واضح", "مش فاهم", "ناقص")]
    share = round(100 * len(unclear) / len(rs))
    return {"ok": True, "responses": len(rs), "unclear": len(unclear), "percent": share,
            "verdict": f"{share}٪ من الإجابات مش واضحة — يحتاج إعادة توضيح"}


def assignment_plan(text: str) -> dict:
    """٢٤٧: خطة الواجب — المطلوب والمواعيد والشروط، وبلا حل نيابة عن الطالب."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج نص التكليف"}
    tasks = [s.strip() for s in re.split(r"[.،؛]", t) if s.strip()]
    dates = re.findall(r"\d{4}-\d{2}-\d{2}", t)
    return {"ok": True, "requirements": tasks, "dates": dates,
            "rule": "خطة تنفيذ بس — الحل بيعمله الطالب",
            "verdict": f"{len(tasks)} مطلوب" + (f" و{len(dates)} تاريخ" if dates else "")}


def makeup_sessions(missed, scheduled=None) -> dict:
    """٢٤٨: منظم حصص التعويض — تفضل مفتوحة لحد ما تتم."""
    ms = _list(missed)
    done = _list(scheduled)
    if not ms:
        return {"ok": False, "verdict": "مفيش حصص فائتة مسجلة"}
    open_items = [m for m in ms if m not in done]
    return {"ok": True, "open": open_items, "done": [m for m in ms if m in done],
            "verdict": (f"{len(open_items)} حصة تعويض لسه مفتوحة" if open_items
                        else "كل حصص التعويض اتغطت")}


def student_explanations(items) -> dict:
    """٢٤٩: شروحات الطلاب — كل شرح بمادته وموضوعه وقابل للإبلاغ عن خطأ."""
    rows = []
    for i in items or []:
        if not isinstance(i, dict):
            continue
        text = _w(i.get("text"))
        subject = _w(i.get("subject"))
        topic = _w(i.get("topic"))
        if text and subject and topic:
            rows.append({"text": text, "subject": subject, "topic": topic,
                         "reported": bool(i.get("reported"))})
    if not rows:
        return {"ok": False, "verdict": "محتاج شروحات بمادة وموضوع"}
    return {"ok": True, "explanations": rows,
            "verdict": f"{len(rows)} شرح متاح، وفيه إبلاغ عن أخطاء"}


def group_session(date: str, topic: str, attendees=None) -> dict:
    """٢٥١: جلسة مذاكرة جماعية — موعد وموضوع وحضور."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", _w(date)):
        return {"ok": False, "verdict": "تاريخ الجلسة لازم YYYY-MM-DD"}
    t = _w(topic)
    if not t:
        return {"ok": False, "verdict": "محتاج موضوع الجلسة"}
    att = _list(attendees)
    return {"ok": True, "date": _w(date), "topic": t, "attendees": att,
            "verdict": f"جلسة «{t}» في {_w(date)} بـ{len(att)} حاضر"}


def split_project(parts, members) -> dict:
    """٢٥٢ و٢٥٨: تقسيم البحث وتوثيق صاحب كل جزء بتاريخه."""
    ps = _list(parts)
    ms = _list(members)
    if not ps:
        return {"ok": False, "verdict": "محتاج أجزاء المشروع"}
    if not ms:
        return {"ok": False, "verdict": "محتاج أعضاء الفريق"}
    plan = []
    for i, p in enumerate(ps):
        plan.append({"part": p, "owner": ms[i % len(ms)], "status": "لم يبدأ"})
    covered = {p["owner"] for p in plan}
    return {"ok": True, "plan": plan, "unassigned_members": [m for m in ms if m not in covered],
            "rule": "اسم صاحب كل جزء يتسجل — مجهود حد ما يتحسبش لغيره",
            "verdict": f"{len(ps)} جزء على {len(covered)} عضو"}


def merge_team_work(files) -> dict:
    """٢٥٣: دمج أعمال الفريق بترتيب الأقسام ونسخة موحدة قابلة للمراجعة."""
    rows = []
    for f in files or []:
        if not isinstance(f, dict):
            continue
        section = _w(f.get("section"))
        content = _w(f.get("content") or f.get("file"))
        owner = _w(f.get("owner"))
        if section and content:
            rows.append({"section": section, "content": content, "owner": owner})
    if not rows:
        return {"ok": False, "verdict": "محتاج ملفات المشاركين بأقسامها"}
    order = {"مقدمة": 0, "متن": 1, "خاتمة": 2}
    rows.sort(key=lambda r: (order.get(r["section"], 1), r["section"]))
    missing = [m for m in ("مقدمة", "خاتمة") if m not in {r["section"] for r in rows}]
    return {"ok": True, "merged": rows, "missing_sections": missing,
            "verdict": f"{len(rows)} جزء اترتبوا" +
                       (f"، وناقص: {'، '.join(missing)}" if missing else "")}


def team_agreement(decisions) -> dict:
    """٢٥٤: محضر اتفاق الفريق — كل قرار ومسؤوله."""
    rows = []
    for d in decisions or []:
        if not isinstance(d, dict):
            continue
        text = _w(d.get("decision"))
        owner = _w(d.get("owner"))
        if text and owner:
            rows.append({"decision": text, "owner": owner})
    if not rows:
        return {"ok": False, "verdict": "كل قرار محتاج نص ومسؤول"}
    return {"ok": True, "decisions": rows,
            "verdict": f"{len(rows)} قرار بمسؤولهم، ومتاح للمراجعة بعدين"}


def peer_review(criteria, notes, both_consented: bool = False) -> dict:
    """٢٥٥: مراجعة زميلية بموافقة الطرفين ومعايير مشتركة وملاحظات محددة."""
    cs = _list(criteria)
    ns = _list(notes)
    if not both_consented:
        return {"ok": True, "shared": False,
                "verdict": "محتاج موافقة الطرفين قبل تبادل العمل"}
    if not cs:
        return {"ok": False, "verdict": "محتاج معايير التقييم المشتركة"}
    if not ns:
        return {"ok": False, "verdict": "محتاج ملاحظات محددة"}
    rude = [n for n in ns if any(w in n for w in ("فاشل", "غبي", "مبتفهمش"))]
    if rude:
        return {"ok": False, "rude": rude, "verdict": "ملاحظات فيها إساءة — تتكتب باحترام"}
    return {"ok": True, "shared": True, "criteria": cs, "notes": ns,
            "verdict": f"{len(ns)} ملاحظة على {len(cs)} معيار"}


def class_glossary(terms) -> dict:
    """٢٥٦: قاموس الفصل — المصطلح يتعتمد بعد مراجعة تعريفه، ومعه مثال."""
    rows = []
    for t in terms or []:
        if not isinstance(t, dict):
            continue
        term = _w(t.get("term"))
        definition = _w(t.get("definition"))
        if not term:
            continue
        rows.append({"term": term, "definition": definition,
                     "example": _w(t.get("example")),
                     "approved": bool(definition) and bool(t.get("reviewed"))})
    if not rows:
        return {"ok": False, "verdict": "محتاج مصطلحات الفصل"}
    pending = [r["term"] for r in rows if not r["approved"]]
    return {"ok": True, "terms": rows, "pending": pending,
            "verdict": f"{len(rows)} مصطلح، و{len(pending)} مستني مراجعة"}


def group_question(question: str, attempts) -> dict:
    """٢٥٧: مناقشة سؤال جماعية — تجميع المحاولات وتلخيص الأفكار بعد المراجعة."""
    q = _w(question)
    if not q:
        return {"ok": False, "verdict": "محتاج السؤال"}
    ats = []
    for a in attempts or []:
        if isinstance(a, dict):
            text = _w(a.get("attempt"))
            reviewed = bool(a.get("reviewed"))
        else:
            text, reviewed = _w(a), False
        if text:
            ats.append({"attempt": text, "reviewed": reviewed})
    if not ats:
        return {"ok": False, "verdict": "مفيش محاولات مناقشة"}
    good = [a["attempt"] for a in ats if a["reviewed"]]
    return {"ok": True, "question": q, "attempts": ats, "summary": good,
            "verdict": (f"{len(good)} فكرة صح بعد المراجعة من {len(ats)} محاولة"
                        if good else "لسه محتاج مراجعة قبل التلخيص")}


def balanced_groups(members, subjects) -> dict:
    """٢٥٩: مجموعات مراجعة متوازنة بأدوار وهدف لكل جلسة."""
    ms = _list(members)
    subs = _list(subjects)
    if not ms:
        return {"ok": False, "verdict": "محتاج أعضاء المجموعة"}
    if not subs:
        return {"ok": False, "verdict": "محتاج المواد المشتركة"}
    roles = ("قائد", "مقرر", "سؤال", "وقت")
    groups = []
    for i, m in enumerate(ms):
        groups.append({"member": m, "role": roles[i % len(roles)],
                       "goal": f"مراجعة {subs[i % len(subs)]}"})
    return {"ok": True, "groups": groups,
            "verdict": f"{len(ms)} عضو بأدوار موزعة على {len(subs)} مادة"}


def book_exchange(books) -> dict:
    """٢٦٠: تبادل الكتب المسموح — المتاح والمستعار وحالة الإرجاع."""
    rows = []
    for b in books or []:
        if not isinstance(b, dict):
            continue
        title = _w(b.get("title"))
        owner = _w(b.get("owner"))
        if not title:
            continue
        rows.append({"title": title, "owner": owner,
                     "available": bool(b.get("available", True)),
                     "borrowed_by": _w(b.get("borrowed_by"))})
    if not rows:
        return {"ok": False, "verdict": "محتاج كتب المتاحة للتبادل"}
    available = [r["title"] for r in rows if r["available"]]
    out = [r["title"] for r in rows if not r["available"] and not r["borrowed_by"]]
    return {"ok": True, "books": rows, "available": available, "unknown_holder": out,
            "verdict": f"{len(available)} كتاب متاح، و{len(out)} مستعار بلا تحديد مستعير"}

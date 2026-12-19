"""تدفّق ورقة الامتحان (gemini batch 07 medium): تنبيه نصف الوقت، حفظ المسودات عند انتهاء
الوقت، تقرير تردد التغيير، جولات حل متدرجة، ملخص ختام الامتحان، جدولة مراجعة الأخطاء،
تأكيد التسليم اليدوي، المقارنة الجانبية بنموذج الإجابة، سبب الخطأ تحت الوقت، والمراجعة
على الأسئلة المشكوك فيها.

بنود: ٦١٥، ٦١٧، ٦١٨، ٦٢٧، ٦٣٣، ٦٣٤، ٦٣٨، ٦٣٩، ٧٤٤، ٧٤٥.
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


def half_time_alert(question: str, allocated_min: float, spent_min: float,
                    answered: bool = False) -> dict:
    """٦١٥: تنبيه انقضاء نصف الوقت على سؤال واحد — يكمل ولا يتجمد."""
    q = _w(question)
    if not q:
        return {"ok": False, "verdict": "محتاج السؤال اللي عليه التنبيه"}
    try:
        alloc, spent = float(allocated_min), float(spent_min)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الزمن لازم أرقام"}
    if alloc <= 0 or spent < 0:
        return {"ok": False, "verdict": "زمن غير صالح"}
    half = spent >= alloc / 2
    return {"ok": True, "half_used": half, "answered": bool(answered),
            "alert": half and not answered,
            "verdict": ("نص الوقت عدّى والسؤال لسه مفتوح — انتقل وارجعله"
                        if half and not answered else "الوقت لسه في المتاح")}


def save_drafts(answers, time_up: bool = True) -> dict:
    """٦١٧: حفظ المسودات لحظيًا عند انتهاء الوقت — الإجابات الجزئية ماتضيعش."""
    items = []
    for a in answers or []:
        if isinstance(a, dict):
            qid = _w(a.get("question_id") or a.get("id"))
            text = _w(a.get("text") or a.get("answer"))
        else:
            qid, text = "", _w(a)
        if text:
            items.append({"question_id": qid, "text": text, "partial": True})
    if not items:
        return {"ok": False, "verdict": "مفيش إجابات محفوظة أحفظها"}
    return {"ok": True, "saved": items, "time_up": bool(time_up),
            "rule": "المسودة تتحفظ وتتعرض للطالب بعد التسليم — مفيش ضياع",
            "verdict": f"{len(items)} مسودة محفوظة" + (" (الوقت خلص)" if time_up else "")}


def change_frequency(changes) -> dict:
    """٦١٨: تقرير زمن التردد — كثرة تغيير الاختيار إشارة مشكوك فيها مش نشاط."""
    rows = []
    for c in changes or []:
        if isinstance(c, dict):
            qid = _w(c.get("question_id") or c.get("id"))
            n = c.get("changes")
        else:
            qid, n = _w(c), None
        try:
            n = int(n) if n is not None else 0
        except (TypeError, ValueError):
            return {"ok": False, "verdict": "عدد التغييرات لازم رقم"}
        if not qid:
            return {"ok": False, "verdict": "كل تغيير محتاج رقم السؤال"}
        rows.append({"question_id": qid, "changes": n, "shaky": n >= 2})
    if not rows:
        return {"ok": False, "verdict": "مفيش تغييرات أسجلها"}
    shaky = [r["question_id"] for r in rows if r["shaky"]]
    return {"ok": True, "rows": rows, "shaky": shaky,
            "verdict": (f"{len(shaky)} سؤال اتغير أكتر من مرة — يحتاج مراجعة"
                        if shaky else "التغييرات طبيعية")}


def round_structure(questions, rounds: int = 3) -> dict:
    """٦٢٧: تقسيم الامتحان لجولات حل — مش ترتيب صارم من أول سؤال."""
    qs = _list(questions)
    if not qs:
        return {"ok": False, "verdict": "محتاج أسئلة الامتحان"}
    try:
        r = int(rounds)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الجولات لازم رقم"}
    if not 2 <= r <= 4:
        return {"ok": False, "verdict": "الجولات بين ٢ و٤"}
    per = max(1, len(qs) // r)
    plan = []
    for i in range(r):
        chunk = qs[i * per:(i + 1) * per] if i < r - 1 else qs[i * per:]
        plan.append({"round": i + 1, "questions": chunk,
                     "goal": ("الأسهل أولًا" if i == 0 else
                              "الباقي بالدرجة" if i == 1 else "مراجعة المتعثر")})
    return {"ok": True, "plan": plan,
            "verdict": f"{len(qs)} سؤال في {r} جولات"}


def exam_summary(strengths, weaknesses) -> dict:
    """٦٣٣: ملخص ختام الامتحان — نقاط القوة والضعف مش درجة إجمالية بس."""
    st = _list(strengths)
    wk = _list(weaknesses)
    if not st and not wk:
        return {"ok": False, "verdict": "محتاج نقاط القوة أو الضعف"}
    nxt = wk[0] if wk else st[0]
    return {"ok": True, "strengths": st, "weaknesses": wk, "next_focus": nxt,
            "verdict": f"{len(st)} قوة و{len(wk)} ضعف، والتركيز الجاي على: {nxt}"}


def schedule_error_review(errors, days=(1, 3, 7)) -> dict:
    """٦٣٤: جدولة مراجعة أسئلة الامتحان الخاطئة بفواصل متباعدة."""
    es = _list(errors)
    if not es:
        return {"ok": False, "verdict": "محتاج أسئلة الامتحان اللي غلطت فيها"}
    ds = []
    for d in days or ():
        try:
            ds.append(int(d))
        except (TypeError, ValueError):
            return {"ok": False, "verdict": "أيام المراجعة لازم أرقام"}
    if not ds or any(d <= 0 for d in ds):
        return {"ok": False, "verdict": "أيام المراجعة لازم أرقام موجبة"}
    plan = [{"error": e, "review_in_days": ds} for e in es]
    return {"ok": True, "plan": plan,
            "verdict": f"{len(es)} خطأ مجدول على {len(ds)} موعد مراجعة"}


def confirm_submit(answered: int, total: int, confirmed: bool = False,
                   time_up: bool = False) -> dict:
    """٦٣٨: تأكيد صريح قبل التسليم اليدوي المبكر — ضغطة بالغلط ماتنهيش الامتحان."""
    try:
        a, t = int(answered), int(total)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الأسئلة لازم أرقام"}
    if t < 1 or a < 0 or a > t:
        return {"ok": False, "verdict": "عدد أسئلة غير صالح"}
    left = t - a
    if time_up:
        return {"ok": True, "submitted": True, "left": left,
                "verdict": "الوقت خلص — تسليم تلقائي"}
    if left and not confirmed:
        return {"ok": True, "submitted": False, "left": left, "needs_confirm": True,
                "verdict": f"فاضل {left} سؤال — محتاج تأكيد صريح قبل التسليم"}
    return {"ok": True, "submitted": True, "left": left,
            "verdict": "التسليم مؤكد"}


def side_by_side(student_answer: str, model_answer: str) -> dict:
    """٦٣٩: مقارنة الإجابة بنموذج الإجابة جانبًا بجانب، مش تنقل ذهابًا وإيابًا."""
    s, m = _w(student_answer), _w(model_answer)
    if not s or not m:
        return {"ok": False, "verdict": "محتاج الإجابة والنموذج الاتنين"}
    st, mt = set(s.split()), set(m.split())
    shared = [w for w in m.split() if w in st]
    missing = [w for w in m.split() if w not in st]
    return {"ok": True, "student": s, "model": m,
            "shared": len(shared), "missing": missing[:10],
            "verdict": f"{len(shared)} كلمة مشتركة، وناقص {len(missing)}"}


def time_error_cause(cause: str) -> dict:
    """٧٤٤: السبب الحقيقي للخطأ تحت الوقت — ضيق وقت مش زي الجهل أو السهو."""
    c = _w(cause)
    table = {"وقت": ("ضيق وقت", "توزيع الوقت"),
             "جهل": ("نقص معرفة", "مراجعة القاعدة"),
             "سهو": ("سهو", "تدريب الانتباه قبل التسليم"),
             "قراءة": ("قراءة السؤال", "قراءة السؤال مرتين"),
             "خلط": ("خلط بين حكمين", "جدول فروق")}
    if c not in table:
        return {"ok": False, "verdict": "السبب لازم: " + "، ".join(table)}
    kind, fix = table[c]
    return {"ok": True, "cause": c, "kind": kind, "fix": fix,
            "rule": "خطأ الوقت بيتحل بتوزيع، مش بمراجعة المنهج كله",
            "verdict": f"{kind} — العلاج: {fix}"}


def doubtful_only(flags) -> dict:
    """٧٤٥: إظهار الأسئلة المشكوك فيها بس للمراجعة السريعة."""
    items = []
    for f in flags or []:
        if isinstance(f, dict):
            qid = _w(f.get("question_id") or f.get("id"))
            unsure = bool(f.get("unsure"))
        else:
            qid, unsure = _w(f), True
        if not qid:
            continue
        if unsure:
            items.append(qid)
    if not flags:
        return {"ok": False, "verdict": "مفيش أسئلة متعلّمة"}
    return {"ok": True, "doubtful": items,
            "verdict": (f"{len(items)} سؤال مشكوك فيه للمراجعة" if items
                        else "مفيش سؤال متعلّم كمشكوك فيه")}

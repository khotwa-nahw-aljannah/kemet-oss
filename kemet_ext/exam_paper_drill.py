"""تدريب ورقة الامتحان (chatgpt batch 03 medium): محلل ورقة الامتحان، مدرب اختيار السؤال،
مراجعة ورقة الإجابة، تدريب قراءة التعليمات، تدريب ورقة الإجابة، مراجعة البيانات الشخصية،
محاكي الورقة، وتدريب اكتشاف السؤال المضلل.

بنود: ٢٢١، ٢٢٢، ٢٢٣، ٢٢٤، ٢٢٥، ٢٢٦، ٢٢٧، ٢٢٨.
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


def paper_analysis(questions) -> dict:
    """٢٢١: محلل ورقة الامتحان — عدد الأسئلة والدرجات ونوع كل سؤال."""
    rows = []
    for q in questions or []:
        if not isinstance(q, dict):
            continue
        kind = _w(q.get("kind"))
        try:
            marks = float(q.get("marks") or 0)
        except (TypeError, ValueError):
            return {"ok": False, "verdict": "درجة السؤال لازم رقم"}
        if kind:
            rows.append({"kind": kind, "marks": marks})
    if not rows:
        return {"ok": False, "verdict": "محتاج أسئلة الورقة بدرجاتها"}
    total = sum(r["marks"] for r in rows)
    by_kind = {}
    for r in rows:
        by_kind[r["kind"]] = round(by_kind.get(r["kind"], 0) + r["marks"], 2)
    heaviest = max(by_kind.items(), key=lambda kv: kv[1])
    return {"ok": True, "questions": len(rows), "total_marks": total, "by_kind": by_kind,
            "heaviest": heaviest[0],
            "verdict": f"{len(rows)} سؤال بـ{total} درجة، وأثقل نوع: {heaviest[0]}"}


def choose_question(questions, remaining_minutes: float) -> dict:
    """٢٢٢: مدرب اختيار السؤال — الأنسب للوقت المتبقي والدرجة."""
    try:
        left = float(remaining_minutes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الوقت المتبقي لازم رقم"}
    if left <= 0:
        return {"ok": False, "verdict": "الوقت المتبقي لازم يكون موجب"}
    rows = []
    for q in questions or []:
        if not isinstance(q, dict):
            continue
        name = _w(q.get("name") or q.get("question"))
        try:
            need = float(q.get("minutes") or 0)
            marks = float(q.get("marks") or 0)
        except (TypeError, ValueError):
            return {"ok": False, "verdict": "وقت السؤال ودرجته لازم أرقام"}
        if name:
            rows.append({"question": name, "minutes": need, "marks": marks,
                         "fits": need <= left})
    if not rows:
        return {"ok": False, "verdict": "محتاج أسئلة بأوقاتها ودرجاتها"}
    fits = [r for r in rows if r["fits"]]
    if not fits:
        return {"ok": True, "choice": None, "fits": [],
                "verdict": "مفيش سؤال بيدخل في الوقت المتبقي — راجع الأسهل والأعلى درجة"}
    best = max(fits, key=lambda r: (r["marks"] / r["minutes"] if r["minutes"] else r["marks"]))
    return {"ok": True, "choice": best, "fits": [r["question"] for r in fits],
            "verdict": f"ابدأ بـ{best['question']} — أعلى عائد للوقت"}


def answer_sheet_review(sections) -> dict:
    """٢٢٣: مراجعة ورقة الإجابة — كل قسم مكتوب ولا فاضي، والناقص يتقال."""
    rows = []
    for s in sections or []:
        if not isinstance(s, dict):
            continue
        name = _w(s.get("name"))
        answered = bool(s.get("answered"))
        if name:
            rows.append({"section": name, "answered": answered})
    if not rows:
        return {"ok": False, "verdict": "محتاج أقسام ورقة الإجابة"}
    empty = [r["section"] for r in rows if not r["answered"]]
    return {"ok": True, "sections": rows, "empty": empty,
            "verdict": (f"{len(empty)} قسم فاضي: {'، '.join(empty)}" if empty
                        else "كل الأقسام فيها إجابة")}


def read_instructions(text: str, must_find) -> dict:
    """٢٢٤: تدريب قراءة التعليمات — المطلوب والممنوع والدرجة قبل البدء."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج نص التعليمات"}
    need = _list(must_find)
    if not need:
        return {"ok": False, "verdict": "محتاج العناصر اللي لازم تتلاحظ"}
    found = [n for n in need if n in t]
    missing = [n for n in need if n not in t]
    return {"ok": True, "found": found, "missing": missing,
            "verdict": (f"لاحظت {len(found)} من {len(need)}" +
                        (f"، وفاتك: {'، '.join(missing)}" if missing else ""))}


def sheet_drill(steps) -> dict:
    """٢٢٥: تدريب ورقة الإجابة — ترتيب خطوات الكتابة من الترويسة للتسليم."""
    st = _list(steps)
    if not st:
        return {"ok": False, "verdict": "محتاج خطوات كتابة الورقة"}
    required = ["الترويسة", "رقم السؤال", "الإجابة", "المراجعة"]
    missing = [r for r in required if not any(r in s for s in st)]
    return {"ok": True, "steps": st, "missing": missing,
            "verdict": (f"ناقص في الورقة: {'، '.join(missing)}" if missing
                        else "خطوات الورقة كاملة")}


def personal_data_check(fields) -> dict:
    """٢٢٦: مراجعة البيانات الشخصية في الترويسة قبل التسليم."""
    if not isinstance(fields, dict):
        return {"ok": False, "verdict": "محتاج بيانات الترويسة كحقول"}
    required = ("الاسم", "الصف", "الشعبة", "رقم الجلوس")
    missing = [f for f in required if not _w(fields.get(f))]
    return {"ok": True, "missing": missing,
            "verdict": (f"ناقص في الترويسة: {'، '.join(missing)}" if missing
                        else "بيانات الترويسة كاملة")}


def sheet_simulator(total_questions: int, minutes: int) -> dict:
    """٢٢٧: محاكي ورقة الإجابة — زمن لكل سؤال بنفس ظروف الورقة."""
    try:
        q = int(total_questions)
        m = int(minutes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الأسئلة والدقايق لازم أرقام"}
    if q < 1 or m < 1:
        return {"ok": False, "verdict": "عدد الأسئلة والدقايق لازم موجبين"}
    per = round(m / q, 1)
    return {"ok": True, "questions": q, "minutes": m, "per_question": per,
            "verdict": f"{q} سؤال في {m} دقيقة = {per} دقيقة للسؤال"}


def misleading_question(question: str, trap: str = "") -> dict:
    """٢٢٨: اكتشاف السؤال المضلل — كلمة القيد أو الاستثناء اللي بتغيّر المطلوب."""
    q = _w(question)
    if not q:
        return {"ok": False, "verdict": "محتاج نص السؤال"}
    markers = ("إلا", "ما عدا", "غير", "ليس", "خطأ", "لا ", "أيًّا")
    found = [m for m in markers if m in q]
    t = _w(trap)
    if t and t not in q:
        return {"ok": False, "verdict": "القيد اللي حددته مش موجود في السؤال"}
    return {"ok": True, "markers": found, "trap": t,
            "verdict": ("السؤال فيه قيد: " + "، ".join(found)) if found
                       else "مفيش قيد ظاهر في السؤال"}

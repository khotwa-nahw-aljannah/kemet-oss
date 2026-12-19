"""تدريبات تصحيح المقالي (chatgpt batch 05 medium): محكمة الإجابة، بنك أخطاء المصحح، تدريب
الشفوي المفاجئ، مراجعة إجابة ناقصة، مترجم تعليمات المصحح، مدرب إدارة كراسة الإجابة، تدريب
الدفاع عن الإجابة، محاكاة لجنة الشفوي، كاشف الإجابة الملتفة، تدريب اختيار ترتيب الحل، ومراجعة
اعتراض التصحيح.

بنود: ٤٥١، ٤٥٤، ٤٥٦، ٤٥٧، ٤٥٨، ٤٦٠، ٤٦١، ٤٦٢، ٤٦٣، ٤٦٤، ٤٦٥.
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


def answer_court(claim: str, evidence: str = "", rebuttal: str = "") -> dict:
    """٤٥١: محكمة الإجابة — ادعاء الطالب ودليله ورد المصحح، والحكم بعد الثلاثة."""
    c = _w(claim)
    if not c:
        return {"ok": False, "verdict": "محتاج ادعاء الطالب"}
    e, r = _w(evidence), _w(rebuttal)
    if not e:
        return {"ok": True, "ruling": "مؤجل", "reason": "مفيش دليل من الطالب",
                "verdict": "الحكم مؤجل لحد ما الطالب يجيب دليل"}
    if not r:
        return {"ok": True, "ruling": "للطالب", "reason": "المصحح مردش",
                "verdict": "الحكم للطالب — المصحح مردش على الدليل"}
    return {"ok": True, "ruling": "يحتاج مراجعة بشرية", "claim": c, "evidence": e,
            "rebuttal": r, "verdict": "الطرفين عندهم حجة — مراجعة بشرية"}


def grader_error_bank(errors) -> dict:
    """٤٥٤: بنك أخطاء المصحح — الأخطاء المتكررة في التصحيح بتتحول لقواعد."""
    rows = []
    for e in errors or []:
        if not isinstance(e, dict):
            continue
        kind = _w(e.get("kind"))
        if not kind:
            continue
        rows.append({"kind": kind, "note": _w(e.get("note"))})
    if not rows:
        return {"ok": False, "verdict": "محتاج أخطاء المصحح"}
    counts = {}
    for r in rows:
        counts[r["kind"]] = counts.get(r["kind"], 0) + 1
    top = max(counts.items(), key=lambda kv: kv[1])
    return {"ok": True, "bank": rows, "by_kind": counts, "top": top[0],
            "verdict": f"{len(rows)} خطأ، الأكثر تكرارًا: {top[0]} ({top[1]})"}


def oral_surprise(questions, minutes: int = 5) -> dict:
    """٤٥٦: تدريب الشفوي المفاجئ — أسئلة سريعة بلا تحضير مسبق."""
    qs = _list(questions)
    if not qs:
        return {"ok": False, "verdict": "محتاج أسئلة الشفوي"}
    try:
        m = int(minutes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الدقايق لازم رقم"}
    if m < 1:
        return {"ok": False, "verdict": "الدقايق لازم ١ على الأقل"}
    per = round(m * 60 / len(qs), 1)
    return {"ok": True, "questions": qs, "seconds_each": per,
            "verdict": f"{len(qs)} سؤال في {m} دقيقة = {per} ثانية للسؤال"}


def incomplete_answer(answer: str, required) -> dict:
    """٤٥٧: مراجعة إجابة ناقصة — الناقص يتقال بالاسم مش بدرجة ناقصة صامتة."""
    a = _w(answer)
    need = _list(required)
    if not a:
        return {"ok": False, "verdict": "محتاج الإجابة"}
    if not need:
        return {"ok": False, "verdict": "محتاج عناصر الإجابة"}
    missing = [n for n in need if n not in a]
    return {"ok": True, "present": [n for n in need if n in a], "missing": missing,
            "verdict": (f"ناقص: {'، '.join(missing)}" if missing else "الإجابة كاملة")}


def grader_instructions(text: str) -> dict:
    """٤٥٨: مترجم تعليمات المصحح — التعليمات تتحول لخطوات تنفيذ."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج نص تعليمات المصحح"}
    steps = [s.strip() for s in re.split(r"[.،؛]", t) if s.strip()]
    marks = re.findall(r"\d+\s*(?:درجة|نقطة)", t)
    return {"ok": True, "steps": steps, "marks": marks,
            "verdict": f"{len(steps)} خطوة" + (f" و{len(marks)} توزيع درجات" if marks else "")}


def sheet_management(total_questions: int, minutes: int) -> dict:
    """٤٦٠: مدرب إدارة كراسة الإجابة — تقسيم الصفحات والوقت على الأسئلة."""
    try:
        q = int(total_questions)
        m = int(minutes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأسئلة والدقايق لازم أرقام"}
    if q < 1 or m < 1:
        return {"ok": False, "verdict": "القيم لازم موجبة"}
    return {"ok": True, "questions": q, "minutes": m,
            "plan": ["اكتب الترويسة أولًا", "سيب صفحة لكل سؤال مقالي",
                     "راجع آخر ٥ دقايق"],
            "verdict": f"{q} سؤال في {m} دقيقة مع خطة صفحات"}


def defend_answer(answer: str, reasons) -> dict:
    """٤٦١: تدريب الدفاع عن الإجابة — الحجة والدليل مش التمسك بالرأي."""
    a = _w(answer)
    rs = _list(reasons)
    if not a:
        return {"ok": False, "verdict": "محتاج الإجابة"}
    if not rs:
        return {"ok": False, "verdict": "محتاج أسباب الدفاع"}
    strong = [r for r in rs if any(k in r for k in ("دليل", "نص", "قاعدة", "مثال"))]
    return {"ok": True, "reasons": rs, "supported": strong,
            "verdict": f"{len(strong)} سبب مسنود من {len(rs)}"}


def oral_committee(questions, answers=None) -> dict:
    """٤٦٢: محاكاة لجنة الشفوي — أسئلة متتابعة ووقت لكل إجابة."""
    qs = _list(questions)
    if not qs:
        return {"ok": False, "verdict": "محتاج أسئلة اللجنة"}
    if answers is None:
        return {"ok": True, "questions": qs, "verdict": f"لجنة من {len(qs)} سؤال — جاهزة"}
    ans = _list(answers)
    if len(ans) != len(qs):
        return {"ok": False, "verdict": "عدد الإجابات لازم يساوي عدد الأسئلة"}
    return {"ok": True, "questions": qs, "answers": ans,
            "verdict": f"{len(ans)} إجابة قدّام اللجنة"}


def winding_answer(answer: str, max_words: int = 80) -> dict:
    """٤٦٣: كاشف الإجابة الملتفة — الكلام الكتير بلا عناصر مش إجابة."""
    a = _w(answer)
    if not a:
        return {"ok": False, "verdict": "محتاج الإجابة"}
    try:
        m = int(max_words)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "حد الكلمات لازم رقم"}
    words = len(a.split())
    filler = [w for w in ("في الحقيقة", "بشكل عام", "كما نعلم", "من المعروف") if w in a]
    return {"ok": True, "words": words, "filler": filler,
            "winding": words > m and bool(filler),
            "verdict": ("إجابة ملتفة — اختصر" if words > m and filler
                        else f"{words} كلمة")}


def solution_order(steps) -> dict:
    """٤٦٤: تدريب اختيار ترتيب الحل — الترتيب المنطقي مش العشوائي."""
    st = _list(steps)
    if len(st) < 2:
        return {"ok": False, "verdict": "محتاج خطوتين على الأقل"}
    markers = ("أولًا", "ثانيًا", "ثالثًا", "ثم", "وأخيرًا")
    ordered = sum(1 for s in st if any(m in s for m in markers))
    return {"ok": True, "steps": st, "marked": ordered,
            "verdict": (f"{ordered} خطوة بترتيب صريح" if ordered
                        else "الخطوات بلا ترتيب صريح — رتّبها")}


def appeal_review(appeal: str, original_mark: float = 0, new_mark: float = None) -> dict:
    """٤٦٥: مراجعة اعتراض التصحيح — الحكم الأول بيفضل معروض مع سبب التعديل."""
    a = _w(appeal)
    if not a:
        return {"ok": False, "verdict": "محتاج نص الاعتراض"}
    if new_mark is None:
        return {"ok": True, "appeal": a, "decided": False,
                "verdict": "الاعتراض مسجل — محتاج مراجعة قبل القرار"}
    try:
        o = float(original_mark)
        n = float(new_mark)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الدرجات لازم أرقام"}
    return {"ok": True, "appeal": a, "original": o, "new": n,
            "changed": abs(n - o) > 1e-9,
            "verdict": (f"الدرجة اتغيرت من {o} لـ{n} — السبب لازم يتسجل"
                        if abs(n - o) > 1e-9 else "الدرجة زي ما هي مع سبب الرفض")}

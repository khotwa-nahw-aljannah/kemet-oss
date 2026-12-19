"""أوضاع التسميع (chatgpt batch 03 medium): تسميع صوتي مباشر، تسميع بلا رؤية النص، أول الكلمة،
إكمال النص، تسميع متبادل، تسميع بالمقاطع، تسميع بالأسئلة، مراجعة قبل النسيان، سجل المحفوظات،
تسميع أوفلاين، مكتبة التسجيلات، الخطوة التالية للحفظ، اختبار بدايات المتون، تسميع جماعي،
واختبار ثبات المحفوظ.

بنود: ١٥١، ١٥٢، ١٥٥، ١٥٦، ١٥٧، ١٥٩، ١٦١، ١٦٢، ١٦٣، ١٦٤، ١٦٥، ١٦٧، ١٦٨، ١٦٩، ١٧٠.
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


def live_voice_session(mic_ok: bool, reference: str = "") -> dict:
    """١٥١: تسميع صوتي مباشر — بلا ميك أو بلا نص مرجعي مفيش تسميع مقارن."""
    r = _w(reference)
    if not mic_ok:
        return {"ok": True, "started": False, "fallback": "تسميع كتابي",
                "verdict": "الميك مش متاح — نكمل بتسميع كتابي"}
    if not r:
        return {"ok": False, "verdict": "محتاج النص المرجعي قبل بدء التسميع"}
    return {"ok": True, "started": True, "reference": r,
            "verdict": "جلسة تسميع صوتي بدأت على النص المرجعي"}


def blind_recitation(text_visible: bool, reference: str = "") -> dict:
    """١٥٢: تسميع بلا رؤية النص — لو النص ظاهر يبقى قراءة مش تسميع."""
    if text_visible:
        return {"ok": True, "valid": False,
                "verdict": "النص ظاهر — ده مش تسميع، اقفل النص الأول"}
    if not _w(reference):
        return {"ok": False, "verdict": "محتاج النص المرجعي للمقارنة"}
    return {"ok": True, "valid": True, "verdict": "تسميع بلا نص — صالح للقياس"}


def first_word_prompt(reference: str, index: int = 0) -> dict:
    """١٥٥: أول الكلمة تلميحًا — التلميح الأول بس، والباقي من الطالب."""
    r = _w(reference)
    if not r:
        return {"ok": False, "verdict": "محتاج النص"}
    words = r.split()
    try:
        i = int(index)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "رقم الكلمة لازم رقم"}
    if not 0 <= i < len(words):
        return {"ok": False, "verdict": f"رقم الكلمة لازم بين ٠ و{len(words) - 1}"}
    return {"ok": True, "hint": words[i], "position": i, "total": len(words),
            "verdict": f"التلميح: «{words[i]}» — كمّل الباقي"}


def fill_verse(text: str, missing_index: int) -> dict:
    """١٥٦: إكمال النص — كلمة واحدة تتشال والطالب يكملها."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج النص"}
    words = t.split()
    try:
        i = int(missing_index)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "رقم الكلمة الناقصة لازم رقم"}
    if not 0 <= i < len(words):
        return {"ok": False, "verdict": f"رقم الكلمة لازم بين ٠ و{len(words) - 1}"}
    blanked = words[:i] + ["____"] + words[i + 1:]
    return {"ok": True, "prompt": " ".join(blanked), "answer": words[i],
            "verdict": "فراغ واحد والنص الباقي ظاهر"}


def mutual_recitation(turns, both_done: bool = False) -> dict:
    """١٥٧: تسميع متبادل بين طالبين — الجلسة ما تخلصش بجولة واحدة."""
    ts = _list(turns)
    if not ts:
        return {"ok": False, "verdict": "محتاج جولات التسميع"}
    if len(ts) < 2:
        return {"ok": True, "complete": False,
                "verdict": "لازم دور لكل طرف — جولة واحدة مش تسميع متبادل"}
    return {"ok": True, "complete": bool(both_done or len(ts) >= 2), "turns": ts,
            "verdict": "تبادل مكتمل" if (both_done or len(ts) >= 2) else "محتاج دور تاني"}


def segment_recitation(text: str, max_words: int = 5) -> dict:
    """١٥٩: تسميع بالمقاطع — النص الطويل يتقسم لمقاطع قصيرة تُقاس واحدة واحدة."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج النص"}
    try:
        n = int(max_words)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "حد كلمات المقطع لازم رقم"}
    if n < 1:
        return {"ok": False, "verdict": "حد كلمات المقطع لازم ١ على الأقل"}
    words = t.split()
    segs = [" ".join(words[i:i + n]) for i in range(0, len(words), n)]
    return {"ok": True, "segments": segs, "count": len(segs),
            "verdict": f"{len(segs)} مقطع لحد {n} كلمات"}


def question_recitation(questions) -> dict:
    """١٦١: تسميع بالأسئلة — سؤال يفتح المقطع مش النص كامل."""
    qs = _list(questions)
    if not qs:
        return {"ok": False, "verdict": "محتاج أسئلة التسميع"}
    return {"ok": True, "questions": qs, "mode": "سؤال ثم استدعاء",
            "verdict": f"{len(qs)} سؤال تسميع"}


def review_before_forgetting(last_review: str, interval_days: int, today: str) -> dict:
    """١٦٢: مراجعة قبل النسيان — الموعد محسوب من آخر مراجعة مش من الإحساس."""
    for label, val in (("آخر مراجعة", last_review), ("تاريخ النهاردة", today)):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", _w(val)):
            return {"ok": False, "verdict": f"{label} لازم YYYY-MM-DD"}
    try:
        interval = int(interval_days)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الفاصل لازم رقم"}
    from datetime import date
    y, m, d = (int(x) for x in _w(last_review).split("-"))
    ty, tm, td = (int(x) for x in _w(today).split("-"))
    elapsed = (date(ty, tm, td) - date(y, m, d)).days
    return {"ok": True, "elapsed": elapsed, "interval": interval,
            "due": elapsed >= interval,
            "verdict": ("وقت المراجعة" if elapsed >= interval
                        else f"فاضل {interval - elapsed} يوم للمراجعة")}


def memorized_log(items) -> dict:
    """١٦٣: سجل المحفوظات — كل محفوظ بحالته (جديد/ثابت/متعثر)."""
    rows = []
    for it in items or []:
        if not isinstance(it, dict):
            continue
        title = _w(it.get("title"))
        state = _w(it.get("state")) or "جديد"
        if not title:
            continue
        if state not in ("جديد", "ثابت", "متعثر"):
            return {"ok": False, "verdict": "حالة المحفوظ لازم: جديد أو ثابت أو متعثر"}
        rows.append({"title": title, "state": state})
    if not rows:
        return {"ok": False, "verdict": "محتاج محفوظات بحالتها"}
    shaky = [r["title"] for r in rows if r["state"] == "متعثر"]
    return {"ok": True, "log": rows, "shaky": shaky,
            "verdict": f"{len(rows)} محفوظ، فيهم {len(shaky)} متعثر"}


def offline_recitation(saved_reference: bool, offline: bool) -> dict:
    """١٦٤: تسميع أوفلاين — بلا نت يشتغل من النص المحفوظ محليًا."""
    if offline and not saved_reference:
        return {"ok": True, "works": False,
                "verdict": "مفيش نص محفوظ محليًا — نزّل المرجع قبل الانقطاع"}
    return {"ok": True, "works": True, "offline": bool(offline),
            "verdict": "التسميع شغال" + (" أوفلاين" if offline else "")}


def recording_library(recordings) -> dict:
    """١٦٥: مكتبة التسجيلات — كل تسجيل بمادته وموضوعه وتاريخه."""
    rows = []
    for r in recordings or []:
        if not isinstance(r, dict):
            continue
        subject = _w(r.get("subject"))
        topic = _w(r.get("topic"))
        date = _w(r.get("date"))
        if not subject or not topic:
            continue
        if date and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            return {"ok": False, "verdict": "تاريخ التسجيل لازم YYYY-MM-DD"}
        rows.append({"subject": subject, "topic": topic, "date": date})
    if not rows:
        return {"ok": False, "verdict": "محتاج تسجيلات بمادة وموضوع"}
    return {"ok": True, "recordings": rows,
            "verdict": f"{len(rows)} تسجيل مفهرس"}


def next_step(status: str, errors: int = 0) -> dict:
    """١٦٧: الخطوة التالية للحفظ حسب حالة التسميع وعدد الأخطاء."""
    s = _w(status)
    try:
        e = int(errors)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الأخطاء لازم رقم"}
    if e < 0:
        return {"ok": False, "verdict": "عدد الأخطاء مش سالب"}
    if s == "جديد":
        return {"ok": True, "step": "تقسيم المقطع وتسميعه", "verdict": "نبدأ بتقسيم المقطع"}
    if s == "متعثر" or e >= 3:
        return {"ok": True, "step": "إعادة المقطع نفسه ببطء",
                "verdict": f"{e} خطأ — نعيد نفس المقطع مش نزود جديد"}
    if s == "ثابت":
        return {"ok": True, "step": "ربط المقطع باللي بعده",
                "verdict": "ثابت — نربط بالمقطع التالي"}
    return {"ok": False, "verdict": "الحالة لازم: جديد أو متعثر أو ثابت"}


def openings_test(openings, answers) -> dict:
    """١٦٨: اختبار بدايات المتون — بداية كل مقطع من غير سياق قبله."""
    ops = _list(openings)
    ans = _list(answers)
    if not ops:
        return {"ok": False, "verdict": "محتاج بدايات المتون"}
    if not ans:
        return {"ok": True, "tested": False, "openings": ops,
                "verdict": "البدايات جاهزة للاختبار"}
    if len(ans) != len(ops):
        return {"ok": False, "verdict": "عدد الإجابات لازم يساوي عدد البدايات"}
    correct = sum(1 for o, a in zip(ops, ans) if a.startswith(o[:3]))
    return {"ok": True, "tested": True, "correct": correct, "total": len(ops),
            "verdict": f"{correct} من {len(ops)} بداية صح"}


def group_recitation(students, turns) -> dict:
    """١٦٩: تسميع جماعي — دور لكل طالب، ومفيش طالب من غير دور."""
    st = _list(students)
    ts = _list(turns)
    if not st:
        return {"ok": False, "verdict": "محتاج أسماء الطلاب"}
    if len(ts) < len(st):
        missing = [s for s in st[len(ts):]]
        return {"ok": True, "complete": False, "waiting": missing,
                "verdict": f"مستني دور: {'، '.join(missing)}"}
    return {"ok": True, "complete": True, "turns": len(ts),
            "verdict": f"كل الـ{len(st)} طلاب خدوا دورهم"}


def stability_test(first_ok: bool, delayed_ok: bool, delayed_hours: int = 24) -> dict:
    """١٧٠: اختبار ثبات المحفوظ — النجاح الفوري مش دليل ثبات بعد فترة."""
    try:
        h = int(delayed_hours)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الساعات لازم رقم"}
    if h < 1:
        return {"ok": False, "verdict": "الفترة لازم ساعة على الأقل"}
    stable = bool(first_ok and delayed_ok)
    return {"ok": True, "stable": stable, "hours": h,
            "verdict": ("المحفوظ ثابت" if stable else
                        "مش ثابت — يتحفظ من جديد" if first_ok else
                        "لسه ما ثبتش من الأساس")}

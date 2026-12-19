"""ضغط الامتحان والناس (chatgpt 16، ١٣ بندًا): أسئلة الآخرين عن الدرجات، تعليقات المحيطين،
المزاح كإخفاء للضيق، التهوين من المعاناة، طلب الدعم بلا اعتذار، تعليق مدرس محبط،
الخوف من فقدان التركيز أو شماتة الناس، تعدد النصايح، تغيّر التوقعات، وضغط رسائل الأسرة.

القاعدة: يسمع ويطمئن ويقترح خطوة واحدة، وما يشخّصش ولا يحكم على حد. لو ظهر خطر على النفس
يرجّع إحالة عاجلة.
"""
from __future__ import annotations

import re

_RISK = ("أذي نفسي", "أقتل نفسي", "أنهي حياتي", "مش عايز أعيش", "انتحار")


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def _risk(text: str) -> bool:
    t = _w(text)
    return any(k in t for k in _RISK)


def grade_question_reply(score: str = "", willing: bool = True, asker: str = "") -> dict:
    """٢١١٤: الرد على «جبت كام؟» بلا توتر."""
    a = _w(asker)
    if not willing:
        return {"ok": True, "reply": "الدرجات لسه بتتجمّع، هقولك لما تخلص",
                "verdict": "رد مهذّب بلا كشف الدرجة"}
    s = _w(score)
    if not s:
        return {"ok": False, "verdict": "لو موافق تقول الدرجة، محتاج الدرجة نفسها"}
    return {"ok": True, "reply": f"جبت {s}" + (f" — شكرًا لسؤالك يا {a}" if a else ""),
            "verdict": "رد مباشر قصير"}


def unexpected_result_reaction(comments, result: str = "") -> dict:
    """٢١٣٤: تعليقات المحيطين بعد نتيجة غير متوقعة."""
    cs = [_w(c) for c in (comments or []) if _w(c)]
    r = _w(result)
    if not cs:
        return {"ok": True, "handled": [], "verdict": "مفيش تعليقات"}
    return {"ok": True, "result": r, "handled": cs,
            "reply": "النتيجة مش هي الحكم على مجهودك — نراجع اللي حصل ونكمّل",
            "rule": "ما نردّش على التعليق بجدال، نرجّع التركيز للخطوة الجاية",
            "verdict": f"{len(cs)} تعليق اتعامل معاه بلا تصعيد"}


def joke_as_distress(jokes: int, mood: str = "") -> dict:
    """٢١٤٩: المزاح المتكرر كإخفاء للضيق."""
    try:
        n = int(jokes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد المرات لازم رقم"}
    m = _w(mood)
    if n < 3:
        return {"ok": True, "flag": False, "verdict": "مزاح عادي"}
    return {"ok": True, "flag": True, "mood": m,
            "reply": "حاسس إنك بتضحك على الموضوع كتير — تحب نتكلم في اللي مضايقك بجد؟",
            "verdict": f"{n} مزحة عن نفس الموضوع — يمكن ده باب للضيق"}


def minimizing(phrase: str) -> dict:
    """٢١٦٣: التهوين من المعاناة."""
    p = _w(phrase)
    if not p:
        return {"ok": False, "verdict": "محتاج العبارة"}
    markers = ("مكبر الموضوع", "مش من حقي", "أنا بهيّن", "مفيش حاجة تستاهل")
    hit = any(m in p for m in markers)
    if _risk(p):
        return {"ok": True, "minimizing": hit, "urgent": True,
                "reply": "كلامك مهم، ومش هسيبه — تحب نتكلم مع حد مختص دلوقتي؟",
                "verdict": "فيه إشارة خطر — إحالة عاجلة"}
    return {"ok": True, "minimizing": hit,
            "reply": ("اللي بتحسّه حقيقي ومش محتاج مبرر" if hit else "تمام، كمّل"),
            "verdict": ("تهوين من المعاناة — يتقاله إن إحساسه حقيقي" if hit
                        else "مفيش تهوين")}


def need_without_apology(request: str) -> dict:
    """٢١٦٥: التعبير عن الاحتياج بلا اعتذار."""
    r = _w(request)
    if not r:
        return {"ok": False, "verdict": "محتاج الطلب"}
    return {"ok": True, "message": r,
            "rule": "مفيش «آسف» في طلب الراحة أو الدعم — الاحتياج مش ذنب",
            "verdict": "الطلب بصيغة مباشرة بلا اعتذار"}


def teacher_discouraging(comment: str, student_reading: str = "") -> dict:
    """٢١٧٧: تعليق مدرس محبط قبل الامتحان."""
    c = _w(comment)
    if not c:
        return {"ok": False, "verdict": "محتاج التعليق"}
    s = _w(student_reading)
    return {"ok": True, "comment": c, "reading": s,
            "reply": "كلام المدرس عن أداء معيّن مش حكم على قدرتك — ناخد منه النقطة العملية بس",
            "step": "اسأله: إيه اللي أحدده بالظبط قبل الامتحان؟",
            "verdict": "التعليق اتفصل عن تقدير الذات"}


def focus_fear(fear: str = "") -> dict:
    """٢١٨٠: الخوف من فقدان التركيز جوه اللجنة."""
    f = _w(fear)
    return {"ok": True, "fear": f,
            "plan": ["لو سرحان: وقّف ١٠ ثواني واتنفس", "اقرأ السؤال اللي بعده", "ارجع للأول"],
            "verdict": "خطة تعامل مع التشتت بدل الخوف منه"}


def others_gloating(fear: str = "") -> dict:
    """٢١٨٩: الخوف من شماتة الآخرين."""
    f = _w(fear)
    return {"ok": True, "fear": f,
            "reply": "رد فعل الناس مش في إيدك، واللي بيفرح بتعب حد مش مقياس ليك",
            "step": "حدد مين الشخص اللي كلامه بيفرق فعلًا، والباقي يتجاهل",
            "verdict": "الخوف من الشماتة اتفصل عن قيمة النتيجة"}


def conflicting_advice(advices) -> dict:
    """٢١٩٧: نصائح متضاربة من المدرسين والأهل والأصحاب."""
    rows = [r for r in (advices or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "محتاج النصايح ومصدرها"}
    by_source = {}
    for r in rows:
        src = _w(r.get("source")) or "غير معروف"
        by_source.setdefault(src, []).append(_w(r.get("advice")))
    conflict = len({_w(r.get("advice")) for r in rows}) > 1
    return {"ok": True, "conflict": conflict, "by_source": by_source,
            "rule": "نختار نصيحة واحدة بمصدرها ونمشي عليها أسبوع، والباقي يتأجل",
            "verdict": (f"{len(by_source)} مصادر بنصايح مختلفة — محتاج حسم واحد"
                        if conflict else "النصايح متوافقة")}


def changing_expectations(expectations) -> dict:
    """٢١٩٩: تغيّر الدرجة المطلوبة من الأسرة مع اقتراب الامتحان."""
    rows = [r for r in (expectations or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "محتاج التوقعات وتواريخها"}
    vals = [_w(r.get("value")) for r in rows if _w(r.get("value"))]
    changed = len(set(vals)) > 1
    return {"ok": True, "changed": changed, "history": rows,
            "reply": ("التوقع اتغيّر — محتاج جلسة قصيرة توضّح المطلوب النهائي"
                      if changed else "التوقع ثابت"),
            "verdict": ("توقعات متغيرة" if changed else "توقع واحد ثابت")}


def family_message_pressure(count: int, window_minutes: int, limit: int = 3) -> dict:
    """٢٢٠٣: رسائل أسرة متتابعة عن المذاكرة أو النتيجة."""
    try:
        c, w, l = int(count), int(window_minutes), int(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if min(c, w) < 0 or l < 1 or w < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    heavy = c > l
    return {"ok": True, "pressure": heavy, "count": c, "window": w,
            "suggest": ("رسالة واحدة تهدّي الجميع: «أنا ماشي في الخطة، هبلّغكم آخر اليوم»"
                        if heavy else "المعدل طبيعي"),
            "verdict": (f"{c} رسالة في {w} دقيقة — ضغط" if heavy else "معدل الرسائل طبيعي")}


def success_definition(student: str, family: str = "") -> dict:
    """٢٢٠٤: اختلاف تعريف النجاح بين الطالب وأسرته."""
    s, f = _w(student), _w(family)
    if not s:
        return {"ok": False, "verdict": "محتاج تعريف الطالب للنجاح"}
    if not f:
        return {"ok": True, "gap": None, "student": s,
                "verdict": "تعريف الطالب مسجّل — تعريف الأسرة مش معروف"}
    return {"ok": True, "gap": s != f, "student": s, "family": f,
            "reply": ("التعريفين مختلفين — يتقال الفرق بهدوء بدل ما يتحوّل خلاف"
                      if s != f else "التعريفين متوافقين"),
            "verdict": ("تعريفان مختلفان للنجاح" if s != f else "تعريف واحد")}


def talking_to_teacher_fear(fear: str = "") -> dict:
    """٢٢٠٨: الخوف من إخبار المدرس إنه مش فاهم."""
    f = _w(fear)
    return {"ok": True, "fear": f,
            "message": "حضرتك، النقطة دي محتاج أعيدها معاك — ممكن تشرحها بطريقة تانية؟",
            "rule": "السؤال مش تقليل من المدرس، وكل طالب بيسأل",
            "verdict": "صيغة سؤال جاهزة للمدرس"}

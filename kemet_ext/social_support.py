"""دعم اجتماعي ونفسي للطالب (chatgpt batch 05 medium): بوصلة القيم، دفتر المواقف الإيجابية،
إعادة المحاولة، مصادر التشجيع، تقبل النتيجة، الحدود الاجتماعية، طلب المساندة، الامتنان الواقعي،
التعامل مع النقد، التوازن بين الاهتمامات، حل الخلاف، الثقة الواقعية، المقارنة الاجتماعية، يوم
متغير، عبارات المساندة، استعادة الاهتمام، الامتنان للمعلم، الشائعات، القرار الشخصي، والحديث مع
شخص موثوق.

بنود: ٥٥١–٥٧٠ (chatgpt 05). القاعدة: دعم هادي بلا تشخيص، وأي إشارة خطر بتصعّد فورًا.
"""
from __future__ import annotations

import re

RISK = ("أذي نفسي", "مش عايز أعيش", "أموت", "أنهي حياتي", "أختفي")


def _w(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def _risk(text: str) -> list:
    t = _w(text)
    return [w for w in RISK if w in t]


def values_compass(values, situation: str = "") -> dict:
    """٥٥١: بوصلة القيم — القيمة اللي بتحكم الموقف."""
    vs = _list(values)
    if not vs:
        return {"ok": False, "verdict": "محتاج قيم الطالب"}
    s = _w(situation)
    return {"ok": True, "values": vs, "situation": s,
            "verdict": f"{len(vs)} قيمة" + (f" لموقف: {s}" if s else "")}


def positive_log(entries) -> dict:
    """٥٥٢: دفتر المواقف الإيجابية — موقف بتاريخه مش كلام عام."""
    rows = []
    for e in entries or []:
        if isinstance(e, dict) and _w(e.get("what")):
            rows.append({"what": _w(e.get("what")), "date": _w(e.get("date"))})
    if not rows:
        return {"ok": False, "verdict": "محتاج مواقف مسجلة"}
    return {"ok": True, "entries": rows,
            "verdict": f"{len(rows)} موقف مسجل"}


def retry_plan(failure: str, adjustments=None) -> dict:
    """٥٥٣: إعادة المحاولة — تعديل واحد على الأقل قبل المحاولة التانية."""
    f = _w(failure)
    if not f:
        return {"ok": False, "verdict": "محتاج اللي فشل"}
    adj = _list(adjustments)
    if not adj:
        return {"ok": True, "plan": None,
                "verdict": "محتاج تعديل واحد قبل إعادة المحاولة — نفس الطريقة نفس النتيجة"}
    return {"ok": True, "failure": f, "adjustments": adj,
            "verdict": f"نعيد بـ{len(adj)} تعديل"}


def encouragement_sources(sources) -> dict:
    """٥٥٤: مصادر التشجيع — مصادر حقيقية مش وعود."""
    ss = _list(sources)
    if not ss:
        return {"ok": False, "verdict": "محتاج مصادر التشجيع"}
    return {"ok": True, "sources": ss,
            "verdict": f"{len(ss)} مصدر تشجيع"}


def result_acceptance(result: str, next_step: str = "") -> dict:
    """٥٥٥: تقبل النتيجة — النتيجة اتقبلت والخطوة الجاية اتحددت."""
    r = _w(result)
    if not r:
        return {"ok": False, "verdict": "محتاج النتيجة"}
    n = _w(next_step)
    return {"ok": True, "result": r, "next": n or "خطوة صغيرة واحدة",
            "rule": "النتيجة مش حكم على الشخص",
            "verdict": f"النتيجة: {r}، وبعدها: {n or 'خطوة صغيرة'}"}


def social_boundaries(limits) -> dict:
    """٥٥٦: الحدود الاجتماعية — حد واضح لكل موقف."""
    ls = _list(limits)
    if not ls:
        return {"ok": False, "verdict": "محتاج الحدود"}
    return {"ok": True, "limits": ls,
            "verdict": f"{len(ls)} حد اجتماعي واضح"}


def ask_friend(situation: str, specific_ask: str = "") -> dict:
    """٥٥٧: طلب المساندة من صديق — طلب محدد مش تلميح."""
    s = _w(situation)
    if not s:
        return {"ok": False, "verdict": "محتاج الموقف"}
    a = _w(specific_ask)
    if not a:
        return {"ok": True, "situation": s,
                "verdict": "محتاج الطلب المحدد من الصديق"}
    return {"ok": True, "message": f"محتاج {a} بسبب {s}", "situation": s,
            "verdict": "طلب مساندة محدد جاهز"}


def gratitude_log(entries) -> dict:
    """٥٥٨: الامتنان الواقعي — امتنان محدد مش جملة عامة."""
    rows = []
    for e in entries or []:
        text = _w(e.get("what") if isinstance(e, dict) else e)
        if not text:
            continue
        if len(text.split()) < 3:
            continue
        rows.append(text)
    if not rows:
        return {"ok": False, "verdict": "محتاج امتنان محدد (٣ كلمات على الأقل)"}
    return {"ok": True, "entries": rows, "count": len(rows),
            "verdict": f"{len(rows)} امتنان محدد"}


def criticism_handling(criticism: str) -> dict:
    """٥٥٩: التعامل مع النقد — نفصل النقد المفيد عن الإساءة."""
    c = _w(criticism)
    if not c:
        return {"ok": False, "verdict": "محتاج النقد"}
    abuse = [w for w in ("غبي", "فاشل", "مستحيل تنجح") if w in c]
    if abuse:
        return {"ok": True, "kind": "إساءة", "abuse": abuse,
                "reply": "ده مش نقد — مش هاخده على نفسي",
                "verdict": "إساءة مش نقد — ترفض بلا جدال"}
    useful = any(k in c for k in ("لو", "أفضل", "بدل", "جرّب"))
    return {"ok": True, "kind": "نقد مفيد" if useful else "نقد عام",
            "verdict": ("نقد مفيد — ناخد منه نقطة" if useful
                        else "نقد عام بلا تفصيل — نطلب مثال")}


def interests_balance(items, hours: float = 0) -> dict:
    """٥٦٠: التوازن بين الاهتمامات — كل اهتمام له وقت."""
    its = []
    for i in items or []:
        if isinstance(i, dict) and _w(i.get("name")):
            try:
                h = float(i.get("hours") or 0)
            except (TypeError, ValueError):
                return {"ok": False, "verdict": "الساعات لازم رقم"}
            its.append({"interest": _w(i.get("name")), "hours": h})
    if not its:
        return {"ok": False, "verdict": "محتاج اهتمامات بساعاتها"}
    total = round(sum(i["hours"] for i in its), 2)
    share = max(round(100 * i["hours"] / total) for i in its) if total else 0
    return {"ok": True, "items": its, "total_hours": total, "top_share": share,
            "verdict": f"{len(its)} اهتمام، أعلاها {share}٪ من الوقت"}


def friend_conflict(issue: str, positions=None) -> dict:
    """٥六一: حل الخلاف بين الأصدقاء — الموقف والطرفين بلا حكم على أحدهما."""
    i = _w(issue)
    if not i:
        return {"ok": False, "verdict": "محتاج موضوع الخلاف"}
    ps = _list(positions)
    return {"ok": True, "issue": i, "positions": ps,
            "steps": ["قول اللي حصل بلا اتهام", "اسمع الطرف التاني", "اتفقوا على خطوة واحدة"],
            "verdict": f"خلاف حول {i} — ٣ خطوات"}


def realistic_trust(evidence) -> dict:
    """٥٦٢: الثقة الواقعية — الثقة على أدلة مش على أمنيات."""
    ev = _list(evidence)
    if not ev:
        return {"ok": True, "trust": "غير محدد",
                "verdict": "مفيش أدلة — الثقة تفضل مفتوحة بحذر"}
    return {"ok": True, "evidence": ev, "trust": "مبنية على أدلة",
            "verdict": f"الثقة مبنية على {len(ev)} دليل"}


def social_comparison(situation: str) -> dict:
    """٥٦٣: المقارنة الاجتماعية — المقارنة مع نفسك قبل كده مش مع غيرك."""
    s = _w(situation)
    if not s:
        return {"ok": False, "verdict": "محتاج الموقف"}
    return {"ok": True, "situation": s,
            "reframe": "قارن نفسك بنفسك قبل شهر",
            "rule": "مفيش مقارنة بحد تاني",
            "verdict": "المقارنة اتحولت لمقارنة مع نفسك"}


def change_day(changes) -> dict:
    """٥٦٤: يوم مليء بالتغيرات — ترتيب التغييرات وأقل تغيير ممكن تأجيله."""
    cs = _list(changes)
    if not cs:
        return {"ok": False, "verdict": "محتاج التغييرات"}
    return {"ok": True, "changes": cs, "defer": cs[-1],
            "verdict": f"{len(cs)} تغيير، وأقلهم أهمية يتأجل: {cs[-1]}"}


def support_phrases(context: str = "تعثر") -> dict:
    """٥٦٥: عبارات المساندة — قصيرة وواقعية بلا مبالغة."""
    c = _w(context) or "تعثر"
    table = {"تعثر": ["الموضوع صعب فعلاً، ومش عيب", "خطوة واحدة كفاية النهاردة"],
             "قلق": ["خد نفس، ونبدأ بأصغر حاجة", "القلق بيقل لما نبدأ"],
             "إحباط": ["اللي عملته لحد هنا محسوب", "نعيد بخطوة مختلفة"]}
    if c not in table:
        return {"ok": False, "verdict": "السياق لازم: " + "، ".join(table)}
    return {"ok": True, "context": c, "phrases": table[c],
            "verdict": f"{len(table[c])} عبارة مساندة لـ{c}"}


def interest_recovery(interests) -> dict:
    """٥٦٦: استعادة الاهتمام — رجوع تدريجي للاهتمام اللي اتساب."""
    its = _list(interests)
    if not its:
        return {"ok": False, "verdict": "محتاج الاهتمامات"}
    return {"ok": True, "interests": its,
            "plan": [f"١٠ دقايق في {its[0]}", "بدون هدف ولا تقييم"],
            "verdict": f"رجوع تدريجي لـ{its[0]}"}


def teacher_thanks(teacher: str, reason: str = "") -> dict:
    """٥٦٧: الامتنان للمعلم — شكر محدد بموقف."""
    t = _w(teacher)
    if not t:
        return {"ok": False, "verdict": "محتاج اسم المعلم"}
    r = _w(reason) or "وقفتك معايا في نقطة صعبة"
    return {"ok": True, "message": f"شكرًا يا أستاذ {t} على {r}.",
            "verdict": "رسالة شكر محددة جاهزة"}


def rumor_handling(rumor: str) -> dict:
    """٥٦٨: التعامل مع الشائعات — بلا رد فعل وبلا نشر."""
    r = _w(rumor)
    if not r:
        return {"ok": False, "verdict": "محتاج الشائعة"}
    risk = _risk(r)
    if risk:
        return {"ok": True, "escalate": True, "risk": risk,
                "reply": "الموضوع كبير — لازم تتكلم مع شخص موثوق حالًا",
                "verdict": "فيه إشارة خطر — تصعيد فوري"}
    return {"ok": True, "escalate": False,
            "steps": ["متتناقلهاش", "اتكلم مع شخص واحد موثوق", "متضخمهاش برد فعل"],
            "verdict": "٣ خطوات للتعامل مع الشائعة"}


def personal_decision(options, values=None) -> dict:
    """٥٦٩: القرار الشخصي — الخيارات مقابل قيم الطالب."""
    opts = _list(options)
    if len(opts) < 2:
        return {"ok": False, "verdict": "محتاج خيارين على الأقل"}
    vs = _list(values)
    return {"ok": True, "options": opts, "values": vs,
            "rule": "القرار للطالب — إحنا بنوضح الفروق",
            "verdict": f"{len(opts)} خيار" + (f" مقابل {len(vs)} قيمة" if vs else "")}


def trusted_talk(who: str, concern: str = "") -> dict:
    """٥٧٠: الحديث مع شخص موثوق — وأي إشارة خطر بتصعّد فورًا."""
    w = _w(who)
    if not w:
        return {"ok": False, "verdict": "محتاج اسم الشخص الموثوق"}
    c = _w(concern)
    risk = _risk(c)
    if risk:
        return {"ok": True, "escalate": True, "who": w, "risk": risk,
                "message": "كلم الشخص الموثوق ده حالًا، والموضوع أهم من أي مذاكرة",
                "verdict": "إشارة خطر — تصعيد فوري"}
    return {"ok": True, "escalate": False, "who": w, "concern": c,
            "opening": f"محتاج أتكلم معاك في حاجة: {c}" if c else "محتاج أتكلم معاك في حاجة",
            "verdict": f"بداية حديث مع {w}"}

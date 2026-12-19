"""مهارات مهنية ومالية للطالب (chatgpt batch 05 medium): السيرة الأولى، المهارات القابلة للنقل،
محاكي المقابلة، المشروع المجتمعي، مصروف الطالب، التفاوض على السعر، محقق الإعلان، أول مشروع
مصغر، الحقوق المهنية الأولية، ملف الإنجازات، عرض الفكرة، العمل التطوعي، خدمة العملاء، هدف مالي
صغير، كشف الاحتيال الوظيفي، الهوية المهنية، محاكي يوم العمل، تقدير تكلفة الفكرة، مراجعة العرض،
والقرار الاستهلاكي.

بنود: ٥٣١–٥٥٠ (chatgpt 05). القاعدة: حسابات وتخطيط بس — مفيش نصيحة مالية ولا قانونية نهائية.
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


def _money(value, label: str = "المبلغ") -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} لازم رقم")
    if v < 0:
        raise ValueError(f"{label} مش سالب")
    return v


def first_cv(sections) -> dict:
    """٥٣١: السيرة الأولى — أقسام أساسية بلا حشو ولا خبرة مخترعة."""
    if not isinstance(sections, dict) or not sections:
        return {"ok": False, "verdict": "محتاج أقسام السيرة"}
    required = ("الاسم", "التعليم", "المهارات")
    missing = [r for r in required if not _w(sections.get(r))]
    if missing:
        return {"ok": True, "complete": False, "missing": missing,
                "verdict": "ناقص: " + "، ".join(missing)}
    return {"ok": True, "complete": True, "sections": list(sections),
            "rule": "مفيش خبرة مخترعة — بنكتب اللي اتعمل فعلاً",
            "verdict": f"سيرة بأقسامها ({len(sections)})"}


def transferable_skills(experiences) -> dict:
    """٥٣٢: المهارات القابلة للنقل — من التجربة الحياتية لمهارة."""
    ex = []
    for e in experiences or []:
        if isinstance(e, dict) and _w(e.get("experience")):
            ex.append({"experience": _w(e.get("experience")),
                       "skill": _w(e.get("skill"))})
    if not ex:
        return {"ok": False, "verdict": "محتاج تجارب"}
    mapped = [e for e in ex if e["skill"]]
    return {"ok": True, "items": ex, "mapped": mapped,
            "verdict": f"{len(mapped)} تجربة اتحولت لمهارة"}


def interview_sim(questions, answers=None) -> dict:
    """٥٣٣: محاكي مقابلة تدريب — سؤال وجواب وتغذية راجعة."""
    qs = _list(questions)
    if not qs:
        return {"ok": False, "verdict": "محتاج أسئلة المقابلة"}
    if answers is None:
        return {"ok": True, "questions": qs, "verdict": f"مقابلة من {len(qs)} سؤال"}
    ans = _list(answers)
    if len(ans) != len(qs):
        return {"ok": False, "verdict": "عدد الإجابات لازم يساوي الأسئلة"}
    short = [i + 1 for i, a in enumerate(ans) if len(a.split()) < 5]
    return {"ok": True, "questions": qs, "answers": ans, "too_short": short,
            "verdict": f"{len(ans)} إجابة" +
                       (f"، و{len(short)} قصيرة زيادة" if short else "")}


def community_project(goal: str, steps) -> dict:
    """٥٣٤: المشروع المجتمعي — هدف وخطوات ومسؤول."""
    g = _w(goal)
    st = _list(steps)
    if not g:
        return {"ok": False, "verdict": "محتاج هدف المشروع"}
    if len(st) < 2:
        return {"ok": False, "verdict": "محتاج خطوتين على الأقل"}
    return {"ok": True, "goal": g, "steps": st,
            "verdict": f"مشروع «{g}» في {len(st)} خطوة"}


def allowance_plan(income, expenses) -> dict:
    """٥٣٥: حاسبة المصروف — الفرق والتوفير، بحساب مش بنصيحة."""
    try:
        inc = _money(income, "الدخل")
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    total = 0.0
    for e in expenses or []:
        if isinstance(e, dict):
            try:
                total += _money(e.get("amount", 0), "المصروف")
            except ValueError as err:
                return {"ok": False, "verdict": str(err)}
    return {"ok": True, "income": inc, "expenses": round(total, 2),
            "left": round(inc - total, 2), "over": total > inc,
            "verdict": (f"فاضل {round(inc - total, 2)}" if total <= inc
                        else f"زيادة {round(total - inc, 2)} عن الدخل")}


def price_negotiation(item: str, budget, price) -> dict:
    """٥٣٦: التفاوض على السعر — سقف واضح وبديل لو السعر أعلى."""
    i = _w(item)
    if not i:
        return {"ok": False, "verdict": "محتاج اسم الحاجة"}
    try:
        b = _money(budget, "الميزانية")
        p = _money(price, "السعر")
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    return {"ok": True, "item": i, "budget": b, "price": p, "fits": p <= b,
            "verdict": ("داخل الميزانية" if p <= b
                        else f"أعلى من ميزانيتك بـ{round(p - b, 2)} — دوّر على بديل")}


def ad_check(claims) -> dict:
    """٥٣٧: محقق الإعلان التجاري — كل ادعاء: قابل للتحقق ولا لأ."""
    cs = _list(claims)
    if not cs:
        return {"ok": False, "verdict": "محتاج ادعاءات الإعلان"}
    vague = [c for c in cs if any(k in c for k in ("الأفضل", "مضمون", "١٠٠٪", "خيالي"))]
    return {"ok": True, "claims": cs, "unverifiable": vague,
            "rule": "الادعاء المبالغ فيه ما يتحسبش دليل",
            "verdict": (f"{len(vague)} ادعاء مبالغ فيه من {len(cs)}" if vague
                        else "مفيش ادعاءات مبالغ فيها")}


def micro_project(idea: str, hours: int = 10) -> dict:
    """٥٣٨: أول مشروع مصغر — خطوات في ساعات محدودة."""
    i = _w(idea)
    if not i:
        return {"ok": False, "verdict": "محتاج فكرة المشروع"}
    try:
        h = int(hours)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الساعات لازم رقم"}
    if h < 2:
        return {"ok": False, "verdict": "المشروع محتاج ساعتين على الأقل"}
    return {"ok": True, "idea": i, "hours": h,
            "steps": ["حدد ناتج واحد", "اعمل نسخة صغيرة", "اعرضها على حد"],
            "verdict": f"مشروع مصغر في {h} ساعة"}


def worker_rights(age, country: str = "") -> dict:
    """٥٣٩: الحقوق المهنية الأولية — بلا مصدر رسمي مفيش حكم قانوني."""
    try:
        a = int(age)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "السن لازم رقم"}
    if a < 10 or a > 80:
        return {"ok": False, "verdict": "السن غير منطقي"}
    c = _w(country)
    if not c:
        return {"ok": True, "legal": False,
                "verdict": "محتاج البلد — الحقوق تختلف بالقانون، ومش هفتي"}
    return {"ok": True, "legal": False, "age": a, "country": c,
            "verdict": f"الحقوق في {c} لازم تتراجع من مصدر رسمي — مش مني"}


def achievement_file(items) -> dict:
    """٥٤٠: ملف الإنجازات — إنجاز بتاريخه ودليله."""
    rows = []
    for it in items or []:
        if isinstance(it, dict) and _w(it.get("what")):
            rows.append({"what": _w(it.get("what")), "date": _w(it.get("date")),
                         "evidence": _w(it.get("evidence"))})
    if not rows:
        return {"ok": False, "verdict": "محتاج إنجازات"}
    no_evidence = [r["what"] for r in rows if not r["evidence"]]
    return {"ok": True, "items": rows, "without_evidence": no_evidence,
            "verdict": f"{len(rows)} إنجاز" +
                       (f"، و{len(no_evidence)} بلا دليل" if no_evidence else "")}


def pitch_coach(pitch: str) -> dict:
    """٥٤١: عرض الفكرة — مشكلة وحل وفائدة في دقيقة."""
    p = _w(pitch)
    if not p:
        return {"ok": False, "verdict": "محتاج نص العرض"}
    parts = {"مشكلة": "المشكلة" in p, "حل": "الحل" in p, "فائدة": "الفائدة" in p}
    missing = [k for k, v in parts.items() if not v]
    return {"ok": True, "words": len(p.split()), "missing": missing,
            "verdict": (f"العرض ناقص: {'، '.join(missing)}" if missing
                        else "العرض فيه المشكلة والحل والفائدة")}


def volunteering(field: str, hours: int = 0) -> dict:
    """٥٤٢: العمل التطوعي — مجال وساعات وتوثيق."""
    f = _w(field)
    if not f:
        return {"ok": False, "verdict": "محتاج مجال التطوع"}
    try:
        h = int(hours)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الساعات لازم رقم"}
    return {"ok": True, "field": f, "hours": h,
            "verdict": f"تطوع في {f}" + (f" — {h} ساعة" if h else "")}


def customer_service_sim(cases) -> dict:
    """٥٤٣: خدمة العملاء — شكوى ورد مناسب."""
    rows = []
    for c in cases or []:
        if isinstance(c, dict) and _w(c.get("case")):
            rows.append({"case": _w(c.get("case")), "reply": _w(c.get("reply"))})
    if not rows:
        return {"ok": False, "verdict": "محتاج حالات عملاء"}
    without = [r["case"] for r in rows if not r["reply"]]
    return {"ok": True, "cases": rows, "unanswered": without,
            "rule": "اعتراف بالمشكلة ثم حل واحد واضح",
            "verdict": f"{len(rows)} حالة" +
                       (f"، و{len(without)} بلا رد" if without else "")}


def savings_goal(target, monthly) -> dict:
    """٥٤٤: هدف مالي صغير — كام شهر للهدف بحساب بسيط."""
    try:
        t = _money(target, "الهدف")
        m = _money(monthly, "التوفير الشهري")
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    if m == 0:
        return {"ok": False, "verdict": "التوفير الشهري لازم أكبر من صفر"}
    months = -(-int(t) // int(m)) if m >= 1 else round(t / m, 1)
    return {"ok": True, "target": t, "monthly": m, "months": months,
            "verdict": f"الهدف {t} في {months} شهر بتوفير {m} شهريًا"}


def job_scam_check(offer) -> dict:
    """٥٤٥: كشف الاحتيال الوظيفي — علامات الخطر في العرض."""
    if not isinstance(offer, dict):
        return {"ok": False, "verdict": "محتاج تفاصيل العرض"}
    flags = []
    if offer.get("pay_first"):
        flags.append("بيطلب فلوس قبل الشغل")
    if offer.get("no_contract"):
        flags.append("مفيش عقد")
    if offer.get("contact_only_chat"):
        flags.append("التواصل شات بس بلا جهة")
    if str(offer.get("pay", "")).strip() in ("كبير جدًا", "مبالغ فيه"):
        flags.append("أجر مبالغ فيه بلا مؤهلات")
    return {"ok": True, "flags": flags, "risky": bool(flags),
            "verdict": ("عرض فيه علامات خطر: " + "، ".join(flags) if flags
                        else "مفيش علامات خطر ظاهرة")}


def identity_workshop(values) -> dict:
    """٥٤٦: الهوية المهنية — قيم الطالب بتوجه اختياره."""
    vs = _list(values)
    if not vs:
        return {"ok": False, "verdict": "محتاج قيم الطالب"}
    return {"ok": True, "values": vs,
            "verdict": f"هوية مبنية على {len(vs)} قيمة"}


def workday_sim(schedule) -> dict:
    """٥٤٧: محاكي يوم العمل — مهام اليوم بترتيبها."""
    rows = []
    for s in schedule or []:
        if isinstance(s, dict) and _w(s.get("task")):
            try:
                m = int(s.get("minutes") or 0)
            except (TypeError, ValueError):
                return {"ok": False, "verdict": "مدة المهمة لازم رقم"}
            rows.append({"task": _w(s.get("task")), "minutes": m})
    if not rows:
        return {"ok": False, "verdict": "محتاج مهام يوم العمل"}
    total = sum(r["minutes"] for r in rows)
    return {"ok": True, "schedule": rows, "total_minutes": total,
            "verdict": f"{len(rows)} مهمة في {total} دقيقة"}


def idea_cost(parts) -> dict:
    """٥٤٨: تقدير تكلفة الفكرة — مجموع الأجزاء بالسعر."""
    rows = []
    for p in parts or []:
        if isinstance(p, dict) and _w(p.get("part")):
            try:
                price = _money(p.get("price", 0), "السعر")
                qty = _money(p.get("qty", 1), "الكمية")
            except ValueError as e:
                return {"ok": False, "verdict": str(e)}
            rows.append({"part": _w(p.get("part")), "total": round(price * qty, 2)})
    if not rows:
        return {"ok": False, "verdict": "محتاج أجزاء الفكرة وأسعارها"}
    total = round(sum(r["total"] for r in rows), 2)
    return {"ok": True, "parts": rows, "total": total,
            "verdict": f"التكلفة التقديرية {total}"}


def pitch_review(pitch: str, elements) -> dict:
    """٥٤٩: مراجعة العرض المهني — العناصر المطلوبة موجودة ولا لأ."""
    p = _w(pitch)
    es = _list(elements)
    if not p:
        return {"ok": False, "verdict": "محتاج نص العرض"}
    if not es:
        return {"ok": False, "verdict": "محتاج عناصر العرض"}
    missing = [e for e in es if e not in p]
    return {"ok": True, "present": [e for e in es if e in p], "missing": missing,
            "verdict": (f"ناقص: {'، '.join(missing)}" if missing else "العرض مكتمل العناصر")}


def purchase_decision(need: str, budget, price) -> dict:
    """٥٥٠: القرار الاستهلاكي — حاجة حقيقية وسعر داخل الميزانية."""
    n = _w(need)
    if not n:
        return {"ok": False, "verdict": "محتاج وصف الحاجة"}
    try:
        b = _money(budget, "الميزانية")
        p = _money(price, "السعر")
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    ok = p <= b
    return {"ok": True, "need": n, "fits": ok,
            "questions": ["محتاجها فعلاً؟", "فيها بديل أرخص؟", "هستخدمها كام مرة؟"],
            "verdict": ("داخل الميزانية — اسأل نفسك ٣ أسئلة قبل الشراء" if ok
                        else "أعلى من ميزانيتك")}

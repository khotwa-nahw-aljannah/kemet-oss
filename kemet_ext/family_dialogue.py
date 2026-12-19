"""الحوار الأسري (chatgpt batch 05 medium): رسالة تقدير، قاموس الحوار الأسري، مترجم تقرير
المدرسة، اتفاق التوقعات، دليل خصوصية الطالب، وسيط اختلاف التخصص، اختيار نشاط أسري، رسالة طلب
الاستقلال، موسوعة مهن الأسرة، دليل الانتقال الدراسي، تدريب الاستماع، بطاقة امتنان، مترجم
الاحتياجات، حوار المستقبل، ودليل الدعم غير الدراسي.

بنود: ٤٨٦–٥٠٠ (chatgpt 05). القاعدة: صوت الطالب محفوظ، ومفيش مشاركة بلا موافقته.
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


def appreciation_message(points) -> dict:
    """٤٨٦: رسالة تقدير للأسرة — إنجاز محدد مش كلام عام."""
    ps = _list(points)
    if not ps:
        return {"ok": False, "verdict": "محتاج نقاط الإنجاز"}
    body = "شكرًا لأنكم ساعدتوني في: " + "، ".join(ps[:3])
    return {"ok": True, "message": body,
            "verdict": f"رسالة تقدير بـ{len(ps[:3])} نقطة محددة"}


def family_dialogue_terms(terms) -> dict:
    """٤٨٧: قاموس الحوار الأسري — مصطلح مدرسي وترجمته للأسرة."""
    rows = []
    for t in terms or []:
        if not isinstance(t, dict):
            continue
        term = _w(t.get("term"))
        plain = _w(t.get("plain"))
        if term and plain:
            rows.append({"term": term, "plain": plain})
    if not rows:
        return {"ok": False, "verdict": "محتاج مصطلحات بترجمتها"}
    return {"ok": True, "terms": rows,
            "verdict": f"{len(rows)} مصطلح مترجم للأسرة"}


def translate_school_report(report) -> dict:
    """٤٨٨: مترجم تقرير المدرسة — الأرقام تتحول لكلام يفهمه الأهل."""
    if not isinstance(report, dict):
        return {"ok": False, "verdict": "محتاج تقرير المدرسة كحقول"}
    lines = []
    for k, v in report.items():
        key = _w(k)
        if key:
            lines.append(f"{key}: {v}")
    if not lines:
        return {"ok": False, "verdict": "التقرير فاضي"}
    return {"ok": True, "lines": lines,
            "rule": "بلا لغة إدارية — كلام واضح للأهل",
            "verdict": f"{len(lines)} بند بشرح مبسط"}


def expectations_agreement(student, family) -> dict:
    """٤٨٩: اتفاق التوقعات — توقعات الطالب والأسرة معروضة جنب بعض."""
    s = _list(student)
    f = _list(family)
    if not s:
        return {"ok": False, "verdict": "محتاج توقعات الطالب"}
    if not f:
        return {"ok": False, "verdict": "محتاج توقعات الأسرة"}
    shared = [x for x in s if x in f]
    return {"ok": True, "student": s, "family": f, "shared": shared,
            "verdict": f"{len(shared)} توقع مشترك من {len(s) + len(f)}"}


def student_privacy_guide(fields) -> dict:
    """٤٩٠: دليل خصوصية الطالب — إيه اللي يتشارك وإيه اللي يفضل خاص."""
    fs = _list(fields)
    if not fs:
        return {"ok": False, "verdict": "محتاج الحقول"}
    private = [f for f in fs if any(k in f for k in ("درج", "محادثة", "كلمة سر", "رقم"))]
    shareable = [f for f in fs if f not in private]
    return {"ok": True, "private": private, "shareable": shareable,
            "rule": "المشاركة بموافقة الطالب — والدرجات مش افتراضيًا",
            "verdict": f"{len(private)} حقل خاص و{len(shareable)} قابل للمشاركة"}


def major_dispute(student_choice: str, family_choice: str, reasons=None) -> dict:
    """٤٩١: وسيط اختلاف التخصص — الخيارين بأسبابهم بلا فرض رأي."""
    s, f = _w(student_choice), _w(family_choice)
    if not s or not f:
        return {"ok": False, "verdict": "محتاج خيار الطالب وخيار الأسرة"}
    rs = _list(reasons)
    return {"ok": True, "student": s, "family": f, "reasons": rs,
            "rule": "نعرض ونسمع — القرار للطالب بعد نقاش",
            "verdict": f"اختلاف بين {s} و{f} — نقاش بأسباب"}


def family_activity_choice(preferences) -> dict:
    """٤٩٢: اختيار نشاط أسري — نشاط يناسب الجميع بوقت محدد."""
    ps = _list(preferences)
    if not ps:
        return {"ok": False, "verdict": "محتاج تفضيلات الأسرة"}
    return {"ok": True, "preferences": ps,
            "options": ["مشي قصير", "لعبة جماعية", "حكاية من الكبير"],
            "verdict": f"٣ أنشطة تناسب {len(ps)} تفضيل"}


def independence_request(reason: str, ask: str = "") -> dict:
    """٤٩٣: رسالة طلب الاستقلال — طلب محدد ومحترم مش مواجهة."""
    r = _w(reason)
    if not r:
        return {"ok": False, "verdict": "محتاج سبب الطلب"}
    a = _w(ask) or "مساحة أكبر لتنظيم وقتي"
    return {"ok": True, "message": f"ممكن نتفق على {a}؟ السبب إن {r}.",
            "verdict": "طلب محدد ومحترم جاهز"}


def family_careers(entries) -> dict:
    """٤٩٤: موسوعة مهن الأسرة — مهن الأقارب وتجربتهم العملية."""
    rows = []
    for e in entries or []:
        if isinstance(e, dict):
            person = _w(e.get("person"))
            job = _w(e.get("job"))
        else:
            person, job = "", _w(e)
        if person and job:
            rows.append({"person": person, "job": job, "note": _w(e.get("note") if isinstance(e, dict) else "")})
    if not rows:
        return {"ok": False, "verdict": "محتاج مهن بأسماء أصحابها"}
    return {"ok": True, "careers": rows,
            "verdict": f"{len(rows)} مهنة في العائلة"}


def school_transition(from_stage: str, to_stage: str) -> dict:
    """٤٩٥: دليل الانتقال الدراسي — اللي بيتغير في المرحلة الجديدة."""
    a, b = _w(from_stage), _w(to_stage)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج المرحلة الحالية والجديدة"}
    if a == b:
        return {"ok": False, "verdict": "المرحلتين متطابقتين — مفيش انتقال"}
    return {"ok": True, "from": a, "to": b,
            "checklist": ["المواد الجديدة", "طريقة الامتحان", "أدوات المرحلة"],
            "verdict": f"انتقال من {a} لـ{b} بـ٣ نقاط"}


def family_listening(role: str = "الأهل") -> dict:
    """٤٩٦: تدريب الاستماع الأسري — إزاي تسمع من غير ما تقاطع."""
    r = _w(role)
    if not r:
        return {"ok": False, "verdict": "محتاج الدور (طالب/أهل)"}
    return {"ok": True, "role": r,
            "steps": ["اسأل سؤال مفتوح", "استنى لحد ما يخلص", "لخص اللي فهمته"],
            "verdict": f"تدريب استماع لـ{r} في ٣ خطوات"}


def gratitude_card(person: str, reason: str = "") -> dict:
    """٤٩٧: بطاقة امتنان منزلية — شكر محدد لشخص محدد."""
    p = _w(person)
    if not p:
        return {"ok": False, "verdict": "محتاج اسم الشخص"}
    r = _w(reason) or "وقفتك معايا"
    return {"ok": True, "message": f"شكرًا يا {p} على {r}.",
            "verdict": "بطاقة امتنان جاهزة"}


def needs_translator(needs) -> dict:
    """٤٩٨: مترجم احتياجات الطالب — الحاجة بلغة يفهمها الأهل والمدرس."""
    ns = _list(needs)
    if not ns:
        return {"ok": False, "verdict": "محتاج احتياجات الطالب"}
    return {"ok": True, "needs": ns,
            "format": [{"need": n, "ask": f"محتاج {n}"} for n in ns],
            "verdict": f"{len(ns)} احتياج بصيغة طلب واضحة"}


def future_dialogue(options) -> dict:
    """٤٩٩: حوار اختيار المستقبل — الخيارات بإيجابياتها ومخاطرها."""
    rows = []
    for o in options or []:
        if isinstance(o, dict) and _w(o.get("option")):
            rows.append({"option": _w(o.get("option")),
                         "pros": _w(o.get("pros")), "cons": _w(o.get("cons"))})
    if not rows:
        return {"ok": False, "verdict": "محتاج خيارات مستقبلية"}
    return {"ok": True, "options": rows,
            "rule": "القرار للطالب — إحنا بنوضح بس",
            "verdict": f"{len(rows)} خيار بإيجابياته ومخاطره"}


def non_academic_support(area: str) -> dict:
    """٥٠٠: دليل الدعم غير الدراسي — دعم في غير الدراسة بلا تحويلها لمهمة."""
    a = _w(area)
    table = {"نوم": "تنظيم وقت النوم", "رياضة": "حركة ٢٠ دقيقة يوميًا",
             "أصدقاء": "وقت للقاء بلا شاشات", "مهارة": "تدريب مهارة غير دراسية"}
    if a not in table:
        return {"ok": False, "verdict": "المجال لازم: " + "، ".join(table)}
    return {"ok": True, "area": a, "tip": table[a],
            "verdict": f"دعم {a}: {table[a]}"}

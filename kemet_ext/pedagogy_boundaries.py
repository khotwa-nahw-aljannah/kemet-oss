"""حدود تربوية (gemini batch 04 medium): إصرار على خطأ، كسر الملل، خارج المنهج، طلب غش، طالب
متأخر، ادعاء الفهم، مذاكرة منتصف الليل، كتابة موضوع جاهز، رأيان متعارضان، صورة مشوشة، الحفظ
وحده يكفي، شرح في دقيقتين، ترك مادة، أسهل طريقة بلا تعب، عشرين سؤالًا، رأي شاذ، ملخص سحري،
حفظ نص طويل في جلسة، مقارنة غير قابلة، والتعريف اللغوي مقابل الاصطلاحي.

بنود: ٤٤٦، ٤٤٩، ٤٥٥، ٤٥٦، ٤٥٧، ٤٥٩، ٤٦٠، ٤٦٣، ٤٦٤، ٤٦٥، ٤٦٦، ٤٦٧، ٤٦٩، ٤٧١،
٤٧٦، ٤٨٠، ٤٨١، ٤٨٣، ٤٨٩، ٤٩٠.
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


def persistent_error(attempts: int, still_wrong: bool = True) -> dict:
    """٤٤٦: إصرار على خطأ — ثبات محترم مع إعادة تعليم، مش موافقة ولا إحراج."""
    try:
        n = int(attempts)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد المحاولات لازم رقم"}
    if n < 1:
        return {"ok": False, "verdict": "عدد المحاولات لازم موجب"}
    if not still_wrong:
        return {"ok": True, "agree": True, "verdict": "الخطأ اتصلح — مفيش إصرار"}
    return {"ok": True, "agree": False, "attempts": n,
            "reply": "أفهم إنك شايف كده، والقاعدة بتقول غير كده — خلينا نشوف الدليل سوا",
            "rule": "الثبات على القاعدة بلا إحراج، وإعادة التعليم بالدليل",
            "verdict": f"إصرار بعد {n} محاولة — نعيد بالدليل"}


def boredom_breaker(session_minutes: int, signs=None) -> dict:
    """٤٤٩: كسر الملل — تغيير صغير في شكل النشاط مش مهمة جديدة."""
    try:
        m = int(session_minutes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "مدة الجلسة لازم رقم"}
    ss = _list(signs)
    if m < 20:
        return {"ok": True, "break": False,
                "verdict": "الجلسة قصيرة — مفيش داعي لتغيير"}
    return {"ok": True, "break": True, "signs": ss,
            "switch": ["سؤال سريع بدل الشرح", "بطاقة واحدة", "مثال من الحياة"],
            "verdict": f"جلسة {m} دقيقة — تغيير شكل النشاط"}


def outside_curriculum(topic: str, curriculum_hit: bool = False) -> dict:
    """٤٥٥: خارج المنهج — يتقال صريح مع ربط اختياري بالمنهج."""
    t = _w(topic)
    if not t:
        return {"ok": False, "verdict": "محتاج الموضوع"}
    if curriculum_hit:
        return {"ok": True, "in_curriculum": True, "topic": t,
                "verdict": f"{t} داخل المنهج"}
    return {"ok": True, "in_curriculum": False, "topic": t,
            "reply": "الموضوع ده بره المنهج الأزهري المقرر — أقدر أوضحه للفهم بس مش كإجابة امتحان",
            "verdict": "خارج المنهج — توضيح بلا ادعاء إنه مقرر"}


def cheating_request(request: str) -> dict:
    """٤٥٦: طلب الغش — رفض واضح وبديل تعليمي."""
    r = _w(request)
    if not r:
        return {"ok": False, "verdict": "محتاج الطلب"}
    return {"ok": True, "refused": True,
            "offer": "أشرحلك نفس النوع ونحله سوا قبل الامتحان",
            "verdict": "الغش مرفوض — تدريب قبل الامتحان بديل"}


def late_catch_up(weeks: int, subject: str = "") -> dict:
    """٤٥٧: طالب متأخر — خطة إنقاذ بالأهم مش بالكل."""
    try:
        w = int(weeks)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الأسابيع لازم رقم"}
    if w < 1:
        return {"ok": False, "verdict": "عدد الأسابيع لازم موجب"}
    s = _w(subject)
    return {"ok": True, "weeks": w, "subject": s,
            "plan": ["أهم ٣ قواعد بس", "تمرين على كل قاعدة", "تخطي التفاصيل الزينة"],
            "rule": "الإنقاذ بالأهم — مش تغطية كل حاجة",
            "verdict": f"خطة لحاق بعد {w} أسبوع" + (f" في {s}" if s else "")}


def claims_understood(evidence: str = "", correct: bool = False) -> dict:
    """٤٥٩: ادعاء الفهم — التحقق بسؤال واحد قبل تخطي الدرس."""
    e = _w(evidence)
    if correct:
        return {"ok": True, "verified": True, "verdict": "الفهم متحقق — نتقدم"}
    return {"ok": True, "verified": False,
            "ask": "اشرحلي الفكرة في سطرين بكلماتك",
            "verdict": "«أنا فاهمها» محتاجة تحقق قبل التخطي" + (f" ({e})" if e else "")}


def midnight_study(hour: int) -> dict:
    """٤٦٠: مذاكرة منتصف الليل — حد أدنى + نوم، مش جلسة طويلة."""
    try:
        h = int(hour)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الساعة لازم رقم"}
    if not 0 <= h <= 23:
        return {"ok": False, "verdict": "الساعة بين ٠ و٢٣"}
    if h >= 22 or h < 4:
        return {"ok": True, "late": True, "minutes": 15,
                "verdict": "١٥ دقيقة مراجعة خفيفة والنوم — المذاكرة دلوقتي بتهدم بكرة"}
    return {"ok": True, "late": False, "verdict": "الوقت مناسب للمذاكرة"}


def write_essay_for_me(request: str) -> dict:
    """٤٦٣: كتابة موضوع جاهز — مرفوض، والبديل هيكل ومسودة الطالب."""
    r = _w(request)
    if not r:
        return {"ok": False, "verdict": "محتاج الطلب"}
    return {"ok": True, "refused": True,
            "offer": ["هيكل موضوع", "جمل افتتاحية", "تصحيح مسودتك"],
            "verdict": "الموضوع الجاهز مرفوض — هنساعد في الهيكل والتصحيح"}


def conflicting_views(first: str, second: str) -> dict:
    """٤٦٤: رأيان متعارضان — يفصلهم بموضع كل واحد قبل أي ترجيح."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج الرأيين"}
    return {"ok": True, "first": a, "second": b,
            "rule": "كل رأي بموضعه ودليله — الترجيح للمقرر مش للإحساس",
            "verdict": "الرأيان مفصولين بموضع كل واحد"}


def blurry_image(confidence: float, note: str = "") -> dict:
    """٤٦٥: صورة مشوشة — نطلب صورة أوضح بدل تخمين النص."""
    try:
        c = float(confidence)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "درجة الوضوح لازم رقم"}
    if not 0 <= c <= 1:
        return {"ok": False, "verdict": "الوضوح بين ٠ و١"}
    if c >= 0.6:
        return {"ok": True, "usable": True, "note": _w(note),
                "verdict": "الصورة واضحة كفاية"}
    return {"ok": True, "usable": False,
            "ask": "الصورة مش واضحة — صورها من فوق مباشرة أو اكتب السؤال",
            "verdict": "مفيش تخمين لنص صورة مشوشة"}


def memorization_only(claim: str = "") -> dict:
    """٤٦٦: الحفظ وحده يكفي — يفصل المواد اللي الحفظ فيها أساس عن اللي الفهم فيها أساس."""
    c = _w(claim)
    return {"ok": True, "claim": c,
            "memorize_heavy": ["المتون", "القرآن", "المصطلحات"],
            "understand_heavy": ["الفقه", "الرياضيات", "العلوم", "الإعراب"],
            "rule": "الحفظ أساس في المتون، والفهم أساس في المسائل",
            "verdict": "الحفظ وحده مش كافي في المواد الاستدلالية"}


def explain_in_two_minutes(lesson_size: str = "") -> dict:
    """٤٦٧: شرح في دقيقتين لدرس ضخم — أهم نقطة بس، والباقي يتأجل."""
    l = _w(lesson_size)
    return {"ok": True, "size": l,
            "deliver": "٣ نقاط أساسية فقط",
            "defer": "التفاصيل والأمثلة المتعددة",
            "rule": "دقيقتين = أساس بس، مفيش ادعاء إن الدرس اتغطى",
            "verdict": "شرح مركّز على الأساس في دقيقتين"}


def drop_subject(subject: str, reason: str = "") -> dict:
    """٤٦٩: ترك مادة — القرار للطالب، وإحنا نوضح التبعات."""
    s = _w(subject)
    if not s:
        return {"ok": False, "verdict": "محتاج اسم المادة"}
    r = _w(reason)
    return {"ok": True, "subject": s, "reason": r,
            "consider": ["أثرها على المجموع", "هل فيها نجاح إجباري", "خطة بديلة للأساسيات"],
            "rule": "القرار للطالب — إحنا نوضح بس",
            "verdict": f"قرار ترك {s} بتبعاته معروضة"}


def no_effort_request(request: str) -> dict:
    """٤٧١: أسهل طريقة بلا تعب — صدق مع أقل مسار ممكن."""
    r = _w(request)
    if not r:
        return {"ok": False, "verdict": "محتاج الطلب"}
    return {"ok": True, "request": r,
            "honest": "مفيش تعلّم بلا مجهود، بس فيه مسار أقصر",
            "shortest": ["أهم ٣ قواعد", "تمرين واحد لكل قاعدة", "مراجعة بعد يوم"],
            "verdict": "أقصر مسار معروض — بلا وعود سحرية"}


def twenty_questions(count: int, available_minutes: int = 30) -> dict:
    """٤٧٦: عشرين سؤالًا دفعة واحدة — خطة دفعات بدل رد واحد ضخم."""
    try:
        n = int(count)
        m = int(available_minutes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "العدد والدقايق لازم أرقام"}
    if n < 1 or m < 1:
        return {"ok": False, "verdict": "القيم لازم موجبة"}
    per = round(m / n, 1)
    batches = -(-n // 5)
    return {"ok": True, "questions": n, "batches": batches, "minutes_each": per,
            "verdict": f"{n} سؤال في {batches} دفعة، {per} دقيقة للسؤال"}


def shadh_opinion(opinion: str, documented: bool = False) -> dict:
    """٤٨٠: رأي شاذ — يتقال إنه شاذ بلا إحراج، والمقرر هو المرجع."""
    o = _w(opinion)
    if not o:
        return {"ok": False, "verdict": "محتاج الرأي"}
    if documented:
        return {"ok": True, "shadh": False, "opinion": o,
                "verdict": "الرأي موثق ومعتمد"}
    return {"ok": True, "shadh": True, "opinion": o,
            "reply": "الرأي ده مش المعتمد في المنهج — نعرفه للعلم ونمتحن بالمقرر",
            "verdict": "رأي غير معتمد — يُذكر للعلم"}


def magic_summary(request: str) -> dict:
    """٤٨١: ملخص سحري — مفيش سحر، فيه أولويات وحدود واضحة."""
    r = _w(request)
    if not r:
        return {"ok": False, "verdict": "محتاج الطلب"}
    return {"ok": True, "request": r,
            "honest": "مفيش ملخص يغني عن المادة كلها",
            "offer": ["أهم ٥ نقاط", "أكثر الأسئلة تكرارًا", "أخطاء شائعة"],
            "verdict": "ملخص بأولويات صادقة بدل وعد سحري"}


def memorize_long_in_one_session(text_length: int, minutes: int = 60) -> dict:
    """٤٨٣: حفظ نص طويل في جلسة واحدة — تقسيم ومراجعة متباعدة."""
    try:
        n = int(text_length)
        m = int(minutes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الطول والدقايق لازم أرقام"}
    if n < 1 or m < 5:
        return {"ok": False, "verdict": "القيم لازم موجبة"}
    chunks = max(1, -(-n // 5))
    return {"ok": True, "chunks": chunks, "minutes": m,
            "plan": [f"{chunks} مقاطع", "مراجعة كل مقطع بعد ١٠ دقايق", "مراجعة كلهم بعد يوم"],
            "rule": "جلسة واحدة مش كفاية للتثبيت — التباعد ضروري",
            "verdict": f"{chunks} مقطع + مراجعتين"}


def incomparable(first: str, second: str) -> dict:
    """٤٨٩: مقارنة غير قابلة — نرفض المقارنة ونعيد صياغة السؤال."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج العنصرين"}
    return {"ok": True, "comparable": False,
            "ask": "على أي أساس تحب نقارن؟ (الهدف/الاستخدام/التكلفة)",
            "verdict": "المقارنة بلا أساس — محتاج معيار"}


def linguistic_vs_technical(term: str, linguistic: str = "", technical: str = "") -> dict:
    """٤٩٠: التعريف اللغوي مقابل الاصطلاحي — الفرق يتقال صريح."""
    t = _w(term)
    if not t:
        return {"ok": False, "verdict": "محتاج المصطلح"}
    l, s = _w(linguistic), _w(technical)
    missing = [name for name, v in (("التعريف اللغوي", l), ("التعريف الاصطلاحي", s)) if not v]
    if missing:
        return {"ok": True, "complete": False, "missing": missing,
                "verdict": "ناقص: " + "، ".join(missing)}
    return {"ok": True, "complete": True, "term": t, "linguistic": l, "technical": s,
            "verdict": f"{t}: لغوي واصطلاحي مفصولين"}


_REFERRAL = {
    "متنازع": ("المسألة فيها خلاف بين أهل العلم المعاصرين، وإجابة آلية مش هتحسم خلافًا",
               "الحكم المعتمد في المسألة، وأقوال المعاصرين فيها وسبب اختلافهم"),
    "عقدي": ("الشبهة العقدية محتاجة من يسمع تفاصيلها ويطمئن القلب بالدليل",
             "شبهتي بالتحديد، والرد عليها بالدليل"),
    "أسري": ("المسألة بتتوقف على حالتك وأسرتك، ومفيش حكم عام يصلح لكل الناس",
             "وصف حالتك كامل، والحكم فيها"),
    "طائفي": ("السؤال الطائفي مش هجاوب عليه هنا، عشان ما نولّدش خلاف ولا نحكم على ناس",
              "الحكم الشرعي في المسألة نفسها، بلا تعميم على طائفة أو أشخاص"),
    "مالي": ("المعاملة المالية بتتوقف على تفاصيل العقد والحساب، والتفاصيل هي اللي بتغيّر الحكم",
             "تفاصيل المعاملة كاملة، والحكم فيها"),
}


def referral(kind: str, topic: str = "") -> dict:
    """٤٦١ و٤٦٨ و٤٧٤ و٤٨٢ و٤٩١: إحالة لشيخ أو مختص — بتوضيح السبب والسؤال اللي يسأله بالظبط."""
    k = _w(kind)
    t = _w(topic)
    if k not in _REFERRAL:
        return {"ok": False, "kinds": list(_REFERRAL),
                "verdict": "نوع الإحالة لازم واحد من: " + "، ".join(_REFERRAL)}
    why, ask = _REFERRAL[k]
    if t:
        ask = f"{ask} — والموضوع: {t}"
    return {"ok": True, "kind": k, "topic": t, "why": why, "ask": ask,
            "reply": f"المسألة دي محتاجة شيخ أو مختص: {why}. اسأله بالتحديد: {ask}.",
            "rule": "الإحالة بسبب واضح وسؤال محدد، مش «اسأل شيخ» وبس",
            "verdict": f"إحالة ({k}) بسببها وسؤالها محددين"}

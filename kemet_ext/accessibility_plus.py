"""إمكانية الوصول والموهوبون (chatgpt batch 05 medium): القراءة الميسرة، قارئ المقاطع، التمييز
الصوتي البصري، الخط الواضح، التعليمات المتدرجة، الاستجابة البديلة، نمط التعلم المفضل، القراءة
الصوتية البطيئة، تقسيم المهام، التواصل غير اللفظي، دعم الموهوب، الأسئلة المفتوحة، الربط بين
التخصصات، معرض الإنجاز، التفكير الابتكاري، الإثراء العلمي، الكتابة الإبداعية، الباحث الصغير،
الاختراع الورقي، المسابقات، المسار المرئي، اللغة السهلة، القراءة المتأنية، البدائل الحسية،
المساحة البيضاء، التفاعل البديل، الدعم المتخصص، تكييف النشاط، التعبير البديل، وبوابة التفوق.

بنود: ٥٧١–٦٠٠ (chatgpt 05). القاعدة: تيسير بلا وصمة، وأي حاجة محتاجة متخصص تتحال له.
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


def accessible_reading(options) -> dict:
    """٥٧١: واجهة القراءة الميسرة — إعدادات مقروءة للطالب."""
    if not isinstance(options, dict) or not options:
        return {"ok": False, "verdict": "محتاج إعدادات القراءة"}
    base = {"font_size": 18, "line_spacing": 1.8, "max_words_per_line": 12}
    base.update({k: v for k, v in options.items() if v is not None})
    return {"ok": True, "settings": base,
            "verdict": f"قراءة ميسرة: خط {base['font_size']} وتباعد {base['line_spacing']}"}


def comfortable_reader(paragraph_words, max_words: int = 12) -> dict:
    """٥٧٢: قارئ المقاطع — تقسيم الفقرة لمقاطع مريحة."""
    try:
        n = int(paragraph_words)
        m = int(max_words)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الكلمات لازم رقم"}
    if m < 3:
        return {"ok": False, "verdict": "حد الكلمات لازم ٣ على الأقل"}
    parts = -(-n // m)
    return {"ok": True, "words": n, "chunks": parts,
            "verdict": f"{n} كلمة في {parts} مقطع"}


def audio_visual_discrimination(pairs) -> dict:
    """٥٧٣: التمييز الصوتي البصري — أزواج متشابهة تتدرب على التفريق."""
    rows = []
    for p in pairs or []:
        if isinstance(p, dict) and _w(p.get("a")) and _w(p.get("b")):
            rows.append({"a": _w(p.get("a")), "b": _w(p.get("b"))})
    if not rows:
        return {"ok": False, "verdict": "محتاج أزواج متشابهة"}
    return {"ok": True, "pairs": rows,
            "verdict": f"{len(rows)} زوج للتدريب"}


def clear_font_mode(on: bool = True) -> dict:
    """٥٧٤: وضع الخط الواضح — خط أكبر وتباعد أوسع بلا زخرفة."""
    if on:
        return {"ok": True, "on": True,
                "settings": {"font_size": 20, "line_spacing": 2.0, "decorative": False},
                "verdict": "وضع الخط الواضح شغال"}
    return {"ok": True, "on": False, "verdict": "الخط الافتراضي"}


def graded_instructions(steps) -> dict:
    """٥٧٥: التعليمات المتدرجة — خطوة واحدة في كل مرة."""
    st = _list(steps)
    if not st:
        return {"ok": False, "verdict": "محتاج خطوات التعليمات"}
    return {"ok": True, "steps": [{"n": i + 1, "text": s} for i, s in enumerate(st)],
            "rule": "خطوة واحدة تظهر في المرة — مفيش قايمة طويلة مرة واحدة",
            "verdict": f"{len(st)} خطوة متدرجة"}


def alternative_response(question: str, modes) -> dict:
    """٥٧٦: الاستجابة البديلة — الطالب يجاوب بالطريقة اللي تناسبه."""
    q = _w(question)
    ms = _list(modes)
    if not q:
        return {"ok": False, "verdict": "محتاج السؤال"}
    allowed = [m for m in ms if m in ("كتابة", "كلام", "اختيار", "إشارة", "رسم")]
    if not allowed:
        return {"ok": False, "verdict": "محتاج طرق استجابة مسموحة"}
    return {"ok": True, "question": q, "modes": allowed,
            "verdict": f"الإجابة مسموحة بـ{len(allowed)} طريقة"}


def learning_style(preferences) -> dict:
    """٥٧٧: نمط التعلم المفضل — تفضيل الطالب مش تصنيف علمي ثابت."""
    ps = _list(preferences)
    if not ps:
        return {"ok": False, "verdict": "محتاج تفضيلات الطالب"}
    return {"ok": True, "preferences": ps,
            "rule": "ده تفضيل مؤقت — مش تشخيص ولا تصنيف ثابت",
            "verdict": f"{len(ps)} تفضيل مسجل"}


def slow_audio_reading(text: str, words_per_minute: int = 90) -> dict:
    """٥٧٨: القراءة الصوتية البطيئة — سرعة أقل بلا حذف كلام."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج النص"}
    try:
        wpm = int(words_per_minute)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "السرعة لازم رقم"}
    if not 60 <= wpm <= 180:
        return {"ok": False, "verdict": "السرعة بين ٦٠ و١٨٠ كلمة/دقيقة"}
    words = len(t.split())
    return {"ok": True, "wpm": wpm, "seconds": round(60 * words / wpm),
            "verdict": f"{words} كلمة في {round(60 * words / wpm)} ثانية"}


def cognitive_task_split(task: str, parts) -> dict:
    """٥٧٩: مقسم المهام الإدراكي — مهمة كبيرة لأجزاء صغيرة."""
    t = _w(task)
    ps = _list(parts)
    if not t:
        return {"ok": False, "verdict": "محتاج المهمة"}
    if len(ps) < 2:
        return {"ok": False, "verdict": "محتاج جزئين على الأقل"}
    return {"ok": True, "task": t, "parts": ps,
            "verdict": f"المهمة اتقسمت لـ{len(ps)} جزء"}


def nonverbal_communication(context: str = "") -> dict:
    """٥٨٠: التواصل غير اللفظي — إشارات الموقف مش تشخيص."""
    c = _w(context)
    return {"ok": True, "context": c,
            "cues": ["نظرة العين", "وضع الجسم", "نبرة الصوت"],
            "rule": "الإشارة تُقرأ مع الكلام — مش لوحدها",
            "verdict": "٣ إشارات تُقرأ في سياقها"}


def gifted_support(needs) -> dict:
    """٥٨١: دعم الموهوب — إثراء مش تكديس مهام."""
    ns = _list(needs)
    if not ns:
        return {"ok": False, "verdict": "محتاج احتياجات الطالب"}
    return {"ok": True, "needs": ns,
            "offer": ["سؤال مفتوح أعمق", "مشروع صغير", "قراءة إضافية واحدة"],
            "rule": "إثراء في العمق — مش كمية أكبر من نفس الشيء",
            "verdict": f"إثراء على {len(ns)} احتياج"}


def open_questions_lab(questions) -> dict:
    """٥٨٢: مختبر الأسئلة المفتوحة — سؤال بلا إجابة واحدة."""
    qs = _list(questions)
    if not qs:
        return {"ok": False, "verdict": "محتاج أسئلة"}
    closed = [q for q in qs if q.strip().endswith("؟") and len(q.split()) < 4]
    return {"ok": True, "questions": qs, "maybe_closed": closed,
            "verdict": f"{len(qs)} سؤال، و{len(closed)} ممكن يكون مقفول"}


def interdisciplinary_links(topic: str, subjects) -> dict:
    """٥٨٣: الربط بين التخصصات — الموضوع من أكتر من زاوية."""
    t = _w(topic)
    ss = _list(subjects)
    if not t:
        return {"ok": False, "verdict": "محتاج الموضوع"}
    if len(ss) < 2:
        return {"ok": False, "verdict": "محتاج تخصصين على الأقل"}
    return {"ok": True, "topic": t, "subjects": ss,
            "verdict": f"{t} مربوط بـ{len(ss)} تخصص"}


def achievement_gallery(items) -> dict:
    """٥٨٤: معرض إنجاز الموهوبين — إنجاز بدليله وموافقته على العرض."""
    rows = []
    for it in items or []:
        if isinstance(it, dict) and _w(it.get("what")):
            rows.append({"what": _w(it.get("what")),
                         "evidence": _w(it.get("evidence")),
                         "consent": bool(it.get("consent", False))})
    if not rows:
        return {"ok": False, "verdict": "محتاج إنجازات"}
    shown = [r["what"] for r in rows if r["consent"] and r["evidence"]]
    return {"ok": True, "items": rows, "shown": shown,
            "rule": "مفيش عرض إنجاز بلا موافقة الطالب ودليل",
            "verdict": f"{len(shown)} إنجاز قابل للعرض من {len(rows)}"}


def innovative_thinking(problem: str) -> dict:
    """٥٨٥: التفكير الابتكاري — أسئلة تغيير بدل انتظار الفكرة."""
    p = _w(problem)
    if not p:
        return {"ok": False, "verdict": "محتاج المشكلة"}
    return {"ok": True, "problem": p,
            "prompts": ["شيل جزء", "اعكس الترتيب", "بدّل الخامة", "اجمع حاجتين"],
            "verdict": "٤ أسئلة لتوليد أفكار"}


def enrichment_guide(subject: str, depth: str = "متوسط") -> dict:
    """٥٨٦: الإثراء العلمي — عمق مناسب بلا غرق."""
    s = _w(subject)
    if not s:
        return {"ok": False, "verdict": "محتاج المادة"}
    d = _w(depth)
    if d not in ("خفيف", "متوسط", "عميق"):
        return {"ok": False, "verdict": "العمق لازم: خفيف أو متوسط أو عميق"}
    return {"ok": True, "subject": s, "depth": d,
            "verdict": f"إثراء {d} في {s}"}


def advanced_creative_writing(brief: str, constraints=None) -> dict:
    """٥٨٧: الكتابة الإبداعية المتقدمة — بريف وقيود واضحة."""
    b = _w(brief)
    if not b:
        return {"ok": False, "verdict": "محتاج بريف الكتابة"}
    cs = _list(constraints)
    return {"ok": True, "brief": b, "constraints": cs,
            "verdict": f"بريف إبداعي" + (f" بـ{len(cs)} قيد" if cs else "")}


def junior_researcher(question: str, sources=()) -> dict:
    """٥٨٨: الباحث الصغير — سؤال ومصادر، والاستنتاج منفصل عن النقل."""
    q = _w(question)
    ss = _list(sources)
    if not q:
        return {"ok": False, "verdict": "محتاج سؤال البحث"}
    if not ss:
        return {"ok": False, "verdict": "محتاج مصادر — بحث بلا مصدر مش بحث"}
    return {"ok": True, "question": q, "sources": ss,
            "rule": "نص المصدر منفصل عن استنتاج الطالب",
            "verdict": f"بحث بسؤال و{len(ss)} مصدر"}


def paper_invention(materials, goal: str = "") -> dict:
    """٥٨٩: الاختراع الورقي — أدوات بسيطة وهدف واضح."""
    ms = _list(materials)
    if not ms:
        return {"ok": False, "verdict": "محتاج المواد المتاحة"}
    g = _w(goal)
    if not g:
        return {"ok": True, "materials": ms,
                "verdict": "محتاج هدف الاختراع"}
    return {"ok": True, "materials": ms, "goal": g,
            "verdict": f"اختراع من {len(ms)} مادة لهدف: {g}"}


def science_competitions(kind: str = "") -> dict:
    """٥٩٠: مرشد المسابقات — التجهيز والمواعيد من مصدر رسمي."""
    k = _w(kind)
    if not k:
        return {"ok": False, "verdict": "محتاج نوع المسابقة"}
    return {"ok": True, "kind": k,
            "checklist": ["شروط المسابقة من المصدر الرسمي", "موعد التسليم", "المطلوب"],
            "rule": "الشروط والمواعيد تتراجع من إعلان المسابقة نفسه",
            "verdict": f"تجهيز لمسابقة {k}"}


def visual_learning_path(steps) -> dict:
    """٥٩١: المسار المرئي — خطوات بصرية مرتبة."""
    st = _list(steps)
    if not st:
        return {"ok": False, "verdict": "محتاج خطوات المسار"}
    return {"ok": True, "path": [{"step": i + 1, "visual": s} for i, s in enumerate(st)],
            "verdict": f"مسار مرئي من {len(st)} خطوة"}


def easy_language(term: str, simple: str = "") -> dict:
    """٥٩٢: اللغة السهلة — المصطلح بجملة قصيرة."""
    t = _w(term)
    if not t:
        return {"ok": False, "verdict": "محتاج المصطلح"}
    s = _w(simple)
    if not s:
        return {"ok": True, "term": t,
                "verdict": "محتاج التعريف السهل — مش هخترعه"}
    long_words = [w for w in s.split() if len(w) > 10]
    return {"ok": True, "term": t, "simple": s, "long_words": long_words,
            "verdict": ("التعريف سهل" if not long_words
                        else f"فيه {len(long_words)} كلمة طويلة — بسّطها")}


def careful_reading(text: str, checks) -> dict:
    """٥٩٣: القراءة المتأنية — نقاط توقف أثناء القراءة."""
    t = _w(text)
    cs = _list(checks)
    if not t:
        return {"ok": False, "verdict": "محتاج النص"}
    if not cs:
        return {"ok": False, "verdict": "محتاج نقاط التوقف"}
    found = [c for c in cs if c in t]
    return {"ok": True, "checks": cs, "found": found,
            "verdict": f"{len(found)} من {len(cs)} نقطة موجودة في النص"}


def sensory_alternatives(need: str) -> dict:
    """٥٩٤: البدائل الحسية — بديل لكل حاسة عند الحاجة."""
    n = _w(need)
    table = {"سمع": ["نص مكتوب", "ترجمة نصية للصوت"],
             "بصر": ["قراءة صوتية", "وصف نصي للصورة"],
             "لمس": ["لوحة مفاتيح بديلة", "إدخال صوتي"]}
    if n not in table:
        return {"ok": False, "verdict": "الحاسة لازم: " + "، ".join(table)}
    return {"ok": True, "sense": n, "alternatives": table[n],
            "verdict": f"بدائل {n}: {len(table[n])}"}


def whitespace_organizer(elements) -> dict:
    """٥٩٥: منظم المساحة البيضاء — ٣ عناصر في الشاشة كحد أقصى."""
    es = _list(elements)
    if not es:
        return {"ok": False, "verdict": "محتاج عناصر الشاشة"}
    keep = es[:3]
    hidden = es[3:]
    return {"ok": True, "keep": keep, "hidden": hidden,
            "verdict": f"{len(keep)} عنصر ظاهر" + (f" و{len(hidden)} مخفي" if hidden else "")}


def alternative_interaction(mode: str) -> dict:
    """٥٩٦: التفاعل البديل — طريقة تفاعل تناسب القدرة."""
    m = _w(mode)
    table = {"صوت": "أوامر صوتية", "لمس": "أزرار كبيرة", "لوحة": "اختصارات",
             "إشارة": "اختيار بإشارة"}
    if m not in table:
        return {"ok": False, "verdict": "الطريقة لازم: " + "، ".join(table)}
    return {"ok": True, "mode": m, "interaction": table[m],
            "verdict": f"تفاعل بـ{table[m]}"}


def specialist_support(need: str) -> dict:
    """٥٩٧: الدعم المتخصص — الحاجة المتخصصة تتحال لمتخصص."""
    n = _w(need)
    if not n:
        return {"ok": False, "verdict": "محتاج الحاجة"}
    return {"ok": True, "need": n, "refer": True,
            "message": "الحاجة دي محتاجة متخصص — إحنا نساعد في المذاكرة بس",
            "verdict": "إحالة لمتخصص"}


def activity_adaptation(activity: str, constraints) -> dict:
    """٥٩٨: تكييف النشاط — نفس الهدف بشكل يناسب القيود."""
    a = _w(activity)
    cs = _list(constraints)
    if not a:
        return {"ok": False, "verdict": "محتاج النشاط"}
    if not cs:
        return {"ok": False, "verdict": "محتاج القيود (وقت/حركة/سمع/بصر)"}
    return {"ok": True, "activity": a, "constraints": cs,
            "rule": "الهدف ثابت — الشكل يتغير",
            "verdict": f"{a} متكيّف مع {len(cs)} قيد"}


def alternative_expression(modes) -> dict:
    """٥٩٩: مساحة التعبير البديل — الطالب يعبّر بالطريقة اللي يقدرها."""
    ms = _list(modes)
    if not ms:
        return {"ok": False, "verdict": "محتاج طرق التعبير"}
    allowed = [m for m in ms if m in ("كتابة", "رسم", "صوت", "فيديو", "إشارة")]
    if not allowed:
        return {"ok": False, "verdict": "مفيش طريقة تعبير معروفة"}
    return {"ok": True, "modes": allowed,
            "verdict": f"{len(allowed)} طريقة تعبير متاحة"}


def excellence_gate(evidence) -> dict:
    """٦٠٠: بوابة التفوق الشامل — التفوق بدليل في أكتر من مجال."""
    if not isinstance(evidence, dict) or not evidence:
        return {"ok": False, "verdict": "محتاج أدلة التفوق"}
    areas = [k for k, v in evidence.items() if _w(v)]
    missing = [k for k in ("دراسي", "مهاري") if k not in evidence]
    passed = len(areas) >= 2 and not missing
    return {"ok": True, "areas": areas, "missing": missing, "passed": passed,
            "rule": "التفوق بدليل مش بانطباع",
            "verdict": ("بوابة التفوق مفتوحة" if passed
                        else "ناقص دليل: " + "، ".join(missing or ["مجال تاني"]))}

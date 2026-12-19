"""سلوكيات دراسة أساسية (gemini batch 03 medium): تحليل الوحدات، بنك أسئلة للمدرس، المعطيات
أولًا، عناوين الأقسام، مراجعة التفسير والحديث بسبب النزول، رد بأمر واحد، إعلان الحدود، خطوة
تالية واحدة، شفافية المجانية والحدود، شفافية البحث الحي، خلاصة كل ٥ أسئلة، إبراز الصواب أولًا،
سبب اختيار التمرين، سؤال المعطى الناقص، وتشجيع مختصر.

بنود: ٣٠١، ٣٠٧، ٣١٥، ٣٢٦، ٣٥٨، ٣٨٨، ٣٩٠، ٣٩٢، ٣٩٨، ٤١٠، ٤٢٢، ٤٢٥، ٤٢٩، ٤٣٧، ٤٤٥.
"""
from __future__ import annotations

import re

UNITS = {"السرعة": "م/ث", "التسارع": "م/ث²", "القوة": "نيوتن", "الطاقة": "جول",
         "القدرة": "واط", "الشغل": "جول", "الضغط": "باسكال", "الكثافة": "كجم/م³",
         "الشحنة": "كولوم", "التردد": "هرتز"}


def _w(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def dimensional_analysis(quantity: str) -> dict:
    """٣٠١: تحليل الوحدات والأبعاد — وحدة الكمية من جدول معلن، وبره الجدول «مش متأكد»."""
    q = _w(quantity)
    if not q:
        return {"ok": False, "verdict": "محتاج اسم الكمية"}
    if q not in UNITS:
        return {"ok": True, "known": False,
                "verdict": "الكمية بره الجدول — محتاج وحدة من الكتاب مش تخمين"}
    return {"ok": True, "known": True, "quantity": q, "unit": UNITS[q],
            "verdict": f"{q} وحدتها {UNITS[q]}"}


def question_bank(questions) -> dict:
    """٣٠٧: بنك أسئلة للمدرس — كل سؤال بمادته ومستواه ومرجعه."""
    rows, bad = [], []
    for q in questions or []:
        if not isinstance(q, dict):
            continue
        text = _w(q.get("text") or q.get("question"))
        subject = _w(q.get("subject"))
        if not text:
            continue
        if not subject:
            bad.append(text)
            continue
        rows.append({"text": text, "subject": subject,
                     "level": _w(q.get("level")) or "غير محدد",
                     "source": _w(q.get("source"))})
    if not rows:
        return {"ok": False, "verdict": "محتاج أسئلة بمادتها"}
    no_source = [r["text"] for r in rows if not r["source"]]
    return {"ok": True, "questions": rows, "rejected": bad, "without_source": no_source,
            "verdict": f"{len(rows)} سؤال في البنك" +
                       (f"، و{len(no_source)} بلا مرجع" if no_source else "")}


def given_first(problem: str, givens=None, required: str = "") -> dict:
    """٣٢٦: المعطيات أولًا — قبل أي حل: المعطى والمطلوب."""
    p = _w(problem)
    if not p:
        return {"ok": False, "verdict": "محتاج نص المسألة"}
    gs = _list(givens)
    r = _w(required)
    if not gs:
        return {"ok": True, "ready": False, "missing": "المعطيات",
                "verdict": "محتاج المعطيات قبل الحل"}
    if not r:
        return {"ok": True, "ready": False, "missing": "المطلوب",
                "verdict": "محتاج المطلوب قبل الحل"}
    return {"ok": True, "ready": True, "givens": gs, "required": r,
            "verdict": f"{len(gs)} معطى والمطلوب: {r}"}


def section_headings(text: str, max_words: int = 25) -> dict:
    """٣٥٨: عناوين الأقسام — نص طويل غير مقسم يتقسم بعنوان موجز."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج النص"}
    try:
        m = int(max_words)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "حد الكلمات لازم رقم"}
    if m < 8:
        return {"ok": False, "verdict": "حد الكلمات لازم ٨ على الأقل"}
    words = t.split()
    chunks = [" ".join(words[i:i + m]) for i in range(0, len(words), m)]
    sections = [{"index": i + 1, "heading": f"مقطع {i + 1}", "text": c}
                for i, c in enumerate(chunks)]
    return {"ok": True, "sections": sections,
            "verdict": f"{len(sections)} مقطع — كل واحد محتاج عنوان موجز"}


def tafsir_review(ayah: str, cause: str = "", hadith_source: str = "") -> dict:
    """٣١٥: مراجعة التفسير والحديث — سبب النزول والمصدر لازمين قبل الحكم."""
    a = _w(ayah)
    if not a:
        return {"ok": False, "verdict": "محتاج نص الآية أو الحديث"}
    c, h = _w(cause), _w(hadith_source)
    missing = []
    if not c:
        missing.append("سبب النزول أو الورود")
    if not h:
        missing.append("مصدر الحديث")
    if missing:
        return {"ok": True, "complete": False, "missing": missing,
                "verdict": "ناقص: " + "، ".join(missing) + " — مش هفسر بلا مصدر"}
    return {"ok": True, "complete": True, "ayah": a, "cause": c, "source": h,
            "verdict": "المراجعة مكتملة بسبب النزول والمصدر"}


def single_command_answer(request: str, draft: str = "") -> dict:
    """٣٨٨: رد بأمر واحد — بلا مقدمات طويلة."""
    r = _w(request)
    if not r:
        return {"ok": False, "verdict": "محتاج الطلب"}
    d = _w(draft)
    if not d:
        return {"ok": True, "request": r, "verdict": "رد مباشر مطلوب — بلا مقدمة"}
    preamble = [p for p in ("بالتأكيد", "طبعًا", "أكيد", "دعنا", "سأقوم") if d.startswith(p)]
    return {"ok": True, "preamble": preamble, "clean": not preamble,
            "verdict": ("الرد فيه مقدمة — تشال" if preamble else "الرد مباشر")}


def boundary_declaration(confidence: float, topic: str = "") -> dict:
    """٣٩٠: إقرار الحدود — تحت العتبة يتقال «مش متأكد» صريح."""
    try:
        c = float(confidence)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "درجة الثقة لازم رقم"}
    if not 0 <= c <= 1:
        return {"ok": False, "verdict": "الثقة بين ٠ و١"}
    sure = c >= 0.7
    return {"ok": True, "sure": sure, "topic": _w(topic),
            "statement": None if sure else "مش متأكد من ده — محتاج مصدر",
            "verdict": ("واثق" if sure else "إقرار صريح بالحدود")}


def next_step_one(answer: str, step: str = "") -> dict:
    """٣٩٢: خطوة تالية واحدة — عملية وبسيطة بعد كل إجابة."""
    a = _w(answer)
    if not a:
        return {"ok": False, "verdict": "محتاج الإجابة"}
    s = _w(step)
    if not s:
        return {"ok": True, "answer": a, "next": "خطوة واحدة صغيرة",
                "verdict": "الإجابة محتاجة خطوة تالية محددة"}
    words = len(s.split())
    return {"ok": True, "next": s, "simple": words <= 12,
            "verdict": ("خطوة واحدة واضحة" if words <= 12
                        else "الخطوة طويلة — اقسمها")}


def transparency_notice(free: bool, limits=None) -> dict:
    """٣٩٨: شفافية المجانية والحدود — تتقال من غير ما الطالب يسأل."""
    ls = _list(limits)
    if not free:
        return {"ok": False, "verdict": "البروتوتايب مجاني بس — مفيش ادعاء غير كده"}
    return {"ok": True, "free": True, "limits": ls,
            "notice": "الخدمة مجانية" + (f"، والحدود: {'، '.join(ls)}" if ls else ""),
            "verdict": "إفصاح عن المجانية والحدود"}


def search_transparency(used_live: bool, reason: str = "") -> dict:
    """٤١٠: شفافية البحث الحي — متى اتبحث فعلًا ومتى لأ."""
    r = _w(reason)
    if used_live:
        return {"ok": True, "live": True,
                "notice": "الرد ده مبني على بحث حيّ دلوقتي",
                "verdict": "بحث حيّ معلن"}
    return {"ok": True, "live": False,
            "notice": "مفيش بحث حيّ في الرد ده" + (f": {r}" if r else ""),
            "verdict": "إفصاح إن مفيش بحث حيّ"}


def five_question_summary(solved: int, points=None) -> dict:
    """٤٢٢: خلاصة كل ٥ أسئلة — تجميع سريع بدل تراكم."""
    try:
        n = int(solved)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الأسئلة لازم رقم"}
    if n < 0:
        return {"ok": False, "verdict": "عدد الأسئلة مش سالب"}
    due = n >= 5 and n % 5 == 0
    ps = _list(points)
    return {"ok": True, "solved": n, "due": due, "points": ps,
            "verdict": ("وقت الخلاصة" if due else f"{n} سؤال — الخلاصة كل ٥")}


def praise_correct_first(attempt: str, correct_parts) -> dict:
    """٤٢٥: إبراز الصواب أولًا — الصح بيتقال قبل الناقص."""
    a = _w(attempt)
    cs = _list(correct_parts)
    if not a:
        return {"ok": False, "verdict": "محتاج محاولة الطالب"}
    if not cs:
        return {"ok": True, "attempt": a,
                "verdict": "محتاج أجزاء المحاولة الصحيحة قبل التصحيح"}
    return {"ok": True, "correct": cs, "order": "الصح أولًا ثم الناقص",
            "verdict": f"{len(cs)} جزء صح يتقال قبل النقد"}


def exercise_reason(chosen: str, why: str = "") -> dict:
    """٤٢٩: سبب اختيار التمرين — مفيش تمرين عشوائي."""
    c = _w(chosen)
    if not c:
        return {"ok": False, "verdict": "محتاج التمرين"}
    w = _w(why)
    if not w:
        return {"ok": True, "exercise": c,
                "verdict": "محتاج سبب اختيار التمرين"}
    return {"ok": True, "exercise": c, "why": w,
            "verdict": f"التمرين {c} بسبب: {w}"}


def missing_input_question(problem: str, missing) -> dict:
    """٤٣٧: المعطى الناقص — نسأل عنه قبل الحل مش نحل بمعطى مخترع."""
    p = _w(problem)
    ms = _list(missing)
    if not p:
        return {"ok": False, "verdict": "محتاج نص المسألة"}
    if not ms:
        return {"ok": True, "problem": p, "ask": None,
                "verdict": "المعطيات كاملة — يبدأ الحل"}
    return {"ok": True, "problem": p, "ask": "ناقص: " + "، ".join(ms),
            "rule": "مفيش حل بمعطى مخترع",
            "verdict": "سؤال الطالب عن: " + "، ".join(ms)}


def short_encouragement(done: str) -> dict:
    """٤٤٥: تشجيع مختصر — جملة واحدة بعد مهمة شاقة."""
    d = _w(done)
    if not d:
        return {"ok": False, "verdict": "محتاج المهمة اللي خلصت"}
    return {"ok": True, "message": f"خلصت {d} — ده مجهود حقيقي.",
            "words": 5,
            "verdict": "تشجيع مختصر جاهز"}

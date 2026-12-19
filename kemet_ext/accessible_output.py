"""إخراج ميسّر لقارئ الشاشة والجهاز الضعيف (gemini 11، ١٩ بندًا): إزالة الرموز الزخرفية،
تنبيه مبكر قبل الشرح الطويل، تأكيد الأرقام لفظيًا، عناوين إخبارية، بنية إجابة معلنة،
ضبط طول الجمل، أرقام الصفحات والأسئلة، تنبيهات قصيرة، تلميحات تدريجية، تقليل الإدخال
المعقد، إعادة آخر سؤال، اختصارات في الترحيب، تنظيف التفريغ من الحشو، شرح على مرحلتين،
خيارات غير متشابهة الشكل، قائمة مسموعة، رموز صوتية، الظاهر مقابل المقصود، وإشعار الانتهاء.

القاعدة: النص المسموع يتقرأ بلا رموز، والخطوة تتقال قبل ما تتنفذ.
"""
from __future__ import annotations

import re

_DECOR = ("*", "#", "★", "•", "—", "~", "|", "«»", "**")


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def strip_decorative(text: str) -> dict:
    """١٢١٥: إزالة الرموز الزخرفية المكررة قبل النطق."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "مفيش نص"}
    clean = t
    for d in _DECOR:
        clean = clean.replace(d, " ")
    clean = _w(clean)
    removed = len(t) - len(clean)
    return {"ok": True, "clean": clean, "removed": max(removed, 0),
            "verdict": f"اتشال {max(removed, 0)} رمز زخرفي قبل النطق"}


def early_notice(text_length: int, threshold: int = 400) -> dict:
    """١٢٢٩: تنبيه مبكر قبل شرح مطول."""
    try:
        n, t = int(text_length), int(threshold)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if n < 0 or t < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    long = n > t
    return {"ok": True, "long": long,
            "notice": ("ده شرح طويل، هقسمه لأجزاء — تحب أبدأ؟" if long else ""),
            "verdict": (f"شرح {n} حرف — يتقال تنبيه قبله" if long else "الشرح قصير")}


def verbal_numbers(value: str, unit: str = "") -> dict:
    """١٢٣٢: تأكيد الأرقام والكسور والنسب لفظيًا."""
    v, u = _w(value), _w(unit)
    if not v:
        return {"ok": False, "verdict": "محتاج الرقم"}
    spoken = v.replace("%", " في المية").replace("/", " على ").replace(".", " فاصلة ")
    return {"ok": True, "spoken": (spoken + (" " + u if u else "")).strip(),
            "verdict": f"الرقم منطوق: {spoken}" + (f" {u}" if u else "")}


def informative_headings(headings) -> dict:
    """١٢٣٧: عناوين فرعية إخبارية مباشرة."""
    hs = [_w(h) for h in (headings or []) if _w(h)]
    if not hs:
        return {"ok": False, "verdict": "مفيش عناوين"}
    vague = [h for h in hs if len(h.split()) < 2 or h in ("مقدمة", "خاتمة", "أخرى")]
    return {"ok": not vague, "vague": vague,
            "verdict": (f"{len(vague)} عنوان غامض — يتحول لعنوان إخباري" if vague
                        else "العناوين إخبارية مباشرة")}


def answer_structure(length: int, has_structure: bool) -> dict:
    """١٢٦٨: توضيح بنية الإجابة النموذجية قبل عرضها."""
    try:
        n = int(length)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الطول لازم رقم"}
    if n < 0:
        return {"ok": False, "verdict": "قيمة غير صالحة"}
    if n > 300 and not has_structure:
        return {"ok": False, "verdict": "إجابة طويلة ككتلة صماء — تنقسم لعناصر معلنة أولًا"}
    return {"ok": True, "length": n, "verdict": "بنية الإجابة معلنة قبل العرض"}


def sentence_length(sentence: str, limit_words: int = 20) -> dict:
    """١٢٧١: ضبط طول الجملة للقراءة السريعة."""
    s = _w(sentence)
    try:
        l = int(limit_words)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الحد لازم رقم"}
    if not s:
        return {"ok": False, "verdict": "مفيش جملة"}
    n = len(s.split())
    return {"ok": n <= l, "words": n,
            "verdict": (f"جملة {n} كلمة — طويلة، قسمها" if n > l else f"جملة {n} كلمة — واضحة")}


def page_question_labels(page: str, question: str) -> dict:
    """١٢٨١: توضيح أرقام الصفحات والأسئلة."""
    p, q = _w(page), _w(question)
    if not p and not q:
        return {"ok": False, "verdict": "محتاج رقم الصفحة أو السؤال"}
    return {"ok": True, "label": f"صفحة {p or '؟'} — سؤال {q or '؟'}",
            "verdict": "الموضع متوضّح للرجوع السريع"}


def short_alerts(text: str, limit_words: int = 12) -> dict:
    """١٢٨٢: تنبيهات قصيرة بلا جمل طويلة."""
    t = _w(text)
    try:
        l = int(limit_words)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الحد لازم رقم"}
    if not t:
        return {"ok": False, "verdict": "مفيش تنبيه"}
    n = len(t.split())
    return {"ok": n <= l, "words": n,
            "verdict": (f"تنبيه {n} كلمة — قصّره" if n > l else "تنبيه قصير")}


def progressive_hint(level: int) -> dict:
    """١٣٠٦: تلميحات تدريجية بدل الحل الكامل."""
    try:
        lv = int(level)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "مستوى التلميح لازم رقم"}
    steps = {1: "تذكير بالقاعدة بس",
             2: "أول خطوة في الحل",
             3: "خطوتين مع وقفة للطالب",
             4: "الحل الكامل بعد محاولة مسجلة"}
    if lv not in steps:
        return {"ok": False, "levels": sorted(steps), "verdict": "مستوى غير معروف"}
    return {"ok": True, "level": lv, "hint": steps[lv],
            "rule": "الحل الكامل ما يظهرش قبل محاولة",
            "verdict": f"تلميح مستوى {lv}: {steps[lv]}"}


def avoid_complex_input(symbols) -> dict:
    """١٣٠٧: تجنب إجبار الطالب على رموز معقدة."""
    ss = [_w(x) for x in (symbols or []) if _w(x)]
    if not ss:
        return {"ok": True, "simple": True, "verdict": "مفيش رموز مطلوبة"}
    hard = [s for s in ss if not s.isalnum() and len(s) > 2]
    return {"ok": not hard, "simple": not hard, "hard": hard,
            "verdict": (f"{len(hard)} رمز معقد — استبدله باختيار رقمي" if hard
                        else "الرموز المطلوبة بسيطة")}


def repeat_last(last_question: str, command: str = "أعد") -> dict:
    """١٣٠٩: إعادة آخر سؤال بأمر قصير."""
    q = _w(last_question)
    if not q:
        return {"ok": False, "verdict": "مفيش سؤال سابق"}
    return {"ok": True, "command": _w(command), "question": q,
            "verdict": f"«{_w(command)}» بترجّع آخر سؤال"}


def welcome_shortcuts(commands) -> dict:
    """١٣١١: اختصارات المراجعة في رسالة ترحيب موجزة."""
    cs = [_w(c) for c in (commands or []) if _w(c)]
    if not cs:
        return {"ok": False, "verdict": "مفيش اختصارات"}
    if len(cs) > 5:
        return {"ok": False, "count": len(cs), "verdict": "اختصارات كتير في الترحيب — ٥ بحد أقصى"}
    return {"ok": True, "welcome": "أوامر سريعة: " + "، ".join(cs),
            "verdict": f"{len(cs)} اختصار في رسالة واحدة"}


def clean_transcript(text: str, fillers=("يعني", "أه", "امم", "كده")) -> dict:
    """١٣١٦: تنظيف التفريغ الصوتي من الحشو والتكرار."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "مفيش تفريغ"}
    out = t
    for f in fillers:
        out = re.sub(r"(?<![\u0621-\u064a])" + re.escape(f) + r"(?![\u0621-\u064a])", "", out)
    out = _w(re.sub(r"\s+", " ", out))
    words = out.split()
    dedup = []
    for w_ in words:
        if not dedup or dedup[-1] != w_:
            dedup.append(w_)
    clean = " ".join(dedup)
    return {"ok": True, "clean": clean, "removed_words": len(t.split()) - len(dedup),
            "verdict": f"اتشال {len(t.split()) - len(dedup)} كلمة حشو/تكرار"}


def two_stage_explanation(problem: str, stages) -> dict:
    """١٣٣٤: شرح المسائل المعقدة على مرحلتين."""
    p = _w(problem)
    st = [_w(s) for s in (stages or []) if _w(s)]
    if not p:
        return {"ok": False, "verdict": "محتاج المسألة"}
    if len(st) < 2:
        return {"ok": False, "stages": st,
                "verdict": "المسألة معروضة دفعة واحدة — قسمها لمرحلتين على الأقل"}
    return {"ok": True, "stages": st, "verdict": f"شرح على {len(st)} مراحل"}


def confusable_options(options) -> dict:
    """١٣٣٥: تجنب الكلمات المتداخلة الشكل في الخيارات."""
    opts = [_w(o) for o in (options or []) if _w(o)]
    if len(opts) < 2:
        return {"ok": False, "verdict": "محتاج خيارين على الأقل"}
    close = []
    for i, a in enumerate(opts):
        for b in opts[i + 1:]:
            if a[:3] == b[:3] and a != b:
                close.append([a, b])
    return {"ok": not close, "close": close,
            "verdict": (f"{len(close)} زوج خيارات متشابه الشكل — يغيّر" if close
                        else "الخيارات متمايزة بصريًا")}


def list_to_speech(items) -> dict:
    """١٣٥٣: تحويل القوائم لصيغة مسموعة سلسة."""
    its = [_w(x) for x in (items or []) if _w(x)]
    if not its:
        return {"ok": False, "verdict": "مفيش عناصر"}
    spoken = "؛ ".join(f"أولًا {its[0]}" if i == 0 else f"ثانيًا {x}" if i == 1 else f"وبعدها {x}"
                       for i, x in enumerate(its)) if len(its) <= 3 else "؛ ".join(its)
    return {"ok": True, "spoken": spoken, "count": len(its),
            "verdict": f"{len(its)} عنصر بصيغة مسموعة"}


def audio_symbols(text: str) -> dict:
    """١٣٥٥: رموز غامضة في النصوص المسموعة."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "مفيش نص"}
    found = [c for c in ("&", "/", "\\", "@", "^", "<", ">") if c in t]
    return {"ok": not found, "found": found,
            "verdict": (f"رموز مش مفهومة صوتيًا: {'، '.join(found)} — تتقال بالكلام" if found
                        else "مفيش رموز غامضة")}


def apparent_vs_intended(text: str, intended: str = "") -> dict:
    """١٣٥٦: الفرق بين المعنى الظاهر والمقصود."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج النص"}
    i = _w(intended)
    if not i:
        return {"ok": False, "verdict": "محتاج المعنى المقصود — الظاهر لوحده مضلل"}
    return {"ok": True, "apparent": t, "intended": i,
            "verdict": f"المقصود: {i} (والظاهر: {t})"}


def completion_notice(done: bool, parts: int = 1) -> dict:
    """١٣٥٨: إشعار واضح عند انتهاء التفريغ أو التحويل."""
    try:
        n = int(parts)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الأجزاء لازم رقم"}
    if n < 1:
        return {"ok": False, "verdict": "قيمة غير صالحة"}
    if not done:
        return {"ok": True, "notice": f"خلصت {n - 1} من {n} — فاضل جزء",
                "verdict": "إشعار تقدّم"}
    return {"ok": True, "notice": f"خلص كل التفريغ ({n} أجزاء)",
            "verdict": "إشعار انتهاء واضح"}

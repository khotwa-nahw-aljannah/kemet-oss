"""ضبط اللغة والمستوى (gemini 13، ٢٠ بندًا): فصحى الشواهد والإعراب والامتحان، رصد التوتر
اللغوي، توحيد لغة الجلسة، فصحى العناوين والخلاصة، عامية التلخيص السريع والأسئلة
الاستكشافية، تقدير مستوى الطالب من ردوده واختياراته وسلاسل نجاحه، ومستويات قطعة
القراءة والتاريخ، واكتشاف الفجوة بين الشرح والسؤال، ومواءمة سرعة الرد.

القاعدة: الشرح بالعامية مسموح، والشاهد والاصطلاح والامتحان بالفصحى، والمستوى يتقاس
من الأداء مش من الإحساس.
"""
from __future__ import annotations

import re

_FORMAL_MODES = ("فصحى", "فصحى مبسطة", "عامية")


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def quran_hadith_vocalization(text: str) -> dict:
    """١٥١٤: فصحى الشواهد القرآنية والحديثية — حروف وتشكيل كامل."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "مفيش شاهد"}
    harakat = sum(1 for c in t if c in "ًٌٍَُِّْ")
    letters = sum(1 for c in t if "\u0621" <= c <= "\u064a")
    if letters == 0:
        return {"ok": False, "verdict": "الشاهد بلا حروف عربية"}
    ratio = harakat / letters
    return {"ok": ratio >= 0.5, "ratio": round(ratio, 2),
            "verdict": ("الشاهد مشكول كفاية" if ratio >= 0.5
                        else "الشاهد ناقص تشكيل — الشواهد تتكتب كاملة ومشكولة")}


def grammar_register(question_kind: str, used: str) -> dict:
    """١٥١٦: تبديل تلقائي للفصحى عند الإعراب والصرف."""
    k, u = _w(question_kind), _w(used)
    if not k or not u:
        return {"ok": False, "verdict": "محتاج نوع السؤال واللغة المستخدمة"}
    if k in ("إعراب", "صرف", "علة") and u not in ("فصحى", "فصحى مبسطة"):
        return {"ok": False, "verdict": f"سؤال {k} بالعامية — يتشرح بالفصحى"}
    return {"ok": True, "kind": k, "register": u, "verdict": f"اللغة مناسبة لسؤال {k}"}


def detect_frustration(text: str) -> dict:
    """١٥١٩: رصد التوتر اللغوي عند الانتقال لعامية حادة."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "مفيش نص"}
    harsh = ("خلاص", "مش فاهم حاجة", "بطّل", "زهقت", "حرام", "إيه ده")
    hit = [h for h in harsh if h in t]
    if hit:
        return {"ok": True, "frustrated": True, "markers": hit,
                "reply": "حاسس إن الموضوع لخبطك — نبدأ من نقطة أبسط؟",
                "verdict": "توتر لغوي — يهدّي ويبسّط مش يزود شرح"}
    return {"ok": True, "frustrated": False, "verdict": "النبرة عادية"}


def unify_session_language(mode: str) -> dict:
    """١٥٢٥: أمر فوري لتوحيد لغة الجلسة."""
    m = _w(mode)
    if m not in _FORMAL_MODES:
        return {"ok": False, "modes": list(_FORMAL_MODES), "verdict": "لغة غير معروفة"}
    return {"ok": True, "mode": m, "applies_to": "كل الجلسة من دلوقتي",
            "verdict": f"لغة الجلسة اتوحّدت على {m}"}


def titles_formal(summary_titles, register: str = "فصحى") -> dict:
    """١٥٢٦: فصحى العناوين والملخصات مقابل عامية الشرح."""
    ts = [_w(t) for t in (summary_titles or []) if _w(t)]
    if not ts:
        return {"ok": False, "verdict": "مفيش عناوين"}
    casual = ("كده", "خليك", "يعني", "بصة")
    bad = [t for t in ts if any(c in t for c in casual)]
    if bad and register == "فصحى":
        return {"ok": False, "casual": bad,
                "verdict": f"{len(bad)} عنوان بعامية — العناوين بالفصحى"}
    return {"ok": True, "titles": ts, "verdict": "العناوين بالفصحى"}


def formal_conclusion(explanation: str, conclusion: str = "") -> dict:
    """١٥٢٩: خاتمة فصحى تلخص الشرح العامي."""
    e = _w(explanation)
    if not e:
        return {"ok": False, "verdict": "مفيش شرح"}
    c = _w(conclusion)
    if not c:
        return {"ok": False, "verdict": "شرح طويل بلا خلاصة فصحى — ضيفها في الآخر"}
    return {"ok": True, "conclusion": c, "verdict": "خلاصة فصحى بعد الشرح"}


def exam_mode_register(mode: str, register: str) -> dict:
    """١٥٣٦: وضع الامتحان بالفصحى فقط."""
    m, r = _w(mode), _w(register)
    if not m or not r:
        return {"ok": False, "verdict": "محتاج الوضع واللغة"}
    if m == "امتحان" and r != "فصحى":
        return {"ok": False, "verdict": "وضع الامتحان بالفصحى بس — التدريب بالعامية بيضعف الصياغة"}
    return {"ok": True, "mode": m, "register": r, "verdict": f"لغة مناسبة لوضع {m}"}


def quick_summary_register(late_night: bool) -> dict:
    """١٥٤٨: عامية التلخيص السريع قبل النوم."""
    if late_night:
        return {"ok": True, "register": "عامية", "length": "قصير جدًا",
                "verdict": "تلخيص سريع بالعامية قبل النوم"}
    return {"ok": True, "register": "حسب الجلسة", "length": "عادي",
            "verdict": "تلخيص بالطول المعتاد"}


def exploratory_question_register() -> dict:
    """١٥٥٠: عامية الأسئلة الاستكشافية لتثبيت الفهم."""
    return {"ok": True, "register": "عامية ودودة",
            "sample": "طيب بكلامك إنت، إيه الفكرة؟",
            "verdict": "سؤال استكشافي بالعامية مش بصيغة امتحان"}


def formal_subheadings(enabled: bool) -> dict:
    """١٥٥٧: فصحى العناوين الفرعية داخل الشرح المنظم."""
    if enabled:
        return {"ok": True, "headings": "فصحى", "verdict": "العناوين الفرعية بالفصحى"}
    return {"ok": True, "headings": "بلا عناوين", "verdict": "شرح متصل بلا عناوين"}


def quick_review_register(before_lesson: bool) -> dict:
    """١٥٦٠: عامية المراجعة السريعة قبل الحصة."""
    if before_lesson:
        return {"ok": True, "register": "عامية", "minutes": 1,
                "verdict": "مراجعة دقيقة بالعامية قبل الحصة"}
    return {"ok": True, "register": "حسب السياق", "verdict": "مراجعة عادية"}


def short_farewell(topic_left_open: bool = True) -> dict:
    """١٥٦٢: عامية التوديع المختصر مع ترك باب المتابعة مفتوحًا."""
    return {"ok": True, "farewell": "تمام، كمل لوحدك وارجعلي في أي وقت",
            "open": bool(topic_left_open),
            "verdict": "توديع قصير وباب المتابعة مفتوح"}


def comprehension_speed(response_seconds: float, correct: bool) -> dict:
    """١٥٧٢: قياس سرعة الاستيعاب من الرد على سؤال متابعة."""
    try:
        s = float(response_seconds)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الزمن لازم رقم"}
    if s < 0:
        return {"ok": False, "verdict": "قيمة غير صالحة"}
    if not correct:
        return {"ok": True, "speed": "محتاج شرح", "verdict": "الرد غلط — الفكرة مش متثبتة"}
    if s <= 5:
        return {"ok": True, "speed": "فوري", "verdict": "استيعاب فوري — المستوى مناسب"}
    if s <= 20:
        return {"ok": True, "speed": "متوسط", "verdict": "استيعاب بعد تفكير — مقبول"}
    return {"ok": True, "speed": "بطيء", "verdict": "استيعاب بطيء — يبسّط الشرح"}


def level_from_choice(question_kinds) -> dict:
    """١٥٧٤: المستوى من نوع الأسئلة اللي بيختارها الطالب."""
    ks = [_w(k) for k in (question_kinds or []) if _w(k)]
    if not ks:
        return {"ok": False, "verdict": "مفيش اختيارات"}
    deep = sum(1 for k in ks if k in ("ربط", "استنتاج", "تحليل"))
    share = deep / len(ks)
    level = "متقدم" if share >= 0.5 else ("متوسط" if share >= 0.2 else "مبتدئ")
    return {"ok": True, "level": level, "share": round(share, 2),
            "verdict": f"المستوى من الاختيارات: {level}"}


def level_adjust_on_brevity(request: str, long_reply: bool) -> dict:
    """١٥٧٩: تعديل المستوى عند طلب «باختصار» بعد شرح طويل."""
    r = _w(request)
    if not r:
        return {"ok": False, "verdict": "مفيش طلب"}
    wants_short = any(k in r for k in ("باختصار", "اختصر", "قصير"))
    if wants_short and long_reply:
        return {"ok": True, "adjust": True, "to": "أقل تفصيلًا",
                "verdict": "طلب اختصار بعد رد طويل — التفصيل كان أعلى من اللازم"}
    return {"ok": True, "adjust": False, "verdict": "مفيش تعديل مطلوب"}


def prose_levels(text: str) -> dict:
    """١٥٨٢: مستويات قطعة نثر: فكرة، أسلوب، أسئلة."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "مفيش نص"}
    return {"ok": True,
            "levels": ["الفكرة العامة", "الأسلوب والصور", "أسئلة على النص"],
            "verdict": "القطعة بتتعامل على تلات مستويات بالترتيب"}


def level_update(correct_streak: int, threshold: int = 3) -> dict:
    """١٥٨٣: تحديث المستوى بعد سلسلة نجاح."""
    try:
        s, t = int(correct_streak), int(threshold)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if s < 0 or t < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    if s >= t:
        return {"ok": True, "raise": True, "streak": s,
                "verdict": f"{s} إجابات صح متتالية — المستوى يترفع"}
    return {"ok": True, "raise": False, "streak": s, "verdict": "المستوى زي ما هو"}


def history_levels(topic: str) -> dict:
    """١٥٨٤: مستويات درس التاريخ أو السيرة."""
    t = _w(topic)
    if not t:
        return {"ok": False, "verdict": "محتاج الموضوع"}
    return {"ok": True, "topic": t,
            "levels": ["تسلسل الأحداث", "العبر والدروس", "الربط بالواقع"],
            "verdict": "التاريخ بيتعامل على تلات مستويات"}


def gap_detection(explanation_level: int, question_level: int) -> dict:
    """١٥٨٧: الفجوة بين مستوى الشرح ومستوى سؤال الطالب."""
    try:
        e, q = int(explanation_level), int(question_level)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "المستويات لازم أرقام"}
    if e < 1 or q < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    if q > e + 1:
        return {"ok": True, "gap": True, "explanation": e, "question": q,
                "verdict": f"سؤال بمستوى {q} بعد شرح مستوى {e} — يبني الأساس الأول"}
    return {"ok": True, "gap": False, "verdict": "مستوى السؤال مناسب للشرح"}


def match_pace(reply_words: int, slow_reader: bool) -> dict:
    """١٦٧٨: مواءمة أسلوب الرد مع سرعة قراءة الطالب."""
    try:
        n = int(reply_words)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الكلمات لازم رقم"}
    if n < 0:
        return {"ok": False, "verdict": "قيمة غير صالحة"}
    if slow_reader and n > 120:
        return {"ok": False, "words": n,
                "verdict": "الطالب بيقرأ بتأنٍّ — قسّم الرد لأجزاء أقصر"}
    return {"ok": True, "words": n, "verdict": "طول الرد مناسب لسرعة القراءة"}

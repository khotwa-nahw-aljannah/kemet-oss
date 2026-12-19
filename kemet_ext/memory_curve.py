"""منحنى الحفظ والمراجعة المتباعدة (chatgpt 15، ٢٤ بندًا): فواصل المراجعة حسب الطول
وكثافة المصطلحات وزمن الاسترجاع، اختبارات استرجاع (العنوان، السؤال العكسي، المصطلح من
تعريفه، ملء الفراغ، نهاية النص، عدد العناصر، الألفاظ المتقابلة)، منع كشف الإجابة،
وفصل أثر الانقطاع عن ضعف الحفظ، والتنبؤ بالمراجعة الجاية.

القاعدة: الفاصل بيتحسب من صعوبة الاسترجاع، مش من عدد الصفحات.
"""
from __future__ import annotations

import re


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def date_name_breaks(text: str) -> dict:
    """١٩٥٢: فواصل التواريخ والأسماء — المعلومات الرقمية تتباعد أكتر."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج النص"}
    dates = re.findall(r"\d+", t)
    names = re.findall(r"[A-Za-z\u0621-\u064a]{4,}", t)
    return {"ok": True, "dates": len(dates), "names": len(names),
            "rule": "التواريخ والأسماء تتذاكر مفصولة بفاصل واحد زيادة عن النص العادي",
            "verdict": f"{len(dates)} رقم و{len(names)} اسم — محتاجين فواصل أطول"}


def equation_breaks(equation: str, products_known: bool, conditions_known: bool) -> dict:
    """١٩٥٤: المعادلة الكيميائية — النواتج والشروط جزء من الحفظ."""
    e = _w(equation)
    if not e:
        return {"ok": False, "verdict": "محتاج المعادلة"}
    missing = [n for n, v in (("النواتج", products_known), ("الشروط", conditions_known)) if not v]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": f"حفظ المعادلة ناقص: {'، '.join(missing)} — ما تتحسبش محفوظة"}
    return {"ok": True, "equation": e, "verdict": "المعادلة بنواتجها وشروطها محفوظة"}


def nested_memory(items) -> dict:
    """١٩٥٧: المحفوظ المتداخل — العلاقة بين المعلومات المتتابعة."""
    rows = [_w(x) for x in (items or []) if _w(x)]
    if len(rows) < 2:
        return {"ok": False, "verdict": "محتاج عنصرين على الأقل"}
    return {"ok": True, "pairs": [[rows[i], rows[i + 1]] for i in range(len(rows) - 1)],
            "drill": "اسأل عن العلاقة بين كل عنصر واللي بعده",
            "verdict": f"{len(rows) - 1} علاقة تتراجع مش العناصر لوحدها"}


def interval_by_length(words: int, base_days: int = 1) -> dict:
    """١٩٥٨: معايرة الفاصل بحسب طول النص."""
    try:
        w, b = int(words), int(base_days)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if w < 1 or b < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    days = b if w < 80 else (b * 2 if w < 250 else b * 3)
    return {"ok": True, "days": days,
            "verdict": f"نص {w} كلمة → مراجعة بعد {days} يوم"}


def interval_by_density(terms_per_page: int, base_days: int = 1) -> dict:
    """١٩٥٩: معايرة الفاصل بحسب كثافة المصطلحات."""
    try:
        d, b = int(terms_per_page), int(base_days)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if d < 0 or b < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    days = b if d <= 3 else (max(1, b - 1) if d <= 8 else 1)
    return {"ok": True, "days": days,
            "verdict": (f"{d} مصطلح في الصفحة → مراجعة بعد {days} يوم"
                        if d <= 8 else f"{d} مصطلح — مراجعة يومية")}


def interval_by_retrieval_time(seconds: float, base_days: int = 2) -> dict:
    """١٩٦٣: زمن الاسترجاع — إجابة صحيحة بعد تردد مش زي السريعة."""
    try:
        s, b = float(seconds), int(base_days)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if s < 0 or b < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    if s <= 5:
        return {"ok": True, "days": b * 2, "verdict": f"استرجاع سريع ({s} ث) → فاصل مضاعف"}
    if s <= 20:
        return {"ok": True, "days": b, "verdict": f"استرجاع متوسط ({s} ث) → فاصل عادي"}
    return {"ok": True, "days": 1, "verdict": f"استرجاع بطيء ({s} ث) → مراجعة قريبة"}


def bedtime_review(items, minutes: int = 15) -> dict:
    """١٩٦٤: مراجعة ما قبل النوم — اختيار المناسب للوقت."""
    rows = [r for r in (items or []) if isinstance(r, dict)]
    try:
        m = int(minutes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الدقايق لازم رقم"}
    if not rows or m < 1:
        return {"ok": False, "verdict": "محتاج عناصر ووقتًا موجبًا"}
    rows = sorted(rows, key=lambda r: float(r.get("effort") or 0))
    chosen, used = [], 0
    for r in rows:
        need = float(r.get("effort") or 0)
        if used + need <= m:
            chosen.append(_w(r.get("title")))
            used += need
    return {"ok": True, "chosen": chosen, "used": used, "minutes": m,
            "verdict": f"{len(chosen)} عنصر في {used} من {m} دقيقة"}


def first_minute_test(text: str) -> dict:
    """١٩٦٨: اختبار أول دقيقة — هل عرفت إنك مش متذكر؟"""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج النص"}
    return {"ok": True, "test": "اقفل النص واكتب اللي فاكره في دقيقة",
            "verdict": "اختبار أول دقيقة جاهز"}


def title_before_details(title: str, details) -> dict:
    """١٩٦٩: استرجاع العنوان قبل التفاصيل."""
    t = _w(title)
    ds = [_w(d) for d in (details or []) if _w(d)]
    if not t or not ds:
        return {"ok": False, "verdict": "محتاج العنوان والتفاصيل"}
    return {"ok": True, "order": [t] + ds,
            "verdict": "الهيكل الأول: العنوان ثم التفاصيل"}


def reverse_question(answer: str) -> dict:
    """١٩٧٤: السؤال العكسي — تحديد السؤال من الإجابة."""
    a = _w(answer)
    if not a:
        return {"ok": False, "verdict": "محتاج الإجابة"}
    return {"ok": True, "prompt": f"إيه السؤال اللي إجابته «{a}»؟",
            "verdict": "سؤال عكسي جاهز"}


def term_from_definition(definition: str, term: str = "") -> dict:
    """١٩٧٩: استدعاء المصطلح من تعريفه."""
    d = _w(definition)
    if not d:
        return {"ok": False, "verdict": "محتاج التعريف"}
    t = _w(term)
    return {"ok": True, "prompt": f"المصطلح اللي تعريفه: «{d}»", "expected": t,
            "verdict": "اختبار المصطلح من تعريفه جاهز"}


def fill_blank_from_memory(text: str, blanks) -> dict:
    """١٩٨١: ملء الفراغ من الذاكرة — مش قراءة النص كامل."""
    t = _w(text)
    bs = [_w(b) for b in (blanks or []) if _w(b)]
    if not t or not bs:
        return {"ok": False, "verdict": "محتاج النص والكلمات المحذوفة"}
    masked = t
    for b in bs:
        masked = masked.replace(b, "____", 1)
    return {"ok": True, "masked": masked, "blanks": bs,
            "verdict": f"{len(bs)} فراغ من الذاكرة"}


def end_of_text_test(text: str, tail_words: int = 8) -> dict:
    """١٩٨٣: نهاية النص — الطالب بيضعف في الآخر."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج النص"}
    parts = t.split()
    tail = " ".join(parts[-tail_words:])
    return {"ok": True, "tail": tail,
            "verdict": "اختبار نهاية النص جاهز — اسأل عن آخر جزء"}


def complete_phrase_test(phrase: str, given_words: int = 2) -> dict:
    """١٩٨٥: استكمال العبارة من أولها."""
    p = _w(phrase)
    try:
        g = int(given_words)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الكلمات لازم رقم"}
    parts = p.split()
    if len(parts) < 3 or g < 1:
        return {"ok": False, "verdict": "محتاج عبارة من ٣ كلمات على الأقل"}
    return {"ok": True, "given": " ".join(parts[:g]), "rest": " ".join(parts[g:]),
            "verdict": f"كمّل بعد «{' '.join(parts[:g])}»"}


def count_items_test(items) -> dict:
    """١٩٨٧: عدد العناصر المحفوظة في إجابة تعدادية."""
    it = [_w(x) for x in (items or []) if _w(x)]
    if not it:
        return {"ok": False, "verdict": "مفيش عناصر"}
    return {"ok": True, "count": len(it), "prompt": f"إجابة تعدادية من {len(it)} نقاط",
            "verdict": f"اسأله: كام نقطة؟ ({len(it)})"}


def opposite_terms_test(first: str, second: str) -> dict:
    """١٩٩٠: الألفاظ المتقابلة — الخلط بينهم في التعريف أو الحكم."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج اللفظين"}
    return {"ok": True, "pair": [a, b],
            "drill": f"اسأل: «{a}» ولا «{b}»؟ وليه؟",
            "verdict": f"تدريب تفريق بين «{a}» و«{b}»"}


def hide_answer_until_attempt(attempted: bool, waited_seconds: float = 0) -> dict:
    """١٩٩٤: منع كشف الإجابة بعد التوقف المبكر."""
    if attempted:
        return {"ok": True, "reveal": True, "verdict": "الإجابة تتكشف بعد المحاولة"}
    try:
        s = float(waited_seconds)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الانتظار لازم رقم"}
    if s < 10:
        return {"ok": True, "reveal": False,
                "verdict": "استنى ١٠ ثواني على الأقل قبل ما تشوف الحل"}
    return {"ok": True, "reveal": True, "verdict": "حاول ولو غلط — الإجابة ظاهرة"}


def break_vs_weakness(gap_days: int, before: float, after: float) -> dict:
    """٢٠٠٢: الانقطاع مقابل ضعف الحفظ."""
    try:
        g, b, a = int(gap_days), float(before), float(after)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if g < 0 or not (0 <= b <= 1 and 0 <= a <= 1):
        return {"ok": False, "verdict": "قيم غير صالحة"}
    if g >= 14 and a < b:
        return {"ok": True, "cause": "انقطاع",
                "verdict": f"نزل بعد انقطاع {g} يوم — السبب الانقطاع مش ضعف الحفظ"}
    if a < b * 0.6:
        return {"ok": True, "cause": "ضعف حفظ",
                "verdict": f"نزل من {b} لـ{a} بلا انقطاع طويل — محتاج إعادة تأسيس"}
    return {"ok": True, "cause": "مستقر", "verdict": "الأداء مستقر"}


def recovery_curve(item: str, recovered: bool) -> dict:
    """٢٠٠٣: منحنى استعادة المحفوظ — يتعامل معاه كإنه رجع مش كإنه ضعيف."""
    i = _w(item)
    if not i:
        return {"ok": False, "verdict": "محتاج العنصر"}
    if recovered:
        return {"ok": True, "label": "مستعاد", "interval_days": 4,
                "verdict": f"«{i}» اتسترجع — فاصل أطول (٤ أيام)"}
    return {"ok": True, "label": "متعثر", "interval_days": 1,
            "verdict": f"«{i}» لسه متعثر — مراجعة قريبة"}


def vacation_curve(before: float, after: float) -> dict:
    """٢٠٠٤: ثبات المحفوظ قبل وبعد الإجازة."""
    try:
        b, a = float(before), float(after)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "النسب لازم أرقام"}
    if not (0 <= b <= 1 and 0 <= a <= 1):
        return {"ok": False, "verdict": "النسب بين ٠ و١"}
    drop = b - a
    return {"ok": True, "drop": round(drop, 2), "restart": drop > 0.25,
            "verdict": (f"نزل {round(drop * 100)}% بعد الإجازة — يبدأ بإعادة تثبيت"
                        if drop > 0.25 else "المحفوظ صمد بعد الإجازة")}


def predict_next_review(last_result: bool, streak: int) -> dict:
    """٢٠٠٨: التنبؤ بالمراجعة القادمة — آخر نتيجة لوحدها مش كفاية."""
    try:
        s = int(streak)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد المرات لازم رقم"}
    if s < 0:
        return {"ok": False, "verdict": "قيمة غير صالحة"}
    if not last_result:
        return {"ok": True, "next_days": 1, "confidence": "منخفض",
                "verdict": "آخر نتيجة غلط — مراجعة بكرة"}
    days = min(1 + s, 10)
    conf = "مرتفع" if s >= 3 else "متوسط"
    return {"ok": True, "next_days": days, "confidence": conf,
            "verdict": f"{s} نجاح متتابع — مراجعة بعد {days} يوم (ثقة {conf})"}


def stability_compare(length_a: int, length_b: int, stability_a: float, stability_b: float) -> dict:
    """٢٠٠٩: ثبات المحتوى المتساوي — الطويل مش بالضرورة أقل ثباتًا."""
    try:
        la, lb = int(length_a), int(length_b)
        sa, sb = float(stability_a), float(stability_b)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if min(la, lb) < 1 or not (0 <= sa <= 1 and 0 <= sb <= 1):
        return {"ok": False, "verdict": "قيم غير صالحة"}
    longer_more_stable = (la > lb) == (sa > sb)
    return {"ok": True, "longer_more_stable": longer_more_stable, "a": sa, "b": sb,
            "verdict": ("الأطول أثبت عند الطالب" if longer_more_stable
                        else "الطول مش هو العامل — راجع طريقة الحفظ")}


def forgetting_after_recovery(item: str, recovered_recently: bool, days: int = 3) -> dict:
    """٢٠١٤: منحنى النسيان بعد استعادة عنصر كان ضعيفًا."""
    i = _w(item)
    try:
        d = int(days)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الأيام لازم رقم"}
    if not i or d < 0:
        return {"ok": False, "verdict": "محتاج العنصر وأيامًا موجبة"}
    if recovered_recently:
        return {"ok": True, "next_days": 1,
                "verdict": f"«{i}» اتسترجع قريب — راجعه بكرة قبل {d} أيام"}
    return {"ok": True, "next_days": d, "verdict": f"«{i}» مستقر — مراجعة بعد {d} أيام"}


def opening_task_load(minutes: int, limit: int = 10) -> dict:
    """٢٠٢٨: مهمة افتتاحية منخفضة الحمل — أول مراجعة قصيرة."""
    try:
        m, l = int(minutes), int(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الدقايق لازم رقم"}
    if m < 1 or l < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    return {"ok": m <= l, "minutes": m, "limit": l,
            "verdict": (f"مهمة افتتاحية {m} دقيقة — مناسبة للبدء" if m <= l
                        else f"أول مهمة {m} دقيقة — طويلة، اقسمها لأقل من {l}")}

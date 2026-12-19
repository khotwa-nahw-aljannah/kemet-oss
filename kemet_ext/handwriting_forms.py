"""أشكال الكتابة اليدوية (chatgpt 18، ١٧ بندًا): حجم الحروف، ثبات خط الأساس، اتصال الحروف،
تناسب الامتدادات، تداخل الكلمات، انتظام الارتفاعات والسطور، وضوح الحركات، أشكال الحروف
في نهاية ووسط الكلمة، انتظام شكل الكلمة، بدايات الكلمات، محاذاة الفقرات، وضوح التصحيح،
توزيع النص، الكتابة في مساحة محدودة، وسجل تطور المقروئية.

مكمّل لـ`handwriting_drill` و`handwriting_clarity` (الحروف المتشابهة، الترقيم، السرعة).
"""
from __future__ import annotations

import re


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def _num(v, name: str, lo: float = 0.0, hi: float = 1.0):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None, {"ok": False, "verdict": f"{name} لازم رقم"}
    if not lo <= f <= hi:
        return None, {"ok": False, "verdict": f"{name} بين {lo} و{hi}"}
    return f, None


def letter_size(sizes, tolerance: float = 0.3) -> dict:
    """٢٤٧٧: تغيّر حجم الحروف داخل السطر."""
    vals = []
    for s in (sizes or []):
        try:
            vals.append(float(s))
        except (TypeError, ValueError):
            return {"ok": False, "verdict": "الأحجام لازم أرقام"}
    if len(vals) < 2:
        return {"ok": False, "verdict": "محتاج قياسين على الأقل"}
    if min(vals) <= 0:
        return {"ok": False, "verdict": "الحجم لازم موجب"}
    spread = (max(vals) - min(vals)) / (sum(vals) / len(vals))
    return {"ok": spread <= tolerance, "spread": round(spread, 2),
            "verdict": (f"الحجم بيتغير {round(spread * 100)}% في السطر — ثبّته"
                        if spread > tolerance else "حجم الحروف ثابت")}


def baseline_stability(deviations, limit: float = 1.5) -> dict:
    """٢٤٧٨: ثبات خط الأساس — الكلمات بتصعد وتهبط."""
    try:
        ds = [abs(float(d)) for d in (deviations or [])]
        l = float(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الانحرافات لازم أرقام"}
    if not ds:
        return {"ok": False, "verdict": "مفيش قياسات"}
    worst = max(ds)
    return {"ok": worst <= l, "worst": worst,
            "verdict": (f"أقصى انحراف {worst} مم عن السطر — ثبّت اليد"
                        if worst > l else "خط الأساس ثابت")}


def letter_connection(connected: int, total: int, limit: float = 0.9) -> dict:
    """٢٤٨١: اتصال الحروف — حروف منفصلة تربك قراءة الكلمة."""
    try:
        c, t = int(connected), int(total)
        l = float(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if t < 1 or c < 0 or c > t:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    share = c / t
    return {"ok": share >= l, "share": round(share, 2),
            "verdict": (f"{round(share * 100)}% من الحروف متصلة — في حروف منفصلة تربك الكلمة"
                        if share < l else f"{round(share * 100)}% اتصال سليم")}


def extension_balance(lengths, tolerance: float = 0.4) -> dict:
    """٢٤٨٢: تناسب امتدادات الحروف."""
    vals = []
    for x in (lengths or []):
        try:
            vals.append(float(x))
        except (TypeError, ValueError):
            return {"ok": False, "verdict": "الأطوال لازم أرقام"}
    if len(vals) < 2 or min(vals) <= 0:
        return {"ok": False, "verdict": "محتاج قياسين موجبين"}
    ratio = max(vals) / min(vals)
    return {"ok": ratio <= 1 + tolerance, "ratio": round(ratio, 2),
            "verdict": (f"أطول امتداد {round(ratio, 1)}× الأقصر — مش متوازن"
                        if ratio > 1 + tolerance else "الامتدادات متناسبة")}


def word_overlap(gaps, min_gap: float = 2.0) -> dict:
    """٢٤٨٣: تداخل الكلمات بسبب ضيق المسافات."""
    try:
        gs = [float(g) for g in (gaps or [])]
        m = float(min_gap)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "المسافات لازم أرقام"}
    if not gs:
        return {"ok": False, "verdict": "مفيش مسافات مقيسة"}
    tight = [g for g in gs if g < m]
    return {"ok": not tight, "tight": len(tight),
            "verdict": (f"{len(tight)} مسافة أقل من {m} مم — الكلمات هتتداخل"
                        if tight else "المسافات بين الكلمات كافية")}


def height_consistency(heights, tolerance: float = 0.25) -> dict:
    """٢٤٨٤: انتظام ارتفاعات الحروف."""
    vals = []
    for h in (heights or []):
        try:
            vals.append(float(h))
        except (TypeError, ValueError):
            return {"ok": False, "verdict": "الارتفاعات لازم أرقام"}
    if len(vals) < 2 or min(vals) <= 0:
        return {"ok": False, "verdict": "محتاج قياسين موجبين"}
    spread = (max(vals) - min(vals)) / (sum(vals) / len(vals))
    return {"ok": spread <= tolerance, "spread": round(spread, 2),
            "verdict": (f"فرق الارتفاع {round(spread * 100)}% — مش منتظم"
                        if spread > tolerance else "ارتفاعات الحروف منتظمة")}


def line_spacing(spacings, min_gap: float = 4.0) -> dict:
    """٢٤٨٦: انتظام المسافة بين السطور."""
    try:
        ss = [float(s) for s in (spacings or [])]
        m = float(min_gap)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "المسافات لازم أرقام"}
    if not ss:
        return {"ok": False, "verdict": "مفيش مسافات مقيسة"}
    tight = [s for s in ss if s < m]
    spread = (max(ss) - min(ss)) if ss else 0
    ok = not tight and spread <= 2
    return {"ok": ok, "tight": len(tight), "spread": spread,
            "verdict": ("المسافات بين السطور غير منتظمة أو ضيقة" if not ok
                        else "المسافات بين السطور منتظمة")}


def diacritics_clarity(ambiguous: int, total: int, limit: float = 0.1) -> dict:
    """٢٤٨٧: وضوح الحركات — تشكيل غير واضح يلتبس فيه المعنى."""
    try:
        a, t = int(ambiguous), int(total)
        l = float(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if t < 1 or a < 0 or a > t:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    share = a / t
    return {"ok": share <= l, "share": round(share, 2),
            "verdict": (f"{round(share * 100)}% من الحركات ملتبسة — تحتاج توضيح"
                        if share > l else "الحركات واضحة")}


def word_end_letters(clear: int, total: int, limit: float = 0.85) -> dict:
    """٢٤٩٠: تمييز الحروف في نهاية الكلمة."""
    try:
        c, t = int(clear), int(total)
        l = float(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if t < 1 or c < 0 or c > t:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    share = c / t
    return {"ok": share >= l, "share": round(share, 2),
            "verdict": (f"{round(share * 100)}% من الحروف النهائية واضحة"
                        if share >= l else "أشكال الحروف النهائية ضعيفة — تتدرب عليها")}


def word_middle_letters(clear: int, total: int, limit: float = 0.85) -> dict:
    """٢٤٩١: تمييز الحروف في وسط الكلمة."""
    try:
        c, t = int(clear), int(total)
        l = float(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if t < 1 or c < 0 or c > t:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    share = c / t
    return {"ok": share >= l, "share": round(share, 2),
            "verdict": (f"{round(share * 100)}% من الحروف المتوسطة واضحة"
                        if share >= l else "الحروف المتوسطة متشابكة — وسّع المسافة")}


def word_shape_consistency(shapes) -> dict:
    """٢٤٩٢: انتظام شكل الكلمة — نفس الحرف يتكتب بأشكال مختلفة."""
    vals = [_w(x) for x in (shapes or []) if _w(x)]
    if not vals:
        return {"ok": False, "verdict": "مفيش أشكال مسجلة"}
    unique = set(vals)
    return {"ok": len(unique) == 1, "forms": sorted(unique),
            "verdict": (f"{len(unique)} شكل لنفس الكلمة — يوحّد شكلها" if len(unique) > 1
                        else "شكل الكلمة ثابت")}


def word_starts(clear: int, total: int, limit: float = 0.85) -> dict:
    """٢٤٩٣: وضوح بدايات الكلمات."""
    try:
        c, t = int(clear), int(total)
        l = float(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if t < 1 or c < 0 or c > t:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    share = c / t
    return {"ok": share >= l, "share": round(share, 2),
            "verdict": (f"{round(share * 100)}% من بدايات الكلمات واضحة"
                        if share >= l else "بدايات الكلمات مش واضحة — ابدأ الكتابة أهدى")}


def paragraph_alignment(margins, tolerance: float = 3.0) -> dict:
    """٢٤٩٤: محاذاة الفقرات اليدوية."""
    try:
        ms = [float(m) for m in (margins or [])]
        t = float(tolerance)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الهوامش لازم أرقام"}
    if not ms:
        return {"ok": False, "verdict": "مفيش هوامش مقيسة"}
    spread = max(ms) - min(ms)
    return {"ok": spread <= t, "spread": spread,
            "verdict": (f"فرق الهامش {spread} مم بين الفقرات — يضبط المحاذاة"
                        if spread > t else "الفقرات متحاذية")}


def corrected_word(final_form: str, overwritten: bool) -> dict:
    """٢٤٩٥: وضوح الكلمات المصححة بالكتابة فوقها."""
    f = _w(final_form)
    if not f:
        return {"ok": False, "verdict": "محتاج الصيغة النهائية"}
    if overwritten:
        return {"ok": False, "verdict": f"الكلمة اتكتبت فوقها — الصيغة النهائية «{f}» مش واضحة"}
    return {"ok": True, "final": f, "verdict": "التصحيح واضح"}


def page_distribution(text_blocks: int, page_area_used: float) -> dict:
    """٢٤٩٦: توزيع النص على الصفحة."""
    try:
        n = int(text_blocks)
        u = float(page_area_used)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if n < 0 or not 0 <= u <= 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    if u < 0.4:
        return {"ok": False, "verdict": f"مساحة مستخدمة {round(u * 100)}% — الصفحة فاضية زيادة"}
    if u > 0.95:
        return {"ok": False, "verdict": f"مساحة مستخدمة {round(u * 100)}% — مكدس، سيب هوامش"}
    return {"ok": True, "used": u, "verdict": f"توزيع مناسب ({round(u * 100)}%)"}


def limited_space_handwriting(full_page_quality: float, small_box_quality: float,
                              tolerance: float = 0.2) -> dict:
    """٢٤٩٨: الكتابة داخل مساحة إجابة صغيرة."""
    a, err = _num(full_page_quality, "جودة الصفحة")
    if err:
        return err
    b, err = _num(small_box_quality, "جودة المساحة الصغيرة")
    if err:
        return err
    drop = a - b
    return {"ok": drop <= tolerance, "drop": round(drop, 2),
            "verdict": (f"الخط بيتدهور {round(drop * 100)}% في المساحة الصغيرة — تدرب على مساحات ضيقة"
                        if drop > tolerance else "الخط ثابت في المساحة الصغيرة")}


def readability_progress(entries) -> dict:
    """٢٤٩٩: سجل تطور المقروئية."""
    vals = []
    for e in (entries or []):
        if isinstance(e, dict):
            try:
                vals.append(float(e.get("score")))
            except (TypeError, ValueError):
                return {"ok": False, "verdict": "الدرجات لازم أرقام"}
    if len(vals) < 2:
        return {"ok": False, "verdict": "محتاج قياسين على الأقل"}
    first, last = vals[0], vals[-1]
    trend = "تحسن" if last > first else ("تراجع" if last < first else "ثابت")
    return {"ok": True, "trend": trend, "from": first, "to": last,
            "verdict": f"المقروئية {trend}: {first} → {last}"}

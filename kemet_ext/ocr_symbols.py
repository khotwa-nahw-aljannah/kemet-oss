"""رموز الكراسة وتعدد محاولات القراءة: الأسس الصغيرة، الجذور، علامات المقارنة، الرموز
الكيميائية، اختصارات الفقه، الآيات بخط اليد، الحديث في الملاحظات، مقارنة نسختي OCR،
القراءة بالمقاطع، إعادة المحاولة بإعدادات متعددة، المناطق غير المقروءة، قصاصة مراجعة
الكلمة، التعديل مع حفظ المصدر، الاتجاه المختلط، تغطية الصفحة، السطر المبتور، السطر
الخارجي، الصفحات المتشابهة، تصنيف نوع الصورة، وترتيب صفحات الكتاب.

بنود دفعة ١٢ chatgpt (high): ١٥٣٢–١٥٥٨.
"""
from __future__ import annotations

import re

COMPARISON_PAIRS = ((">", "<"), ("≥", "≤"), ("أكبر", "أصغر"))

FIQH_ABBREV = {"ص": "صلى الله عليه وسلم", "رض": "رضي الله عنه",
               "ج": "جائز", "ح": "حكم", "ش": "شرط", "م": "مانع"}

PAGE_TYPES = ("صفحة كتاب", "مسألة", "مخطط", "كراسة")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def detect_superscript(text: str) -> dict:
    """تمييز الأسس الصغيرة عن الأرقام العادية (البند ١٥٣٢)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    sups = re.findall(r"[\u00b2\u00b3\u00b9\u2070-\u209f]+|\^\(?-?\d+\)?", body)
    if sups:
        return {"ok": True, "found": sups,
                "verdict": f"{len(sups)} أس صغير — يتقرا كأس مش رقم عادي"}
    return {"ok": True, "found": [], "verdict": "مفيش أسس صغيرة في النص"}


def preserve_roots(text: str) -> dict:
    """حفظ الجذور الرياضية متصلة بمقدارها (البند ١٥٣٣)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    broken = re.findall(r"√\s+", body)
    if broken:
        return {"ok": False, "broken": len(broken),
                "fix": "لزّق علامة الجذر بالمقدار اللي تحتها",
                "verdict": f"{len(broken)} جذر منفصل عن مقداره"}
    return {"ok": True, "verdict": "الجذور متصلة بمقاديرها"}


def comparison_signs(text: str) -> dict:
    """تمييز علامات المقارنة (البند ١٥٣٤)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    both = [(a, b) for a, b in COMPARISON_PAIRS
            if a in body and b in body]
    if both:
        return {"ok": False, "pairs": both,
                "verdict": "النص فيه علامتين متقاربتين — تأكد من اتجاه كل واحدة"}
    found = [a for pair in COMPARISON_PAIRS for a in pair if a in body]
    return {"ok": True, "found": found, "verdict": "علامات المقارنة واضحة"}


def chemical_symbols(text: str) -> dict:
    """اكتشاف الرموز الكيميائية وأرقامها السفلية (البند ١٥٣٥)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    formulas = re.findall(r"\b[A-Z][a-z]?\d*(?:[A-Z][a-z]?\d*)+\b", body)
    subs = re.findall(r"[\u2080-\u2089]+", body)
    if not formulas and subs:
        # صيغة بأرقام سفلية زي H₂O بتتقرا كصيغة حتى لو مش بالحروف اللاتينية العادية
        formulas = re.findall(r"\b[A-Z][a-z]?[\u2080-\u2089]?[A-Z]?[a-z]?\b", body)
    if formulas:
        return {"ok": True, "formulas": formulas, "subscripts": len(subs),
                "verdict": f"{len(formulas)} صيغة كيميائية — الأرقام السفلية تتحفظ"}
    return {"ok": True, "formulas": [], "subscripts": len(subs),
            "verdict": "مفيش صيغ كيميائية"}


def fiqh_abbreviations(text: str) -> dict:
    """قراءة الرموز الفقهية المختصرة (البند ١٥٣٨)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    found, out = [], body
    for short, full in FIQH_ABBREV.items():
        pattern = r"(?:^|[\s،.:؛(])" + re.escape(short) + r"(?![\u0621-\u064a])"
        if re.search(pattern, out):
            found.append(f"{short} = {full}")
            out = re.sub(pattern, " " + full + " ", out)
    if not found:
        return {"ok": True, "text": body, "found": [], "verdict": "مفيش اختصارات فقهية"}
    return {"ok": True, "text": re.sub(r"\s{2,}", " ", out).strip(), "found": found,
            "verdict": f"{len(found)} اختصار اتفك: " + "، ".join(found)}


def quran_handwriting_check(expected: str, read: str) -> dict:
    """تمييز أخطاء قراءة أو نقل الآيات المكتوبة بخط اليد (البند ١٥٤٠)."""
    exp, got = _norm(expected).split(), _norm(read).split()
    if not exp or not got:
        return {"ok": False, "verdict": "محتاج الآية والمقروء"}
    matched = sum(1 for a, b in zip(exp, got) if a == b)
    ratio = round(matched / len(exp), 2)
    missing = [w for w in exp if w not in got]
    return {"ok": ratio >= 0.95, "ratio": ratio, "missing": missing[:5],
            "verdict": (f"الآية منقولة صح ({ratio:.0%})" if ratio >= 0.95
                        else f"في فرق {len(missing)} كلمة — راجع النقل")}


def hadith_vs_notes(text: str) -> dict:
    """كشف الحديث المكتوب وسط شرح الطالب (البند ١٥٤١)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    markers = ("قال رسول الله", "صلى الله عليه وسلم", "رواه", "الحديث")
    hits = [m for m in markers if _norm(m) in _norm(body)]
    if not hits:
        return {"ok": True, "hadith": None, "notes": body,
                "verdict": "مفيش حديث مميز في النص"}
    return {"ok": True, "hadith": "مميز", "markers": hits,
            "verdict": "الحديث باين ومفصول عن الشرح"}


def compare_ocr_variants(variants) -> dict:
    """مقارنة نسختي OCR (البند ١٥٤٢)."""
    rows = [str(v) for v in (variants or []) if str(v).strip()]
    if len(rows) < 2:
        return {"ok": False, "verdict": "محتاج نسختين على الأقل"}
    first, second = _norm(rows[0]).split(), _norm(rows[1]).split()
    diffs = [(a, b) for a, b in zip(first, second) if a != b]
    if not diffs:
        return {"ok": True, "same": True, "verdict": "النسختين متطابقتين — النسخة موثوقة"}
    return {"ok": True, "same": False, "diffs": diffs[:5],
            "ask": "راجع الكلمات المختلفة واختر الصح",
            "verdict": f"{len(diffs)} كلمة مختلفة بين النسختين"}


def syllable_read(word: str) -> dict:
    """قراءة الكلمة بالمقاطع عند فشل قراءتها كاملة (البند ١٥٤٣)."""
    body = str(word or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش كلمة"}
    parts = [p for p in re.split(r"([\u0621-\u064a]{2})", body) if p and p.strip()]
    return {"ok": True, "word": body, "parts": parts,
            "verdict": f"قراءة بالمقاطع: {' - '.join(parts)}"}


def multi_config_retry(attempts) -> dict:
    """إعادة محاولة OCR بإعدادات متعددة (البند ١٥٤٤)."""
    rows = [a for a in (attempts or []) if a.get("ok") is not None]
    if not rows:
        return {"ok": False, "verdict": "مفيش محاولات"}
    ok = [a for a in rows if a["ok"]]
    if ok:
        return {"ok": True, "config": ok[0].get("config"), "tries": len(rows),
                "verdict": f"نجحت المحاولة {ok[0].get('config')} بعد {len(rows)} إعداد"}
    return {"ok": False, "tries": len(rows),
            "verdict": f"كل الإعدادات ({len(rows)}) فشلت — الصفحة محتاجة تصوير تاني"}


def unread_regions(regions) -> dict:
    """تحديد مناطق OCR غير المقروءة في النص النهائي (البند ١٥٤٥)."""
    rows = [r for r in (regions or []) if r.get("text") is not None]
    if not rows:
        return {"ok": False, "verdict": "مفيش مناطق"}
    unread = [r for r in rows if not str(r.get("text") or "").strip()]
    if unread:
        return {"ok": False, "unread": len(unread), "total": len(rows),
                "mark": "[نص غير مقروء]",
                "verdict": f"{len(unread)} منطقة من {len(rows)} مش مقروءة — تتعلم في النص"}
    return {"ok": True, "unread": 0, "verdict": "كل المناطق اتقرأت"}


def word_review_snippet(page_text: str, word: str, window: int = 30) -> dict:
    """قصاصة مراجعة الكلمة المشكوك فيها (البند ١٥٤٦)."""
    body = str(page_text or "")
    target = str(word or "").strip()
    if not body.strip() or not target:
        return {"ok": False, "verdict": "محتاج النص والكلمة"}
    idx = body.find(target)
    if idx < 0:
        return {"ok": False, "verdict": f"«{target}» مش موجودة في الصفحة"}
    start = max(0, idx - window)
    end = min(len(body), idx + len(target) + window)
    snippet = body[start:end]
    return {"ok": True, "snippet": f"…{snippet}…", "position": idx,
            "verdict": "قصاصة حوالين الكلمة جاهزة للمراجعة"}


def edit_keep_source(edit: dict) -> dict:
    """تعديل النص دون فقدان مصدر OCR (البند ١٥٤٧)."""
    if not edit:
        return {"ok": False, "verdict": "مفيش تعديل"}
    if not str(edit.get("ocr_text") or "").strip():
        return {"ok": False, "verdict": "مفيش نص OCR أصلي محفوظ — التعديل هيمسح المصدر"}
    return {"ok": True, "source": edit["ocr_text"],
            "edited": edit.get("edited_text", edit["ocr_text"]),
            "verdict": "النص المعدّل مع الأصل محفوظين مع بعض"}


def mixed_direction(text: str) -> dict:
    """القراءة المختلطة عربي وإنجليزي (البند ١٥٤٩)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    ar = len(re.findall(r"[\u0621-\u064a]", body))
    en = len(re.findall(r"[A-Za-z]", body))
    if ar and en:
        return {"ok": True, "mixed": True, "direction": "RTL أساسي",
                "fix": "اعزل المصطلح الإنجليزي بمسافة أو سطر مستقل",
                "verdict": "سطر مختلط — الاتجاه الأساسي عربي"}
    return {"ok": True, "mixed": False,
            "direction": "RTL" if ar else "LTR",
            "verdict": "اتجاه السطر واحد"}


def ocr_coverage(page: dict) -> dict:
    """حساب تغطية OCR للصفحة (البند ١٥٥١)."""
    if not page:
        return {"ok": False, "verdict": "مفيش صفحة"}
    covered = float(page.get("covered_ratio", 0))
    if not 0 <= covered <= 1:
        return {"ok": False, "verdict": "نسبة التغطية غير صالحة"}
    if covered < 0.85:
        return {"ok": False, "coverage": covered,
                "verdict": f"التغطية {covered:.0%} — جزء من الصفحة مش مقروء، ما يتحفظش كصفحة كاملة"}
    return {"ok": True, "coverage": covered, "verdict": f"تغطية {covered:.0%} — الصفحة كاملة"}


def truncated_line(line: str) -> dict:
    """تمييز السطر المبتور في آخر الصورة (البند ١٥٥٢)."""
    body = str(line or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش سطر"}
    ends_open = not body.endswith((".", "؟", "!", "،", ":", "؛"))
    short = len(body.split()) <= 2
    if ends_open and short:
        return {"ok": False, "truncated": True,
                "advice": "صوّر آخر الصفحة كاملة",
                "verdict": "السطر الأخير ممكن يكون مبتور"}
    return {"ok": True, "truncated": False, "verdict": "السطر كامل"}


def line_outside_frame(meta: dict) -> dict:
    """تحديد السطر الممتد خارج الصورة (البند ١٥٥٣)."""
    if not meta:
        return {"ok": False, "verdict": "مفيش بيانات صورة"}
    if meta.get("text_outside_frame"):
        return {"ok": False, "outside": True,
                "advice": "ابعد الكاميرا شوية عشان السطر يبان كامل",
                "verdict": "في كتابة خارج إطار الصورة"}
    return {"ok": True, "outside": False, "verdict": "كل الكتابة جوه الإطار"}


def duplicate_pages(pages) -> dict:
    """كشف الصفحات المتشابهة قبل الفهرسة (البند ١٥٥٤)."""
    rows = [p for p in (pages or []) if str(p.get("text") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش صفحات"}
    seen, dups = {}, []
    for p in rows:
        key = _norm(p["text"])[:120]
        if key in seen:
            dups.append({"page": p.get("page"), "same_as": seen[key]})
        else:
            seen[key] = p.get("page")
    if dups:
        return {"ok": False, "duplicates": dups,
                "verdict": f"{len(dups)} صفحة مكررة — ما تتفهرسش مرتين"}
    return {"ok": True, "duplicates": [], "verdict": f"{len(rows)} صفحة كلها مختلفة"}


def classify_page_type(meta: dict) -> dict:
    """تصنيف الصور حسب نوع المحتوى (البند ١٥٥٦)."""
    if not meta:
        return {"ok": False, "verdict": "مفيش بيانات صورة"}
    kind = str(meta.get("kind") or "").strip()
    if kind not in PAGE_TYPES:
        return {"ok": False, "verdict": "نوع صفحة غير معروف: " + "، ".join(PAGE_TYPES)}
    return {"ok": True, "kind": kind, "route": f"مسار {kind}",
            "verdict": f"الصورة اتصنفت: {kind}"}


def order_book_pages(pages) -> dict:
    """ترتيب صفحات الكتاب المصور (البند ١٥٥٨)."""
    rows = [p for p in (pages or []) if p.get("number") is not None]
    if not rows:
        return {"ok": False, "verdict": "مفيش صفحات مرقمة"}
    ordered = sorted(rows, key=lambda p: int(p["number"]))
    numbers = [int(p["number"]) for p in ordered]
    missing = [n for n in range(numbers[0], numbers[-1] + 1) if n not in numbers]
    return {"ok": True, "order": numbers, "missing": missing,
            "verdict": ("الصفحات مرتبة" + (f" — ناقص: {missing}" if missing else "")
                        if not missing else f"الصفحات مرتبة وناقص {len(missing)} صفحة")}

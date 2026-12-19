"""نزاهة النسبة: العزو إلى كتاب مجهول، العبارات المشهورة، المنحول والموضوع، أقوال الصحابة والأئمة،
الحكم المنسوب للقرآن خطأ، الدعاء المنسوب للنبي، القصص الوعظية، الاقتباس المركب، النص بلا مؤلف،
الأمثال المنسوبة للسنة، نسبة الكتب لمؤلفيها، النص المحرّف، وطبقة الشرح مقابل المتن.

بنود دفعة ١٣ chatgpt (high): ١٧٥٥–١٧٧٣.
"""
from __future__ import annotations

import re

FORGERY_KINDS = ("غير موثق", "منسوب خطأ", "موضوع")

LAYERS = ("متن", "شرح", "حاشية")


def _tokens(text: str) -> list:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = re.sub(r"[^\u0621-\u064a\s]", " ", t)
    return [w for w in t.split() if w]


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", " ".join(_tokens(text))).strip()


def unknown_book_claim(author: str = "", title: str = "", copy_data: str = "") -> dict:
    """١٧٥٥: لا عزو لكتاب بلا مؤلف وعنوان وبيانات نسخة، والإحالة تُخفى عند تعذر الإثبات."""
    a, t = str(author or "").strip(), str(title or "").strip()
    c = str(copy_data or "").strip()
    if not a or not t or not c:
        return {"ok": True, "show_reference": False,
                "reason": "بيانات الكتاب غير مكتملة", "author": a or None, "title": t or None}
    return {"ok": True, "show_reference": True, "author": a, "title": t, "copy": c}


def famous_quote_record(text: str, origin_found: bool) -> dict:
    """١٧٥٦: العبارة المشهورة بلا أصل تُقال «غير ثابتة لدي»، لا «باطلة»."""
    if not str(text or "").strip():
        return {"ok": False, "reason": "لا عبارة بلا نص"}
    if origin_found:
        return {"ok": True, "text": str(text).strip(), "origin_found": True}
    return {"ok": True, "text": str(text).strip(), "origin_found": False,
            "status": "غير ثابتة لدي", "declare_false": False}


def forgery_class(kind: str, critical_source: str = "") -> dict:
    """١٧٥٧: «موضوع» يحتاج مصدرًا نقديًا صريحًا، وغيره يبقى غير موثق."""
    k = str(kind or "").strip()
    if k not in FORGERY_KINDS:
        return {"ok": False, "reason": "تصنيف نسبة غير معروف", "kind": k}
    if k == "موضوع" and not str(critical_source or "").strip():
        return {"ok": False, "reason": "وصف «موضوع» يحتاج مصدرًا نقديًا"}
    return {"ok": True, "kind": k, "critical_source": str(critical_source or "").strip() or None}


def companion_attribution(text: str, verified: bool) -> dict:
    """١٧٥٨: الشهرة ليست ثبوتًا، ودرجة التحقق تُسجل."""
    if not str(text or "").strip():
        return {"ok": False, "reason": "لا قول بلا نص"}
    return {"ok": True, "text": str(text).strip(), "verified": bool(verified),
            "fame_is_proof": False}


def imam_quote(text: str, reference: str = "") -> dict:
    """١٧٥٩: عبارة الإمام تحتاج مرجعًا كتابيًا أو نقلًا علميًا محددًا."""
    if not str(text or "").strip():
        return {"ok": False, "reason": "لا عبارة بلا نص"}
    r = str(reference or "").strip()
    if not r:
        return {"ok": True, "text": str(text).strip(), "verified": False,
                "status": "نسبة غير متحققة"}
    return {"ok": True, "text": str(text).strip(), "reference": r, "verified": True}


def quran_verse_check(text: str, matched: bool) -> dict:
    """١٧٦٠: العبارة الوعظية لا تُعرض آية بلا مطابقة حرفية."""
    if not str(text or "").strip():
        return {"ok": False, "reason": "لا نص بلا عبارة"}
    if matched:
        return {"ok": True, "is_verse": True}
    return {"ok": True, "is_verse": False,
            "text": "لم يُعثر عليها آية بهذا اللفظ", "absolute_denial": False}


def dua_attribution(text: str, hadith_source: str = "") -> dict:
    """١٧٦١: الدعاء العام مفصول عن المأثور عن النبي ﷺ بمصدر حديثي."""
    if not str(text or "").strip():
        return {"ok": False, "reason": "لا دعاء بلا نص"}
    s = str(hadith_source or "").strip()
    if not s:
        return {"ok": True, "text": str(text).strip(), "kind": "دعاء عام",
                "prophetic_claim": False}
    return {"ok": True, "text": str(text).strip(), "kind": "مأثور نبوي",
            "source": s, "prophetic_claim": True}


def preaching_story(text: str, source_found: bool) -> dict:
    """١٧٦٣: القصة الوعظية بلا أصل تُعرض حكاية متداولة غير متحققة."""
    if not str(text or "").strip():
        return {"ok": False, "reason": "لا قصة بلا نص"}
    if source_found:
        return {"ok": True, "text": str(text).strip(), "verified": True}
    return {"ok": True, "text": str(text).strip(), "verified": False,
            "label": "حكاية متداولة غير متحققة"}


def composite_quote(parts: list, single_source: bool) -> dict:
    """١٧٦٦: العبارة المركبة لا تُوضع بين علامتي اقتباس بلا إثبات النص الكامل."""
    clean = [str(p).strip() for p in (parts or []) if str(p).strip()]
    if len(clean) < 2:
        return {"ok": False, "reason": "التركيب يحتاج جزأين على الأقل"}
    if not single_source:
        return {"ok": False, "reason": "أجزاء من مصادر مختلفة لا تُنسب لشخص واحد",
                "parts": clean}
    return {"ok": True, "parts": clean, "quote_marks": True}


def authorless_text(text: str) -> dict:
    """١٧٦٨: نص بلا مؤلف يُقال «قائلها غير محدد»، لا يُنسب لعالم مشهور."""
    if not str(text or "").strip():
        return {"ok": False, "reason": "لا نص بلا عبارة"}
    return {"ok": True, "text": str(text).strip(), "attribution": "قائلها غير محدد"}


def proverb_check(text: str, hadith_found: bool) -> dict:
    """١٧٧٠: المثل العربي لا يصبح حديثًا بلا مصدر نبوي."""
    if not str(text or "").strip():
        return {"ok": False, "reason": "لا عبارة بلا نص"}
    if hadith_found:
        return {"ok": True, "kind": "حديث", "text": str(text).strip()}
    return {"ok": True, "kind": "مثل أو عبارة متداولة", "text": str(text).strip(),
            "prophetic_claim": False}


def book_authority(title: str, author: str, index_match: bool, undetermined: bool = False) -> dict:
    """١٧٧١: نسبة الكتاب لمؤلفه من فهارس مفتوحة، وعدم الحسم يُسجل."""
    if not str(title or "").strip():
        return {"ok": False, "reason": "لا كتاب بلا عنوان"}
    if undetermined:
        return {"ok": True, "title": str(title).strip(), "author": str(author or "").strip() or None,
                "determined": False, "note": "النسبة غير محسومة"}
    return {"ok": True, "title": str(title).strip(), "author": str(author or "").strip(),
            "determined": bool(index_match), "note": None if index_match else "لا مطابقة في الفهرس"}


def altered_quote(quote: str, original: str) -> dict:
    """١٧٧٢: مواضع الاختلاف تُظهر، وأهميتها تُترك للسياق."""
    a, b = _tokens(quote), _tokens(original)
    if not a or not b:
        return {"ok": False, "reason": "المقارنة تحتاج الاقتباس والأصل"}
    diffs = [{"position": n, "quoted": x, "original": y}
             for n, (x, y) in enumerate(zip(a, b), 1) if x != y]
    return {"ok": True, "differences": diffs, "identical": not diffs and len(a) == len(b),
            "judge_significance": False}


def commentary_layer(layer: str, owner: str) -> dict:
    """١٧٧٣: طبقة المتن مفصولة عن الشرح والحاشية، ولكل طبقة صاحبها."""
    l = str(layer or "").strip()
    if l not in LAYERS:
        return {"ok": False, "reason": "طبقة غير معروفة", "layer": l}
    if not str(owner or "").strip():
        return {"ok": False, "reason": "الطبقة تحتاج صاحبها"}
    return {"ok": True, "layer": l, "owner": str(owner).strip()}

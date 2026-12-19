"""مراجعة الترجمة: الترجمة العكسية، حذف المعنى، الإضافة غير المسندة، الترجمة الحرفية، الفاعل والمفعول،
الظروف الزمنية، العبارات الاصطلاحية، تعدد الترجمات المقبولة، والترجمة وفق سلم تصحيح معلن.

بنود دفعة ١٧ chatgpt (high): ٢٣٠٢–٢٣٩٣ (المجموعة الترجمية).
"""
from __future__ import annotations

import re


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _units(units) -> list:
    return [_w(u) for u in (units or []) if _w(u)]


def reverse_translation(arabic: str, student_english: str) -> dict:
    """٢٣٠٢: مقارنة العربية بالأصل الإنجليزي، وإعادة صياغة المعنى وتحديد الفروق."""
    a, e = _w(arabic), _w(student_english)
    if not a or not e:
        return {"ok": False, "reason": "المقارنة تحتاج العربية والأصل الإنجليزي"}
    return {"ok": True, "arabic": a, "english": e,
            "rephrase_meaning_in_arabic": True, "list_semantic_gaps": True}


def missing_meaning(source_units, translated_units) -> dict:
    """٢٣٠٣: كل وحدة معنوية يجب أن تظهر في الترجمة، والمحذوف يُحدد."""
    src = _units(source_units)
    tr = _units(translated_units)
    if not src:
        return {"ok": False, "reason": "الفحص يحتاج وحدات الأصل"}
    if not tr:
        return {"ok": False, "reason": "الفحص يحتاج وحدات الترجمة"}
    missing = [u for u in src if u not in tr]
    return {"ok": True, "units": src, "missing": missing, "complete": not missing}


def added_meaning(source_units, translated_units) -> dict:
    """٢٣٠٤: المعاني المضافة التي لا يسندها النص."""
    src = _units(source_units)
    tr = _units(translated_units)
    if not src or not tr:
        return {"ok": False, "reason": "المقارنة تحتاج الأصل والترجمة"}
    added = [u for u in tr if u not in src]
    return {"ok": True, "added": added, "unsupported": added}


def literal_translation(structures, natural: str = "") -> dict:
    """٢٣٠٥: التراكيب المتأثرة بترتيب العربية، وصياغة طبيعية وسبب الفرق."""
    st = _units(structures)
    if not st:
        return {"ok": False, "reason": "المكتشف يحتاج تراكيب"}
    return {"ok": True, "structures": st, "natural": _w(natural) or None,
            "explain_structure_difference": True}


def subject_object(source_subject: str, source_object: str, subject_renders: str = "",
                   object_renders: str = "") -> dict:
    """٢٣٠٨: الحفاظ على علاقات الفاعل والمفعول.

    المقارنة تكون على المرجع لا على الحروف: يُسأل الطالب أي كلمة في الأصل يقابلها كل
    موضع في الترجمة، ثم يُفحص أن الفاعل بقي فاعلًا والمفعول بقي مفعولًا.
    """
    s, o = _w(source_subject), _w(source_object)
    if not s or not o:
        return {"ok": False, "reason": "المراجعة تحتاج فاعلًا ومفعولًا في الأصل"}
    sr, orr = _w(subject_renders), _w(object_renders)
    if not sr and not orr:
        return {"ok": True, "source": {"subject": s, "object": o},
                "ask_role_mapping": True, "preserved": None}
    preserved = (sr == s and orr == o)
    swapped = (sr == o and orr == s)
    return {"ok": True, "source": {"subject": s, "object": o},
            "mapping": {"subject": sr or None, "object": orr or None},
            "preserved": preserved, "swapped": swapped}


def time_adverbials(source_times, translated_times) -> dict:
    """٢٣٠٩: ظروف الزمن في الأصل والترجمة، وترتيب الأحداث وتوقيتها."""
    src = _units(source_times)
    tr = _units(translated_times)
    if not src:
        return {"ok": False, "reason": "المراجعة تحتاج ظرفًا زمنيًا في الأصل"}
    if not tr:
        return {"ok": False, "reason": "المراجعة تحتاج ظرفًا زمنيًا في الترجمة"}
    return {"ok": True, "source": src, "translation": tr,
            "order_preserved": src == tr, "explain_difference": src != tr}


def idiom(expression: str, functional_equivalent: str = "", purpose: str = "شرح") -> dict:
    """٢٣١١: العبارة الاصطلاحية ومقابلها الوظيفي أو شرح موجز بحسب الغرض."""
    e = _w(expression)
    if not e:
        return {"ok": False, "reason": "المترجم يحتاج تعبيرًا اصطلاحيًا"}
    if purpose not in ("شرح", "مقابل"):
        return {"ok": False, "reason": "الغرض يجب أن يكون شرحًا أو مقابلًا"}
    return {"ok": True, "expression": e,
            "equivalent": _w(functional_equivalent) or None, "purpose": purpose}


def acceptable_variants(sentence: str, variants) -> dict:
    """٢٣١٢: أكثر من صياغة صحيحة، والمقارنة في المعنى والأسلوب."""
    s = _w(sentence)
    vs = _units(variants)
    if not s:
        return {"ok": False, "reason": "الاختبار يحتاج جملة"}
    if len(vs) < 2:
        return {"ok": False, "reason": "الاختبار يحتاج بديلين على الأقل"}
    return {"ok": True, "sentence": s, "variants": vs,
            "compare_meaning_and_style": True}


def grade_translation(units, max_total: int = 10) -> dict:
    """٢٣٩٣: تقييم نقل المعنى واكتماله وسلامة التركيب وفق معيار معلن، دون اختراع توزيع رسمي."""
    us = _units(units)
    if not us:
        return {"ok": False, "reason": "التقييم يحتاج وحدات معنى"}
    try:
        total = int(max_total)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "الدرجة الكلية غير صالحة"}
    if total < 1:
        return {"ok": False, "reason": "الدرجة الكلية غير صالحة"}
    criteria = ("نقل المعنى", "اكتمال المعنى", "سلامة التركيب")
    per = round(total / len(criteria), 2)
    return {"ok": True, "units": us, "criteria": criteria, "total": total,
            "per_criterion": per, "official_scheme": False,
            "note": "معيار معلن من كيميت، ليس توزيع درجات رسميًا"}

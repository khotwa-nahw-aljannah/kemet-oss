"""دقة المسائل الشرعية والعلمية والطبية: ضبط نص الآية والحديث، فصل المتن عن الشرح والحكم، سياق النص
قبل الحكم، اختلاف المذاهب، التحذيرات الطبية والجرعات، دقة الرقم العلمي وشروط القانون، نسبة المعلومة
لمصدرها، الفروق بين المصطلحات الشرعية، الادعاءات العلمية غير المألوفة، مطابقة النص بالمعنى التفسيري،
القيود الزمانية والمكانية، المصدر قبل تأكيد معلومة دوائية، التحويل بين الوحدات، الخلط بين مسألتين،
التوقف عند غياب النص، تطابق الأسماء في البحث الشرعي، سياق العبارة الطبية، الاستثناء الطبي، دقة صياغة
التعريف، نسبة القول لكتابه، نقص الدليل، وخطوة التحقق الأخيرة.

بنود دفعة ١٨ gemini (high): ٢٣٧٣–٢٤١٨.
"""
from __future__ import annotations

import re

SHARIA_PARTS = ("النص", "الشرح", "الحكم")

SOURCE_TYPES = ("قرآن", "حديث", "أثر", "كتاب فقهي")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def quran_text(verse: str, diacritics_ok: bool = True, source_copy: str = "") -> dict:
    """٢٣٧٣: نص الآية وحروفها وضبطها قبل الاستشهاد."""
    v = _w(verse)
    if not v:
        return {"ok": False, "reason": "الفحص يحتاج نص الآية"}
    copy = _w(source_copy)
    match = None
    if copy:
        match = re.sub(r"[\u064b-\u0652]", "", v) == re.sub(r"[\u064b-\u0652]", "", copy)
    return {"ok": True, "verse": v, "diacritics_ok": bool(diacritics_ok),
            "matches_source": match, "quote_exactly": True}


def hadith_parts(matn: str, explanation: str = "", ruling: str = "") -> dict:
    """٢٣٧٤: فصل نص الحديث عن شرحه وحكم أهل العلم عليه."""
    m = _w(matn)
    if not m:
        return {"ok": False, "reason": "الفصل يحتاج نص الحديث"}
    return {"ok": True, "matn": m, "explanation": _w(explanation) or None,
            "ruling": _w(ruling) or None, "separate": True,
            "ruling_needs_scholar": not bool(_w(ruling))}


def text_context(source_text: str, occasion: str = "") -> dict:
    """٢٣٧٥: سياق الآية أو الحديث قبل ربطه بحكم."""
    s = _w(source_text)
    if not s:
        return {"ok": False, "reason": "الفحص يحتاج نصًا"}
    o = _w(occasion)
    return {"ok": True, "text": s, "occasion": o or None,
            "context_known": bool(o), "ask_context": not bool(o)}


def madhhab_difference(issue: str, opinions) -> dict:
    """٢٣٧٦: اختلاف المذاهب أو الآراء الفقهية في المسألة."""
    i = _w(issue)
    ops = _list(opinions)
    if not i:
        return {"ok": False, "reason": "التنبيه يحتاج مسألة"}
    if len(ops) < 2:
        return {"ok": False, "reason": "الاختلاف يحتاج رأيين"}
    return {"ok": True, "issue": i, "opinions": ops, "show_all": True,
            "no_personal_tarjih": True}


def medical_warning(reference: str = "", professional: bool = False) -> dict:
    """٢٣٧٧ و٢٣٧٨: مرجعية التحذيرات الطبية والجرعات والتفاعلات."""
    r = _w(reference)
    return {"ok": True, "reference": r or None, "professional": bool(professional),
            "no_dosing_from_memory": True,
            "refer_to_doctor": not (r and professional)}


def scientific_constant(name: str, value: str = "", unit: str = "") -> dict:
    """٢٣٧٩: دقة الرقم العلمي والثابت الفيزيائي أو الكيميائي."""
    n = _w(name)
    if not n:
        return {"ok": False, "reason": "الفحص يحتاج اسم الثابت"}
    v, u = _w(value), _w(unit)
    return {"ok": True, "name": n, "value": v or None, "unit": u or None,
            "needs_verified_source": True, "value_given": bool(v)}


def law_conditions(law: str, conditions) -> dict:
    """٢٣٨٠: شروط صحة القانون العلمي قبل تطبيق رقمه."""
    l = _w(law)
    cs = _list(conditions)
    if not l:
        return {"ok": False, "reason": "المراجعة تحتاج قانونًا"}
    if not cs:
        return {"ok": False, "reason": "المراجعة تحتاج شروطه"}
    return {"ok": True, "law": l, "conditions": cs, "check_before_use": True}


def attribution(claim: str, attributed_to: str = "", source_type: str = "") -> dict:
    """٢٣٨١ و٢٣٩٨: نسبة المعلومة الشرعية أو القول إلى مصدره الصحيح."""
    c = _w(claim)
    if not c:
        return {"ok": False, "reason": "الفحص يحتاج معلومة"}
    a = _w(attributed_to)
    st = _w(source_type)
    if st and st not in SOURCE_TYPES:
        return {"ok": False, "reason": "نوع مصدر غير معروف", "known": list(SOURCE_TYPES)}
    return {"ok": True, "claim": c, "attributed_to": a or None, "type": st or None,
            "needs_verified_attribution": True, "attributed": bool(a)}


def term_difference(first: str, second: str, difference: str = "") -> dict:
    """٢٣٨٢: الفروق الدقيقة بين المصطلحات الشرعية."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "reason": "الفحص يحتاج مصطلحين"}
    if a == b:
        return {"ok": False, "reason": "المصطلحان متطابقان"}
    return {"ok": True, "terms": [a, b], "difference": _w(difference) or None,
            "ask_difference": not bool(_w(difference))}


def amazing_claim(claim: str, corroboration: int = 0) -> dict:
    """٢٣٨٣: الادعاءات العلمية «المذهلة» أو غير المألوفة."""
    c = _w(claim)
    if not c:
        return {"ok": False, "reason": "الفحص يحتاج ادعاءً"}
    try:
        n = int(corroboration)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد المصادر غير صالح"}
    if n < 0:
        return {"ok": False, "reason": "عدد المصادر غير صالح"}
    return {"ok": True, "claim": c, "corroboration": n,
            "extra_evidence_needed": n < 2, "do_not_amplify": n < 2}


def tafsir_match(text: str, meaning: str) -> dict:
    """٢٣٨٥: مطابقة النص القرآني أو الحديثي بالمعنى التفسيري المذكور."""
    t, m = _w(text), _w(meaning)
    if not t or not m:
        return {"ok": False, "reason": "المقارنة تحتاج نصًا ومعنى"}
    return {"ok": True, "text": t, "meaning": m, "same_text": t == m,
            "keep_text_verbatim": True}


def ruling_constraints(place: str = "", time: str = "", state: str = "") -> dict:
    """٢٣٨٦ و٢٤١٨: القيود الزمانية والمكانية والحالية في الحكم الشرعي."""
    p, t, s = _w(place), _w(time), _w(state)
    if not (p or t or s):
        return {"ok": False, "reason": "الحكم يحتاج قيدًا واحدًا على الأقل"}
    return {"ok": True, "place": p or None, "time": t or None, "state": s or None,
            "apply_with_constraints": True}


def herbal_or_drug(name: str, trusted_source: str = "") -> dict:
    """٢٣٨٨ و٢٤٠٦: مصدر موثوق قبل تأكيد معلومة دوائية أو عشبية، ووضوح المصطلح."""
    n = _w(name)
    if not n:
        return {"ok": False, "reason": "الفحص يحتاج اسم الدواء أو العشبة"}
    s = _w(trusted_source)
    return {"ok": True, "name": n, "source": s or None, "confirmed": bool(s),
            "clarify_term": True}


def unit_conversion(value: float, from_unit: str, to_unit: str, factor: float = 0) -> dict:
    """٢٣٨٩: التحويل بين الوحدات العلمية في النتائج المبحوثة."""
    try:
        v = float(value)
        f = float(factor)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "قيمة غير صالحة"}
    a, b = _w(from_unit), _w(to_unit)
    if not a or not b:
        return {"ok": False, "reason": "التحويل يحتاج وحدتين"}
    if f <= 0:
        return {"ok": True, "from": a, "to": b, "value": v, "converted": None,
                "factor_needed": True}
    return {"ok": True, "from": a, "to": b, "value": v,
            "converted": round(v * f, 6), "factor": f}


def similar_issues(first: str, second: str, distinction: str = "") -> dict:
    """٢٣٩٠: عدم الخلط بين مسألتين متشابهتين في الشرع أو العلم."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "reason": "الفحص يحتاج مسألتين"}
    if a == b:
        return {"ok": False, "reason": "المسألتان متطابقتان"}
    return {"ok": True, "issues": [a, b], "distinction": _w(distinction) or None,
            "ask_distinction": not bool(_w(distinction))}


def stop_without_text(issue: str, has_reliable_text: bool = False) -> dict:
    """٢٣٩١ و٢٤٠١: التوقف في مسألة شرعية أو علمية لعدم توفر النص أو الدليل."""
    i = _w(issue)
    if not i:
        return {"ok": False, "reason": "التوقف يحتاج مسألة"}
    return {"ok": True, "issue": i, "has_text": bool(has_reliable_text),
            "stop": not has_reliable_text,
            "state_missing_evidence": not has_reliable_text}


def name_match(query_name: str, found_name: str, alias: str = "") -> dict:
    """٢٣٩٣: تطابق اسم العالم أو الراوي أو المصطلح في البحث الشرعي."""
    q, f = _w(query_name), _w(found_name)
    if not q or not f:
        return {"ok": False, "reason": "المطابقة تحتاج الاسمين"}
    a = _w(alias)
    exact = q == f
    return {"ok": True, "query": q, "found": f, "exact": exact,
            "alias_known": bool(a), "ask_confirmation": not exact and not a}


def medical_context(statement: str, symptom: str = "") -> dict:
    """٢٣٩٤ و٢٣٩٦: سياق العبارة الطبية والاستثناء الطبي في حالة خاصة."""
    s = _w(statement)
    if not s:
        return {"ok": False, "reason": "الفحص يحتاج عبارة طبية"}
    sym = _w(symptom)
    return {"ok": True, "statement": s, "symptom": sym or None,
            "special_case_warning": True, "ask_for_exception": not bool(sym)}


def definition_precision(definition: str, required_parts) -> dict:
    """٢٣٩٧: دقة الصياغة العلمية عند نقل تعريف ظاهرة أو قانون."""
    d = _w(definition)
    parts = _list(required_parts)
    if not d:
        return {"ok": False, "reason": "الفحص يحتاج تعريفًا"}
    if not parts:
        return {"ok": False, "reason": "الفحص يحتاج عناصر التعريف"}
    missing = [p for p in parts if p not in d]
    return {"ok": True, "missing": missing, "precise": not missing}


def final_verification_step(claims_checked: int = 0, claims_total: int = 0) -> dict:
    """٢٤٠٢: خطوة تحقق أخيرة قبل اعتماد أي معلومة."""
    try:
        c = int(claims_checked)
        t = int(claims_total)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد غير صالح"}
    if t < 1 or c < 0 or c > t:
        return {"ok": False, "reason": "عدد غير صالح"}
    return {"ok": True, "checked": c, "total": t, "ready": c == t,
            "checklist": ["المصدر", "التاريخ", "السياق", "القيد"]}

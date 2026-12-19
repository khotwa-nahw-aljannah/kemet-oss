"""التحقق من المصادر: تاريخ النشر مقابل تاريخ الحدث، المصدر الأولي، العنوان المضلل، تعارض نتائج البحث،
اكتمال قراءة الصفحة، شروط المصدر مقابل السؤال، وحدة القياس، فصل الرأي عن المعلومة، سياق الاقتباس، تغيّر
معنى المصطلح، النص الصريح مقابل الاستنتاج، قيود الإحصاء، المثال والقاعدة، نقل الرموز، التحديث اللاحق،
نقص المعلومات، هوية الجهة الناشرة، التوثيق داخل الصفحة، ويكيبيديا مقابل المصادر المتخصصة، هدف الصفحة،
الجهة الرسمية مقابل موقع النقل، القوانين المتغيرة، والمقارنة بمنهج الطالب.

بنود دفعة ١٨ gemini (high): ٢٢٧٣–٢٤٢٢ (المجموعة البحثية).
"""
from __future__ import annotations

import re

PAGE_GOALS = ("توعية", "ترويج", "بيع")

SOURCE_RANKS = {"رسمي": 3, "أكاديمي": 3, "متخصص": 2, "ويكيبيديا": 1, "نقل أخبار": 1}


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _int(value, label: str, minimum: int = 0) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} غير صالح")
    if n < minimum:
        raise ValueError(f"{label} غير صالح")
    return n


def publication_vs_event(published_year: int, event_year: int) -> dict:
    """٢٢٧٣: تاريخ نشر الصفحة مقابل تاريخ الواقعة."""
    try:
        p = _int(published_year, "سنة النشر", 1900)
        e = _int(event_year, "سنة الحدث", 1900)
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    return {"ok": True, "published": p, "event": e, "gap_years": p - e,
            "stale_for_event": p < e, "recent_enough": p >= e}


def primary_source(claim: str, found_origin: bool = False, origin: str = "") -> dict:
    """٢٢٧٥: هل خلف التلخيص مصدر أولي منشور."""
    c = _w(claim)
    if not c:
        return {"ok": False, "reason": "الفحص يحتاج عبارة"}
    return {"ok": True, "claim": c, "origin": _w(origin) or None,
            "has_primary": bool(found_origin),
            "state_plainly": "له أصل منشور" if found_origin else "نقل غير موثق"}


def headline_vs_body(headline: str, first_paragraph: str, result: str = "") -> dict:
    """٢٢٧٦: الفارق بين ما يروّجه العنوان وما تقوله السطور."""
    h, b = _w(headline), _w(first_paragraph)
    if not h or not b:
        return {"ok": False, "reason": "المقارنة تحتاج عنوانًا ومتنًا"}
    hw = {w for w in re.split(r"\s+", h) if len(w) > 3}
    bw = {w for w in re.split(r"\s+", b) if len(w) > 3}
    shared = hw & bw
    return {"ok": True, "headline": h, "body": b, "result": _w(result) or None,
            "shared": sorted(shared), "mismatch": not shared}


def conflicting_results(first_site: str, second_site: str, student_context: str = "") -> dict:
    """٢٢٧٧: نتيجتان متعارضتان، والطالب يحدد السياق قبل الترجيح."""
    a, b = _w(first_site), _w(second_site)
    if not a or not b:
        return {"ok": False, "reason": "التعارض يحتاج مصدرين"}
    if a == b:
        return {"ok": False, "reason": "المصدران متطابقان فلا تعارض"}
    return {"ok": True, "sources": [a, b], "student_context": _w(student_context) or None,
            "ask_context_before_weighing": True, "no_verdict_yet": not bool(_w(student_context))}


def read_completeness(sentences_read: int, total_sentences: int) -> dict:
    """٢٢٧٨: اكتمال قراءة الصفحة قبل الحكم."""
    try:
        r = _int(sentences_read, "المقروء")
        t = _int(total_sentences, "الإجمالي", 1)
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    if r > t:
        return {"ok": False, "reason": "المقروء أكثر من الإجمالي"}
    return {"ok": True, "read": r, "total": t, "complete": r == t,
            "ratio": round(r / t, 2)}


def question_vs_conditions(source_conditions, question_conditions) -> dict:
    """٢٢٨٠: شروط المصدر مقابل معطيات سؤال الطالب بندًا بندًا."""
    sc = [_w(c) for c in (source_conditions or []) if _w(c)]
    qc = [_w(c) for c in (question_conditions or []) if _w(c)]
    if not sc or not qc:
        return {"ok": False, "reason": "المطابقة تحتاج شروط المصدر والسؤال"}
    met = [c for c in sc if c in qc]
    missing = [c for c in sc if c not in qc]
    return {"ok": True, "met": met, "missing": missing, "different": qc and bool(missing)}


def unit_check(unit_in_source: str, unit_in_question: str = "") -> dict:
    """٢٢٨١: وحدة القياس المكتوبة بجوار الرقم."""
    u = _w(unit_in_source)
    if not u:
        return {"ok": False, "reason": "الفحص يحتاج وحدة القياس"}
    q = _w(unit_in_question)
    return {"ok": True, "unit": u, "question_unit": q or None,
            "same_unit": (q == u) if q else None, "warn_before_calculation": bool(q and q != u)}


def opinion_vs_fact(sentences, verdicts) -> dict:
    """٢٢٨٤: العبارات التقديرية مقابل الحقائق والأرقام."""
    ss = [_w(s) for s in (sentences or []) if _w(s)]
    vs = [_w(v) for v in (verdicts or []) if _w(v)]
    if not ss:
        return {"ok": False, "reason": "الفصل يحتاج جملًا"}
    if len(vs) != len(ss):
        return {"ok": False, "reason": "كل جملة تحتاج حكمًا", "sentences": len(ss)}
    bad = [v for v in vs if v not in ("رأي", "معلومة")]
    if bad:
        return {"ok": False, "reason": "حكم غير معروف", "unknown": bad}
    return {"ok": True, "pairs": list(zip(ss, vs)),
            "opinions": [s for s, v in zip(ss, vs) if v == "رأي"]}


def quote_context(before: str, after: str) -> dict:
    """٢٢٨٥: الجملة السابقة واللاحقة للاقتباس قبل نقله."""
    b, a = _w(before), _w(after)
    if not b and not a:
        return {"ok": False, "reason": "الاقتباس يحتاج سياقًا"}
    return {"ok": True, "before": b or None, "after": a or None,
            "context_complete": bool(b and a), "transfer_meaning_not_fragment": True}


def term_context(term: str, subject: str = "", other_fields=None) -> dict:
    """٢٢٨٧: معنى المصطلح بحسب المادة، واستبعاد معاني التخصصات الأخرى."""
    t = _w(term)
    if not t:
        return {"ok": False, "reason": "الفحص يحتاج مصطلحًا"}
    others = [_w(o) for o in (other_fields or []) if _w(o)]
    return {"ok": True, "term": t, "subject": _w(subject) or None,
            "excluded_fields": others, "ask_subject_first": not bool(_w(subject))}


def explicit_or_inferred(relation: str, explicit_in_text: bool = False) -> dict:
    """٢٢٨٨: العلاقة منصوصة أم استنتاج."""
    r = _w(relation)
    if not r:
        return {"ok": False, "reason": "الفحص يحتاج علاقة"}
    return {"ok": True, "relation": r, "explicit": bool(explicit_in_text),
            "state_if_inferred": (not explicit_in_text)}


def statistic_limits(sample: str = "", population: str = "", period: str = "") -> dict:
    """٢٢٩١: حجم العينة أو الفئة أو الفترة، وحدود النسبة."""
    s, p, pe = _w(sample), _w(population), _w(period)
    if not (s or p or pe):
        return {"ok": False, "reason": "الإحصاء يحتاج شرطًا واحدًا على الأقل"}
    return {"ok": True, "sample": s or None, "population": p or None, "period": pe or None,
            "do_not_generalise": True}


def example_vs_rule(example: str, rule: str = "") -> dict:
    """٢٢٩٤: عدم الخلط بين المثال والقاعدة العامة."""
    e = _w(example)
    if not e:
        return {"ok": False, "reason": "الفحص يحتاج مثالًا"}
    return {"ok": True, "example": e, "rule": _w(rule) or None,
            "generalising_from_example": not bool(_w(rule))}


def symbol_transfer(symbol: str, source_form: str = "", target_form: str = "") -> dict:
    """٢٢٩٥: دقة نقل الرموز أو الصيغ من المصادر النصية."""
    s = _w(symbol)
    if not s:
        return {"ok": False, "reason": "المراجعة تحتاج رمزًا"}
    a, b = _w(source_form), _w(target_form)
    return {"ok": True, "symbol": s, "source": a or None, "target": b or None,
            "identical": (a == b) if (a and b) else None}


def later_update(topic: str, update_year: int = 0, info_year: int = 0) -> dict:
    """٢٢٩٦: وجود تحديث أو تعديل لاحق لنفس المعلومة."""
    t = _w(topic)
    if not t:
        return {"ok": False, "reason": "الفحص يحتاج موضوعًا"}
    try:
        u = _int(update_year, "سنة التحديث")
        i = _int(info_year, "سنة المعلومة")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    return {"ok": True, "topic": t, "updated": u, "information": i,
            "superseded": bool(u and i and u > i)}


def missing_info(required, available) -> dict:
    """٢٣٠٢: نقص صريح في المعلومات المطلوبة قبل الإجابة."""
    rq = [_w(r) for r in (required or []) if _w(r)]
    av = [_w(a) for a in (available or []) if _w(a)]
    if not rq:
        return {"ok": False, "reason": "الفحص يحتاج المعلومات المطلوبة"}
    missing = [r for r in rq if r not in av]
    return {"ok": True, "missing": missing, "can_answer": not missing,
            "state_the_gap": bool(missing)}


def publisher_identity(domain: str) -> dict:
    """٢٣٠٣: هوية الجهة الناشرة من اسم النطاق."""
    d = _w(domain).lower()
    if not d:
        return {"ok": False, "reason": "الفحص يحتاج اسم النطاق"}
    kind = "رسمي" if d.endswith((".gov", ".gov.eg", ".edu", ".edu.eg")) else (
        "مؤسسي" if d.endswith((".org", ".com.eg", ".net")) else "عام")
    return {"ok": True, "domain": d, "kind": kind, "verify_before_citing": True}


def in_page_references(count: int = 0, named: int = 0) -> dict:
    """٢٣٠٤: توثيق أو مراجع داخل صفحة المحتوى."""
    try:
        c = _int(count, "عدد المراجع")
        n = _int(named, "المراجع المسمّاة")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    if n > c:
        return {"ok": False, "reason": "المسمّاة أكثر من الإجمالي"}
    return {"ok": True, "references": c, "named": n, "documented": n > 0,
            "only_named_counts": True}


def source_rank(kind: str) -> dict:
    """٢٣٠٧ و٢٣١٩: ترتيب المصادر: رسمي/أكاديمي، متخصص، موسوعة، موقع نقل أخبار."""
    k = _w(kind)
    if k not in SOURCE_RANKS:
        return {"ok": False, "reason": "نوع مصدر غير معروف", "known": list(SOURCE_RANKS)}
    return {"ok": True, "kind": k, "rank": SOURCE_RANKS[k],
            "prefer_higher_rank": True}


def page_goal(goal: str) -> dict:
    """٢٣١٠: هدف الصفحة: توعية أم ترويج أم بيع."""
    g = _w(goal)
    if g not in PAGE_GOALS:
        return {"ok": False, "reason": "هدف غير معروف", "known": list(PAGE_GOALS)}
    return {"ok": True, "goal": g, "commercial": g in ("ترويج", "بيع"),
            "discount_commercial_claims": g in ("ترويج", "بيع")}


def curriculum_check(claim: str, curriculum_states: str = "") -> dict:
    """٢٤١٩: المعلومة المبحوثة مقابل ما يقرره المنهج الدراسي."""
    c = _w(claim)
    if not c:
        return {"ok": False, "reason": "المقارنة تحتاج معلومة"}
    k = _w(curriculum_states)
    if not k:
        return {"ok": True, "claim": c, "curriculum": None,
                "ask_curriculum": True, "agree": None}
    return {"ok": True, "claim": c, "curriculum": k, "agree": c == k,
            "prefer_curriculum_in_exam": True}


def changeable_rules(rule: str, changed_year: int = 0, rule_year: int = 0) -> dict:
    """٢٣٤٣: التغيرات الطارئة على القوانين أو التعليمات الدراسية."""
    r = _w(rule)
    if not r:
        return {"ok": False, "reason": "الفحص يحتاج قاعدة"}
    try:
        c = _int(changed_year, "سنة التغيير")
        y = _int(rule_year, "سنة القاعدة")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    return {"ok": True, "rule": r, "changed": c, "stated": y,
            "check_current": bool(c and y and c > y), "verify_live": True}


def quick_check_plan(first: str, second: str = "") -> dict:
    """٢٤٢٢: خطة تحقق سريعة عند الحيرة بين مصدرين."""
    a = _w(first)
    if not a:
        return {"ok": False, "reason": "الخطة تحتاج مصدرًا أولًا"}
    b = _w(second)
    steps = ["تاريخ النشر", "هوية الناشر", "المصدر الأولي", "سياق الاقتباس"]
    return {"ok": True, "sources": [a] + ([b] if b else []), "steps": steps,
            "order": "من الأحدث والأقرب للمصدر الأولي"}

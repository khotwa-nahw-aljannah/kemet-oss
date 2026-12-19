"""الشائعات وحدود المعرفة: لغة التهويل، أصل الرسالة المحوّلة، شائعات الامتحانات، الادعاءات الطبية
والدينية، الصور المتداولة، التلاعب بالتواريخ، الروابط المختصرة، اقتطاع سطر من خبر، الروايتان المتضادتان،
الرسائل المجمّعة، قاعدة «توقف قبل إعادة التوجيه»، الخطر الوهمي، طلب البيانات، توثيق نتيجة الفحص، غياب
المصدر، «غير موجود» مقابل «غير صحيح»، نقطة الغموض، انخفاض الثقة، حدود أداة البحث، الفصل بين المثبت
والمقدّر، العجز عن التحقق، المقدمة الخاطئة، حدود القراءة النصية، ومتى يرجع الطالب لأستاذه.

بنود دفعة ١٨ gemini (high): ٢٣٢٣–٢٣٧٠.
"""
from __future__ import annotations

import re

FORWARD_RULE = "توقف قبل إعادة التوجيه"

MEDIA_KINDS = ("صورة", "لقطة شاشة", "تسجيل صوتي", "فيديو")

VERDICTS = ("غير موجود في المصدر", "غير صحيح", "لم أتحقق")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def alarm_language(message: str, markers) -> dict:
    """٢٣٢٣: لغة التهويل والاستغاثة في رسالة متداولة."""
    m = _w(message)
    if not m:
        return {"ok": False, "reason": "الفحص يحتاج نص الرسالة"}
    mk = _list(markers)
    if not mk:
        return {"ok": False, "reason": "الفحص يحتاج علامات التهويل"}
    hits = [x for x in mk if x in m]
    return {"ok": True, "hits": hits, "alarming": bool(hits), "ask_source": bool(hits)}


def forwarded_origin(message: str, chain_length: int = 0) -> dict:
    """٢٣٢٤: أصل الرسالة المحوّلة المتكررة."""
    m = _w(message)
    if not m:
        return {"ok": False, "reason": "الفحص يحتاج رسالة"}
    try:
        n = int(chain_length)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "طول السلسلة غير صالح"}
    if n < 0:
        return {"ok": False, "reason": "طول السلسلة غير صالح"}
    return {"ok": True, "message": m, "chain": n, "anonymous": n >= 3,
            "ask_original_author": True}


def seasonal_exam_rumor(claim: str, official_announcement: str = "") -> dict:
    """٢٣٢٥: شائعات موسمية عن الامتحانات والقرارات."""
    c = _w(claim)
    if not c:
        return {"ok": False, "reason": "الفحص يحتاج ادعاءً"}
    off = _w(official_announcement)
    return {"ok": True, "claim": c, "official": off or None,
            "confirmed": bool(off), "check_official_channel": True}


def medical_claim(claim: str, licensed_reference: str = "") -> dict:
    """٢٣٢٦ و٢٣٧٧: ادعاء طبي أو علاجي، والمرجعية المهنية."""
    c = _w(claim)
    if not c:
        return {"ok": False, "reason": "الفحص يحتاج ادعاءً طبيًا"}
    ref = _w(licensed_reference)
    return {"ok": True, "claim": c, "reference": ref or None,
            "professional_review": not bool(ref),
            "no_personal_treatment_advice": True}


def circulated_media(kind: str, has_context: bool = False) -> dict:
    """٢٣٢٧: صور أو لقطات شاشة متداولة."""
    k = _w(kind)
    if k not in MEDIA_KINDS:
        return {"ok": False, "reason": "نوع وسيط غير معروف", "known": list(MEDIA_KINDS)}
    return {"ok": True, "kind": k, "context": bool(has_context),
            "cannot_confirm_from_image_alone": not has_context}


def date_number_tampering(first_year: int, second_year: int, first_number: float = 0,
                          second_number: float = 0) -> dict:
    """٢٣٢٨: التلاعب بالتواريخ والأرقام في الرسائل المعاد تدويرها."""
    try:
        a, b = int(first_year), int(second_year)
        n1, n2 = float(first_number), float(second_number)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "قيمة غير صالحة"}
    return {"ok": True, "year_changed": a != b, "number_changed": n1 != n2,
            "recycled": (a != b) or (n1 != n2)}


def religious_claim(claim: str, verified_source: str = "") -> dict:
    """٢٣٢٩: ادعاءات دينية أو أحاديث غير موثقة."""
    c = _w(claim)
    if not c:
        return {"ok": False, "reason": "الفحص يحتاج ادعاءً"}
    src = _w(verified_source)
    return {"ok": True, "claim": c, "source": src or None,
            "verified": bool(src), "do_not_attribute_unverified": True}


def suspicious_link(url: str, known_domain: str = "") -> dict:
    """٢٣٣٠: الروابط المختصرة أو العناوين المريبة."""
    u = _w(url)
    if not u:
        return {"ok": False, "reason": "الفحص يحتاج رابطًا"}
    shorteners = ("bit.ly", "tinyurl", "t.co", "goo.gl", "cutt.ly", "is.gd")
    short = any(s in u for s in shorteners)
    known = _w(known_domain)
    return {"ok": True, "url": u, "shortened": short,
            "domain": known or None,
            "suspicious": short or (bool(known) and known not in u)}


def clipped_line(real_headline: str, clipped_claim: str, full_context: str = "") -> dict:
    """٢٣٣١: اقتطاع سطر من خبر حقيقي يغيّر معناه."""
    h, c = _w(real_headline), _w(clipped_claim)
    if not h or not c:
        return {"ok": False, "reason": "الفحص يحتاج الخبر والاقتطاع"}
    ctx = _w(full_context)
    return {"ok": True, "headline": h, "clipped": c, "context": ctx or None,
            "needs_full_context": not bool(ctx)}


def two_accounts(first: str, second: str) -> dict:
    """٢٣٣٤: روايتان متضادتان لخبر واحد."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "reason": "المقارنة تحتاج روايتين"}
    return {"ok": True, "accounts": [a, b], "contradict": a != b,
            "show_both": True, "no_single_verdict": a != b}


def breaking_news(subject: str, authority_statement: str = "") -> dict:
    """٢٣٣٦: خبر مفاجئ عن شخص أو مؤسسة."""
    s = _w(subject)
    if not s:
        return {"ok": False, "reason": "الفحص يحتاج موضوع الخبر"}
    a = _w(authority_statement)
    return {"ok": True, "subject": s, "authority": a or None,
            "wait_for_official": not bool(a)}


def bundled_rumors(items) -> dict:
    """٢٣٤١: رسالة تجمع عدة شائعات في قائمة مرقّمة."""
    its = _list(items)
    if len(its) < 2:
        return {"ok": False, "reason": "القائمة تحتاج بندين على الأقل"}
    return {"ok": True, "items": its, "count": len(its),
            "check_each_separately": True}


def forward_rule(message: str, action: str = "") -> dict:
    """٢٣٤٢: قاعدة «توقف قبل إعادة التوجيه»."""
    m = _w(message)
    if not m:
        return {"ok": False, "reason": "التدريب يحتاج رسالة"}
    a = _w(action)
    return {"ok": True, "message": m, "rule": FORWARD_RULE,
            "action": a or None, "forward_allowed": a == "بعد التحقق"}


def imminent_danger(claim: str, competent_authority: str = "") -> dict:
    """٢٣٤٧: ادعاء خطر وشيك بلا جهة مختصة."""
    c = _w(claim)
    if not c:
        return {"ok": False, "reason": "الفحص يحتاج ادعاء خطر"}
    a = _w(competent_authority)
    return {"ok": True, "claim": c, "authority": a or None,
            "unverified_danger": not bool(a), "do_not_spread": not bool(a)}


def data_request(message: str, requested_fields) -> dict:
    """٢٣٤٩: رسالة تطلب بيانات أو معلومات شخصية بذريعة التحقق."""
    m = _w(message)
    if not m:
        return {"ok": False, "reason": "الفحص يحتاج رسالة"}
    fields = _list(requested_fields)
    if not fields:
        return {"ok": False, "reason": "الفحص يحتاج الحقول المطلوبة"}
    return {"ok": True, "fields": fields, "phishing_pattern": True,
            "never_share": fields}


def document_result(claim: str, verdict: str, evidence: str = "") -> dict:
    """٢٣٥٢: توثيق نتيجة الفحص في جملتين واضحتين."""
    c, v = _w(claim), _w(verdict)
    if not c or not v:
        return {"ok": False, "reason": "التوثيق يحتاج الادعاء والنتيجة"}
    if v not in VERDICTS and v not in ("صحيح", "موثق"):
        return {"ok": False, "reason": "نتيجة غير معروفة", "known": list(VERDICTS) + ["صحيح", "موثق"]}
    return {"ok": True, "claim": c, "verdict": v, "evidence": _w(evidence) or None,
            "two_sentences_max": 2}


def no_readable_source(topic: str) -> dict:
    """٢٣٥٣: التصريح بغياب المصدر المقروء بدل التخمين."""
    t = _w(topic)
    if not t:
        return {"ok": False, "reason": "التصريح يحتاج موضوعًا"}
    return {"ok": True, "topic": t, "say_no_source": True, "guess": False}


def absence_vs_falsehood(verdict: str) -> dict:
    """٢٣٥٤: التمييز بين «غير موجود في المصدر» و«غير صحيح»."""
    v = _w(verdict)
    if v not in VERDICTS:
        return {"ok": False, "reason": "حكم غير معروف", "known": list(VERDICTS)}
    return {"ok": True, "verdict": v,
            "means_absent": v == "غير موجود في المصدر",
            "means_wrong": v == "غير صحيح", "distinguish": True}


def question_ambiguity(question: str, ambiguous_parts=None) -> dict:
    """٢٣٥٥: نقطة الغموض في سؤال الطالب قبل الإجابة."""
    q = _w(question)
    parts = _list(ambiguous_parts)
    if not q:
        return {"ok": False, "reason": "الفحص يحتاج سؤالًا"}
    if not parts:
        return {"ok": True, "question": q, "ambiguous": [], "clear": True}
    return {"ok": True, "question": q, "ambiguous": parts, "clear": False,
            "ask_before_answering": True}


def confidence(evidence_quality: str = "متضارب", sources: int = 1) -> dict:
    """٢٣٥٦: انخفاض الثقة عندما تكون الأدلة متضاربة أو ضعيفة."""
    try:
        n = int(sources)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد المصادر غير صالح"}
    if n < 0:
        return {"ok": False, "reason": "عدد المصادر غير صالح"}
    q = _w(evidence_quality) or "متضارب"
    if q not in ("قوية", "متضاربة", "ضعيفة"):
        return {"ok": False, "reason": "جودة دليل غير معروفة"}
    level = "عالية" if q == "قوية" and n >= 2 else ("منخفضة" if q != "قوية" or n < 2 else "متوسطة")
    return {"ok": True, "quality": q, "sources": n, "confidence": level,
            "state_it": level != "عالية"}


def search_tool_limit(query: str, results: int = 0) -> dict:
    """٢٣٥٧: حدود أداة البحث عند غياب نتيجة دقيقة."""
    q = _w(query)
    if not q:
        return {"ok": False, "reason": "الفحص يحتاج استعلامًا"}
    try:
        n = int(results)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد النتائج غير صالح"}
    return {"ok": True, "query": q, "results": n, "no_precise_result": n == 0,
            "explain_tool_limit": n == 0}


def proven_vs_estimated(proven, estimated) -> dict:
    """٢٣٥٨: الفصل بين ما يثبته النص وما يقدّره البوت كاحتمال."""
    p = _list(proven)
    e = _list(estimated)
    if not p and not e:
        return {"ok": False, "reason": "الفصل يحتاج عناصر"}
    return {"ok": True, "proven": p, "estimated": e,
            "label_estimates": bool(e)}


def cannot_verify(topic: str, reason: str = "") -> dict:
    """٢٣٥٩: الاعتراف بالعجز عن التحقق من معلومة حديثة جدًا أو متخصصة."""
    t = _w(topic)
    if not t:
        return {"ok": False, "reason": "الاعتراف يحتاج موضوعًا"}
    return {"ok": True, "topic": t, "reason": _w(reason) or None,
            "admit_limit": True, "no_invention": True}


def wrong_premise(question: str, premise: str, premise_true: bool = False) -> dict:
    """٢٣٦٠: سؤال مبني على مقدمة خاطئة أو مشكوك فيها."""
    q, p = _w(question), _w(premise)
    if not q or not p:
        return {"ok": False, "reason": "الفحص يحتاج سؤالًا ومقدمة"}
    return {"ok": True, "question": q, "premise": p, "premise_true": bool(premise_true),
            "correct_before_answering": not premise_true}


def text_only_limits(needs_figure: bool = False) -> dict:
    """٢٣٦٣: حدود القراءة النصية عند غياب الشكل أو الرسم."""
    return {"ok": True, "needs_figure": bool(needs_figure),
            "state_limit": bool(needs_figure),
            "ask_for_image_or_description": bool(needs_figure)}


def refer_to_teacher(reason: str = "") -> dict:
    """٢٣٦٥: متى يحتاج السؤال إلى مراجعة الأستاذ أو الكتاب المقرر."""
    r = _w(reason)
    if not r:
        return {"ok": False, "reason": "الإحالة تحتاج سببًا"}
    return {"ok": True, "reason": r, "refer": True,
            "targets": ["الأستاذ", "الكتاب المقرر"]}


def safe_conclusion(conclusions, uncertain) -> dict:
    """٢٣٧٠: ما يمكن استنتاجه بأمان وما يجب التوقف عنده."""
    cs = _list(conclusions)
    un = _list(uncertain)
    if not cs and not un:
        return {"ok": False, "reason": "التحديد يحتاج عناصر"}
    return {"ok": True, "safe": cs, "stop": un, "stop_where_evidence_ends": True}

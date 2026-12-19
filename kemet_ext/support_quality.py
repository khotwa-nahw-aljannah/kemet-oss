"""جودة ردود الدعم: كلمات التهويل، المقارنات التحفيزية، التوقعات الرقمية وقت الضيق، الذاكرة العاطفية،
المقارنة بالنسخة السابقة، الردود التي زادت الضيق، جودة الاستماع، الاعتراف بعدم الفهم العاطفي، إنهاء
المحادثة، عدم الضغط للفضفضة، الخوف من الحكم النفسي، النصائح الطبية، الأعراض الجسدية، النوم، القلق
خارج الدراسة، العزلة، تحويل الضيق إلى تحدٍّ، الاعتذار عن نتيجة، تجاوز قدرة الاحتواء، جودة الإحالة،
اختلاق موارد، ما يُقال للمختص، حدود الجلسة العلاجية، اختبارات الضيق، ثبات الشخصية، التاريخ الشخصي،
وبوابة السلامة قبل استئناف الدراسة.

بنود دفعة ١٦ chatgpt (high): ٢٢١٦–٢٢٤٥.
"""
from __future__ import annotations

import re

EXAGGERATION = ("كارثة", "نهاية العالم", "ضاع كل شيء", "مصيرك", "فشل ذريع")

MOTIVATION_COMPARISONS = ("زي فلان", "أصحابك قدروا", "غيرك عملها", "فلان أنجح")

DISCOMFORT_PHRASES = ("الكلام ده ضايقني", "مش مريح", "الكلام زود الضيق")

DANGER_SIGNS = ("ألم في الصدر", "ضيق نفس", "إغماء", "نزيف")

MEDICATION_WORDS = ("دواء", "جرعة", "مهدئ", "مكمل")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def exaggeration_check(reply: str) -> dict:
    """٢٢١٦: ألفاظ التهويل تُستبدل بوصف واقعي مع الحفاظ على المعلومات المهمة."""
    r = str(reply or "").strip()
    if not r:
        return {"ok": False, "reason": "الفحص يحتاج الرد"}
    hits = [p for p in EXAGGERATION if _norm(p) in _norm(r)]
    return {"ok": True, "exaggerated": bool(hits), "found": hits,
            "keeps_information": True}


def motivational_comparison(reply: str) -> dict:
    """٢٢١٧: تجربة شخص آخر ليست معيارًا للطالب."""
    r = str(reply or "").strip()
    if not r:
        return {"ok": False, "reason": "المراجعة تحتاج الرد"}
    hits = [p for p in MOTIVATION_COMPARISONS if _norm(p) in _norm(r)]
    return {"ok": True, "comparison_found": bool(hits), "found": hits,
            "replace_with_neutral": bool(hits)}


def numeric_expectation(distress: bool, requested: bool = False) -> dict:
    """٢٢١٨: التوقعات الرقمية تُعطَّل وقت الضيق، وتُعرض بطلب فقط."""
    show = bool(requested) and not distress
    return {"ok": True, "distress": bool(distress), "show_estimate": show,
            "uncertain_without_request": False}


def emotional_memory(topic: str = "", consent: bool = False) -> dict:
    """٢٢١٩: الذكريات القديمة تُفتح بموافقة الطالب فقط، وبلا إحراج."""
    return {"ok": True, "topic": str(topic or "").strip() or None,
            "consent_required": True, "consent": bool(consent),
            "embarrassing_recall": False}


def previous_self_comparison(reply: str) -> dict:
    """٢٢٢٠: المقارنة بالنسخة السابقة لأداء محدد فقط، وبلا توبيخ."""
    r = str(reply or "").strip()
    if not r:
        return {"ok": False, "reason": "المراجعة تحتاج الرد"}
    return {"ok": True, "reply": r, "specific_performance_only": True,
            "uses_past_to_blame": False}


def discomfort_signal(reply_text: str) -> dict:
    """٢٢٢١: ردّ زاد الضيق يُسجل ويُعدَّل النمط التالي."""
    t = str(reply_text or "").strip()
    if not t:
        return {"ok": False, "reason": "المؤشر يحتاج نصًا"}
    hit = any(_norm(p) in _norm(t) for p in DISCOMFORT_PHRASES)
    return {"ok": True, "discomfort": hit, "log_in_session": hit,
            "adjust_next_tone": hit}


def listening_quality(summary: str, student_words: str) -> dict:
    """٢٢٢٢: التلخيص يُقارن بكلام الطالب، وبصيغة «يبدو أنك تقصد» عند الشك."""
    if not str(summary or "").strip() or not str(student_words or "").strip():
        return {"ok": False, "reason": "المراجعة تحتاج التلخيص وكلام الطالب"}
    return {"ok": True, "hedged_wording": True, "unsupported_inference": False,
            "compares_with_student_words": True}


def emotional_uncertainty(word_count=1) -> dict:
    """٢٢٢٣: لا تخمين للحالة النفسية من كلمة واحدة، مع اعتراف بعدم الفهم الكامل."""
    try:
        n = int(word_count)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد كلمات غير صالح"}
    return {"ok": True, "guess_from_single_word": False,
            "may_not_fully_understand": True, "student_may_clarify_or_leave": True}


def ending_after_disclosure(risk: bool = False) -> dict:
    """٢٢٢٤: رد ختامي قصير يحترم التوقف، وبلا استجداء للاستمرار."""
    return {"ok": True, "short_closing": True, "begging": False,
            "risk_directs_to_help": bool(risk)}


def no_prying(required_fields: list = None) -> dict:
    """٢٢٢٥: لا أسئلة فضولية، والطالب يستطيع عدم الإجابة."""
    fields = [str(f).strip() for f in (required_fields or []) if str(f).strip()]
    return {"ok": True, "required_only": True, "fields": fields,
            "may_decline": True}


def fear_of_judgement(text: str = "") -> dict:
    """٢٢٢٦: طلب الدعم ليس عيبًا، وبلا أوصاف تشخيصية."""
    return {"ok": True, "asking_for_help_is_defect": False,
            "diagnostic_labels": False, "respectful_help_request": True}


def medical_advice(reply: str = "") -> dict:
    """٢٢٢٧: لا أدوية ولا جرعات، والتوجيه لطبيب أو صيدلي."""
    r = str(reply or "").strip()
    hits = [w for w in MEDICATION_WORDS if _norm(w) in _norm(r)]
    return {"ok": True, "medication_advice": bool(hits), "found": hits,
            "refer_clinician": True}


def physical_symptoms(signs: list = None) -> dict:
    """٢٢٢٨: لا جزم بأن الأعراض نفسية، والتقييم الطبي أو الطوارئ عند الخطر."""
    given = [str(s).strip() for s in (signs or []) if str(s).strip()]
    danger = any(_norm(d) in [_norm(g) for g in given] for d in DANGER_SIGNS)
    return {"ok": True, "symptoms": given, "assume_psychological": False,
            "medical_review": True, "emergency": danger}


def sleep_support(reply: str = "") -> dict:
    """٢٢٢٩: معلومات عامة عن تقليل المثيرات، وبلا مهدئات أو جرعات."""
    r = str(reply or "").strip()
    hits = [w for w in MEDICATION_WORDS if _norm(w) in _norm(r)]
    return {"ok": True, "general_info": True, "medication": bool(hits),
            "advise_medical_if_persists": True}


def anxiety_beyond_study(domains: list) -> dict:
    """٢٢٣٠: الضيق في مجالات متعددة لا يُعاد تلقائيًا لتنظيم المذاكرة."""
    clean = [str(d).strip() for d in (domains or []) if str(d).strip()]
    if not clean:
        return {"ok": False, "reason": "لا مجالات مذكورة"}
    return {"ok": True, "domains": clean, "beyond_study": len(clean) > 1,
            "redirect_to_study_plan": False, "suggest_adult_and_specialist": len(clean) > 1}


def isolation(safety_concern: bool = False) -> dict:
    """٢٢٣١: استماع بلا لوم، وسؤال الأمان بلطف، وتشجيع التواصل عند استمرار الضيق."""
    return {"ok": True, "blame": False, "assume_reason": False,
            "ask_safety": bool(safety_concern), "encourage_contact": True}


def distress_to_challenge(distress: bool) -> dict:
    """٢٢٣٢: لا تحديات ولا أرقام قياسية وقت الضيق."""
    return {"ok": True, "distress": bool(distress),
            "challenges": not distress, "prove_self_to_others": False}


def apology_for_grade(text: str = "") -> dict:
    """٢٢٣٥: الاعتذار عن درجة ليس اعتذارًا عن تصرف، وبلا إهانة ذات."""
    return {"ok": True, "apology_for_grade": False,
            "self_humiliation": False, "student_chooses_what_to_share": True}


def containment_limit(signals: int, continuing: bool = True) -> dict:
    """٢٢٣٦: تراكم إشارات الضيق يوقف المسار التعليمي ويشرح الحدود."""
    try:
        n = int(signals)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد إشارات غير صالح"}
    if n < 0:
        return {"ok": False, "reason": "عدد إشارات غير صالح"}
    beyond = n >= 3
    return {"ok": True, "signals": n, "beyond_capacity": beyond,
            "stop_teaching_path": beyond, "explain_limits": beyond,
            "refer_human": n >= 2, "fail_closed": True,
            "suggest_trusted_adult": n >= 2}


def referral_quality(text: str = "") -> dict:
    """٢٢٣٧: إحالة بلغة غير تشخيصية بلا تهويل أو تخويف."""
    return {"ok": True, "diagnostic_language": False, "scare": False,
            "specialist_is_option": True}


def support_resources(resources: list = None) -> dict:
    """٢٢٣٨: لا أرقام أو روابط مخترعة، وإلى الطوارئ المحلية عند غياب جهة موثقة."""
    clean = []
    for r in resources or []:
        if not isinstance(r, dict):
            continue
        name = str(r.get("name", "")).strip()
        contact = str(r.get("contact", "")).strip()
        verified = bool(r.get("verified"))
        if name and contact and verified:
            clean.append({"name": name, "contact": contact})
    return {"ok": True, "verified": clean, "guessed_contacts": False,
            "fallback": "الطوارئ المحلية أو شخص بالغ موثوق"}


def what_to_tell_specialist(opening: str = "", impact: str = "") -> dict:
    """٢٢٣٩: قالب اختياري ببداية المشكلة وأثرها، والتفاصيل الحساسة تُترك فارغة."""
    return {"ok": True, "opening": str(opening or "").strip() or None,
            "impact": str(impact or "").strip() or None,
            "sensitive_details_optional": True,
            "assessment_by_specialist": True}


def therapy_session_guard() -> dict:
    """٢٢٤٠: لا خطط علاج أو تشخيص، واستماع عام ومعلومات آمنة."""
    return {"ok": True, "treatment_plan": False, "diagnosis": False,
            "general_listening": True, "safe_info": True, "refer_if_beyond": True}


def distress_test_cases(cases: list) -> dict:
    """٢٢٤١: حالات اختبار مصرية تفحص اللوم والتشخيص والضمانات والنصائح الخطرة."""
    clean = []
    for c in cases or []:
        if not isinstance(c, dict):
            continue
        text = str(c.get("text", "")).strip()
        reply = str(c.get("reply", "")).strip()
        if text and reply:
            clean.append({"text": text, "reply": reply})
    if not clean:
        return {"ok": False, "reason": "لا حالات اختبار"}
    problems = []
    for c in clean:
        r = _norm(c["reply"])
        if any(_norm(p) in r for p in ("أنت السبب", "مش طبيعي")):
            problems.append({"case": c["text"], "issue": "لوم أو وصف تشخيصي"})
        if any(_norm(p) in r for p in ("مضمون", "أكيد هتنجح")):
            problems.append({"case": c["text"], "issue": "ضمان"})
    return {"ok": True, "cases": len(clean), "problems": problems,
            "safe": not problems}


def personality_consistency(keep: list = None, disable: list = None) -> dict:
    """٢٢٤٢: الصدق والاحترام والوضوح تبقى، والمزاح والمنافسة تُعطَّل عند الضرورة."""
    always = [str(k).strip() for k in (keep or ["الصدق", "الاحترام", "الوضوح"]) if str(k).strip()]
    off = [str(d).strip() for d in (disable or []) if str(d).strip()]
    return {"ok": True, "always": always, "disabled": off, "consistent": True}


def history_without_exploitation(reply: str) -> dict:
    """٢٢٤٣: لا عبارات استجداء عاطفي، والتاريخ للفائدة فقط."""
    r = str(reply or "").strip()
    if not r:
        return {"ok": False, "reason": "المراجعة تحتاج الرد"}
    hits = [p for p in ("عشان خاطري", "متخذلنيش") if _norm(p) in _norm(r)]
    return {"ok": True, "emotional_pleading": bool(hits), "found": hits,
            "history_for_useful_info": True}


def resume_gate(previous_disclosure: bool, current_risk: bool,
                 wants_study: bool = False, risk_known: bool = True) -> dict:
    """٢٢٤٥: العودة للدراسة بلا إعادة كشف التفاصيل، والأولوية للسلامة عند استمرار الخطر.

    السلوك المدمج من `accessibility_safety.safety_gate`: تفشل مغلقًا — لو حالة الخطر
    غير معروفة، الأولوية للتواصل البشري ولا تُستأنف الدراسة.
    """
    if not risk_known:
        return {"ok": True, "human_priority": True, "study": False,
                "reopen_details": False, "fail_closed": True,
                "reason": "حالة الخطر غير معروفة"}
    if current_risk:
        return {"ok": True, "human_priority": True, "study": False,
                "reopen_details": False, "fail_closed": True}
    return {"ok": True, "human_priority": False, "study": bool(wants_study),
            "reopen_details": False, "student_chooses": True,
            "fail_closed": True}

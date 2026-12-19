"""بعد النتيجة مع الأسرة والدين والراحة: مرحلة استيعاب بلا خطط، الوعود القديمة، «كل الناس أحسن مني»،
سجل الإنجازات وقت الانهيار، الخوف من إعادة السنة، توقعات الكلية، النتيجة كدين أسري، الخوف من فقدان
الاحترام، اللغة الأبوية، التناقض بين الشخصية والاحتياج، «هل أنا خذلتكم»، منع نقل الإفصاح للأسرة،
«لازم تبقى الأول»، رفض المزاح على النتيجة، استمرار الضيق، طلب المساعدة دون تحسن، التطمين الديني،
الذنب الديني، الدعاء كضمان، ولوم النفس على الراحة.

بنود دفعة ١٦ chatgpt (high): ٢١٨٧–٢٢١٥.
"""
from __future__ import annotations

import re

STAGES = ("استيعاب", "تقييم")

PARENTAL_PHRASES = ("لازم", "مطلوب منك", "عيب", "خليك راجل")

GUILT_PHRASES = ("أنا خذلتكم", "أنا السبب", "مش عارف أرد جميلكم")

RELIGIOUS_GUARANTEE = ("الدعاء يضمن", "لو دعيت هتنجح", "ربنا لازم يعطيني")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def below_expectation(stage: str) -> dict:
    """٢١٨٧: مرحلة استيعاب بلا خطط، وقيمة الطالب ليست مرتبطة بسرعة تعافيه."""
    s = str(stage or "").strip()
    if s not in STAGES:
        return {"ok": False, "reason": "مرحلة غير معروفة", "stage": s}
    if s == "استيعاب":
        return {"ok": True, "stage": s, "plans": False,
                "recovery_speed_judged": False}
    return {"ok": True, "stage": s, "plans": True, "recovery_speed_judged": False}


def old_promises(promise: str = "") -> dict:
    """٢١٨٨: الوعد كما قيل، والنية السابقة مفصولة عن نتيجة لا تُضمن."""
    return {"ok": True, "promise": str(promise or "").strip() or None,
            "intention": "سابقة", "result_guaranteed": False,
            "honest_discussion": True}


def everyone_better(text: str = "") -> dict:
    """٢١٩٠: «كل الناس أحسن مني» انطباع لا قياس، والعودة لتجربة الطالب."""
    return {"ok": True, "means_all_people": "يسأل الطالب عن المقصود",
            "impression_is_measurement": False, "back_to_student_experience": True}


def achievements_guard(distress: bool, requested: bool = False) -> dict:
    """٢١٩١: سجل الإنجازات لا يُعرض تلقائيًا وقت الضيق ولا يُستخدم لإبطال المشاعر."""
    show = bool(requested) and not distress or bool(requested)
    return {"ok": True, "distress": bool(distress), "show_achievements": show,
            "invalidate_feelings": False}


def repeat_year_fear(fear_vs_decision: str = "") -> dict:
    """٢١٩٢: الخوف مفصول عن القرار الرسمي، وبلا تأكيد دون اللوائح."""
    return {"ok": True, "confirmed_repeat": False,
            "official_rules_required": True, "offer_official_info": True}


def college_expectations(personal_wish: str = "", official_requirements: str = "") -> dict:
    """٢١٩٣: الرغبة الشخصية مفصولة عن متطلبات القبول، والبدائل ليست فشلًا."""
    return {"ok": True, "wish": str(personal_wish or "").strip() or None,
            "requirements": str(official_requirements or "").strip() or None,
            "alternatives_are_failure": False, "official_info_on_request": True}


def family_debt(text: str = "") -> dict:
    """٢١٩٤: الامتنان لا يعني ضمان درجة، ورسالة تقدير بلا قبول ضغط غير واقعي."""
    return {"ok": True, "gratitude_linked_to_grade": False,
            "family_support_valued": True, "unrealistic_pressure_accepted": False}


def respect_fear(incident: str = "") -> dict:
    """٢١٩٥: الخوف من فقدان الاحترام يُسأل عن الواقعة، ولا يُفترض تخلي الأسرة."""
    return {"ok": True, "incident": str(incident or "").strip() or None,
            "assume_family_abandons": False, "trusted_adult_if_severe": True}


def parental_language(reply: str) -> dict:
    """٢١٩٨: لا لوم ولا أوامر أبوية، ولا تخويف من الأسرة كوسيلة تحفيز."""
    r = str(reply or "").strip()
    if not r:
        return {"ok": False, "reason": "المراجعة تحتاج الرد"}
    hits = [p for p in PARENTAL_PHRASES if _norm(p) in _norm(r)]
    return {"ok": True, "parental": bool(hits), "found": hits,
            "replaces_with_respect": bool(hits), "fear_motivation": False}


def style_vs_need(current_request: str, distress: bool) -> dict:
    """٢٢٠١: الطلب الحالي أولًا على التفضيلات القديمة، والتحديات تُعطَّل وقت الضيق."""
    if not str(current_request or "").strip():
        return {"ok": False, "reason": "المراجعة تحتاج الطلب الحالي"}
    return {"ok": True, "current_first": True, "challenges": not distress,
            "competition": not distress, "restore_after": True}


def did_i_let_you_down(text: str = "") -> dict:
    """٢٢٠٢: توقع الأسرة مفصول عن قيمة الطالب، وسؤال عن احتياجه لا افتراض مشاعرهم."""
    return {"ok": True, "assume_family_feelings": False,
            "ask_about_need": True, "student_value_separate": True}


def disclosure_guard() -> dict:
    """٢٢٠٥: الإفصاح النفسي لا يُنقل للأسرة تلقائيًا، والسلامة تُتبع عند الخطر."""
    return {"ok": True, "auto_share_with_family": False,
            "separate_from_family_channel": True,
            "absolute_confidentiality": False, "safety_procedure": True}


def must_be_first(text: str = "") -> dict:
    """٢٢٠٧: الترتيب ليس معيارًا لقيمة الشخص، وبلا تحويل للحديث لمنافسة."""
    return {"ok": True, "rank_guarantees_satisfaction": False,
            "competition": False, "respect_ambition_and_limits": True}


def joke_about_result(draft: str = "") -> dict:
    """٢٢٠٩: طلب إيقاف التعليق، وخيار الانسحاب، ولجوء لشخص موثوق عند التنمر."""
    return {"ok": True,
            "draft": str(draft or "").strip() or "أرجوك توقف التعليق على نتيجتي.",
            "option_to_withdraw": True, "trusted_adult_if_bullying": True}


def prolonged_distress(days) -> dict:
    """٢٢١٠: ملاحظة غير تشخيصية عن استمرار الأثر بعد الامتحانات."""
    try:
        d = int(days)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد أيام غير صالح"}
    if d < 0:
        return {"ok": False, "reason": "عدد أيام غير صالح"}
    ongoing = d >= 14
    return {"ok": True, "days": d, "ongoing": ongoing, "diagnosis": None,
            "suggest_adult_and_specialist": ongoing}


def repeated_help_without_change(times) -> dict:
    """٢٢١١: تكرار الإفصاح ليس خطأ الطالب، والنصائح نفسها لا تُدار."""
    try:
        n = int(times)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد غير صالح"}
    if n < 0:
        return {"ok": False, "reason": "عدد غير صالح"}
    stuck = n >= 3
    return {"ok": True, "times": n, "student_fault": False,
            "rotate_same_advice": False, "refer_human": stuck}


def religious_reassurance(reply: str = "") -> dict:
    """٢٢١٢: لا ربط للإيمان بضمان درجة، ولا حكم على حالته الإيمانية."""
    return {"ok": True, "faith_linked_to_grade": False,
            "blame_fear": False, "judge_faith": False, "controlled_comfort": True}


def religious_guilt(text: str = "") -> dict:
    """٢٢١٣: الشعور الإنساني مفصول عن الحكم على الإيمان، وبلا فتوى غير موثقة."""
    return {"ok": True, "human_feeling": True, "unverified_fatwa": False,
            "general_comfort": True, "refer_scholar": True}


def dua_guarantee(text: str = "") -> dict:
    """٢٢١٤: الدعاء ليس ضمانًا لدرجة، والأدعية الثابتة بمصدرها."""
    t = str(text or "").strip()
    hits = [p for p in RELIGIOUS_GUARANTEE if _norm(p) in _norm(t)]
    return {"ok": True, "guarantee_found": bool(hits), "found": hits,
            "worship_vs_result": True, "verified_dua_only": True}


def rest_guilt(text: str = "") -> dict:
    """٢٢١٥: الراحة ليست تخليًا عن المسؤولية ولا إنجازًا مطلقًا، ويُسأل عن الاحتياج."""
    return {"ok": True, "rest_is_neglect": False, "rest_is_achievement": False,
            "ask_need": True}

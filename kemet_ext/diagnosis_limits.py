"""حدود التشخيص: «مش كفاية أحكم»، نقص الإجابة، وضوح الصورة، اكتمال السياق، العوامل خارج السجل،
الصحيح لكن الناقص، نقص المعلومة مقابل سوء الاستنتاج، الخطأ البسيط وانعدام المعرفة، حدود ما يعرفه
البوت، والتصريح بالنقص الجوهري.

بنود دفعة ١٤ جيميناي (high): ١٧٧٩–١٧٩٨.
"""
from __future__ import annotations

import re

INSUFFICIENT = "مش كفاية أحكم"

EXTERNAL_FACTORS = ("قلة النوم", "إجهاد", "تغير المنظومة", "ظرف صحي", "ضغط نفسي")

EXTERNAL_KEYWORDS = ("نوم", "تعب", "اجهاد", "منظومة", "صحي", "نفسي", "ارهاق", "مرض")

ERROR_CAUSES = ("نقص معلومة", "سوء استنتاج")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def can_judge(sample: int, min_sample: int = 20) -> dict:
    """١٧٧٩: عند قلة البيانات يُصرّح بعدم كفايتها للحكم."""
    try:
        n = int(sample)
        m = int(min_sample)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد غير صالح"}
    if n < 0 or m <= 0:
        return {"ok": False, "reason": "عدد غير صالح"}
    enough = n >= m
    return {"ok": True, "enough": enough, "statement": None if enough else INSUFFICIENT,
            "needed": max(0, m - n)}


def answer_completeness(answer: str, required_parts: list) -> dict:
    """١٧٨٠: الإجابة المبتورة لا تُشخَّص قبل استكمالها."""
    a = str(answer or "").strip()
    if not a:
        return {"ok": False, "reason": "لا إجابة بلا نص"}
    req = [str(r).strip() for r in (required_parts or []) if str(r).strip()]
    if not req:
        return {"ok": False, "reason": "لا عناصر مطلوبة محددة"}
    missing = [r for r in req if _norm(r) not in _norm(a)]
    return {"ok": True, "complete": not missing, "missing": missing,
            "judge": not missing}


def image_clarity(readable: bool, issues: list = None) -> dict:
    """١٧٨١: الصورة غير الواضحة لا يُبنى عليها حكم."""
    problems = [str(i).strip() for i in (issues or []) if str(i).strip()]
    if readable and not problems:
        return {"ok": True, "judge": True, "reshoot": False}
    return {"ok": True, "judge": False, "reshoot": True, "issues": problems}


def context_complete(question_text: str = "", data: list = None) -> dict:
    """١٧٨٣: الإجابة بلا نص السؤال أو معطياته لا تُقيَّم بدقة."""
    has_q = bool(str(question_text or "").strip())
    has_data = bool([d for d in (data or []) if str(d).strip()])
    return {"ok": True, "complete": has_q and has_data,
            "missing": [k for k, v in (("نص السؤال", has_q), ("المعطيات", has_data)) if not v]}


def external_factor(note: str = "") -> dict:
    """١٧٨٨: البوت يقرأ السجل فقط، والعوامل الخارجية تُذكر لا تُحسب."""
    n = str(note or "").strip()
    note_norm = _norm(n)
    matched = [f for f in EXTERNAL_FACTORS if _norm(f) in note_norm]
    matched += [k for k in EXTERNAL_KEYWORDS if _norm(k) in note_norm and k not in matched]
    return {"ok": True, "note": n or None, "recognised": matched,
            "counts_in_record": False,
            "notice": "البوت يقرأ الأداء المسجل فقط، لا ظروفك اليومية"}


def right_but_incomplete(statement_correct: bool, meets_requirements: bool) -> dict:
    """١٧٩٠: عبارة صحيحة في ذاتها لكنها لا تستوفي المطلوب."""
    if not statement_correct:
        return {"ok": True, "kind": "خطأ", "partial_credit_hint": False}
    if meets_requirements:
        return {"ok": True, "kind": "إجابة مستوفية", "partial_credit_hint": False}
    return {"ok": True, "kind": "صحيح لكن ناقص", "partial_credit_hint": True,
            "text": "العبارة صحيحة في ذاتها لكنها ناقصة كإجابة كاملة"}


def error_cause(studied_before: bool, reasoning_error: bool) -> dict:
    """١٧٩٣: نقص المعلومة ليس سوء استنتاج."""
    if not studied_before:
        return {"ok": True, "cause": "نقص معلومة", "treat_as_new_lesson": True,
                "treat_as_failure": False}
    if reasoning_error:
        return {"ok": True, "cause": "سوء استنتاج", "treat_as_new_lesson": False,
                "treat_as_failure": False}
    return {"ok": True, "cause": "غير محدد", "treat_as_new_lesson": False,
            "treat_as_failure": False}


def simple_error_effect(knows_idea: bool, error_kind: str) -> dict:
    """١٧٩٦: خطأ بسيط قد يعطي نفس أثر انعدام المعرفة في النتيجة."""
    k = str(error_kind or "").strip()
    if k not in ERROR_CAUSES:
        return {"ok": False, "reason": "سبب خطأ غير معروف", "kind": k}
    same_effect = not knows_idea or k == "نقص معلومة"
    return {"ok": True, "knows_idea": bool(knows_idea), "cause": k,
            "same_result_as_ignorance": same_effect,
            "fix_the_cause": True}


def bot_limits() -> dict:
    """١٧٩٧: رسالة شفافة بما يرصده البوت وما يخرج عن نطاقه."""
    inside = ["سجل إجاباتك", "دقة كل باب", "أنماط الأخطاء المتكررة", "أثر المراجعة"]
    outside = ["ظروفك اليومية", "تغير المنهج", "صعوبة أسئلة الامتحان الفعلية", "تقدير المدرس"]
    return {"ok": True, "inside": inside, "outside": outside, "explicit": True}


def insufficiency_notice(evidence_count: int, threshold: int = 5) -> dict:
    """١٧٩٨: التصريح الصريح بالنقص بلا تكلف أو تخمين."""
    try:
        n = int(evidence_count)
        t = int(threshold)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد غير صالح"}
    if t <= 0:
        return {"ok": False, "reason": "حد غير صالح"}
    short = n < t
    return {"ok": True, "insufficient": short, "statement": INSUFFICIENT if short else None,
            "guess": False, "needed": max(0, t - n)}

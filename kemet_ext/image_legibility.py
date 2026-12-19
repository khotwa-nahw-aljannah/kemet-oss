"""صدق قراءة الصور: التصريح بعدم الوضوح بدل التخمين، فصل المقروء عن غير المقروء، طلب إعادة تصوير،
الامتناع عن الحساب على رمز غير واضح، العنصر الجوهري مقابل التفاصيل، الصورة التي تشتت، حدود التشبيه،
الصورة المجتزأة، الرسم المبسط مقابل التطبيقي، وتدوير زاوية النظر.

بنود دفعة ١٧ جيميناي (high): ٢٢١٢–٢٢٧٢. البند ٢٢١٢ (حفظ مسألة الرسم) يغطيه
`visual_math.save_review_drawing`، والباقي هنا.
"""
from __future__ import annotations

import re

REFUSAL_NEEDS = ("إعادة تصوير أوضح", "كتابة الجزء الغامض نصًا")

CLEAR_MARKERS = ("المتن", "العنوان", "الأرقام الكبيرة", "الرسم العام")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def honest_refusal(unclear_part: str, what_needed: str = "") -> dict:
    """٢٢٣٣ وأخواتها: يقول بوضوح إنه لا يقرأ، ويسمّي الجزء الغامض تحديدًا."""
    part = str(unclear_part or "").strip()
    if not part:
        return {"ok": False, "reason": "الرفض يحتاج تحديد الجزء غير الواضح"}
    return {"ok": True, "cannot_read": True, "unclear_part": part,
            "needed": str(what_needed or "").strip() or REFUSAL_NEEDS[0],
            "guess": False, "no_invention": True}


def split_clear_and_unclear(clear_parts, unclear_parts) -> dict:
    """٢٢٣٤ / ٢٢٤٣ / ٢٢٦٥: ما قُرئ بيقين مفصول عمّا هو غامض، وإعادة تصوير الغامض فقط."""
    clear = [str(c).strip() for c in (clear_parts or []) if str(c).strip()]
    unclear = [str(u).strip() for u in (unclear_parts or []) if str(u).strip()]
    if not clear and not unclear:
        return {"ok": False, "reason": "الفصل يحتاج ما قُرئ وما لم يُقرأ"}
    return {"ok": True, "clear": clear, "unclear": unclear,
            "retake_only_unclear": bool(unclear), "full_judgement": not unclear}


def retake_instructions(problem: str, fix: str = "") -> dict:
    """٢٢٣٥ / ٢٢٤٨ / ٢٢٦٢ / ٢٢٦٧: مكان الخلل بدقة وكيفية إعادة التصوير."""
    p = str(problem or "").strip()
    if not p:
        return {"ok": False, "reason": "الإرشاد يحتاج وصف الخلل"}
    return {"ok": True, "problem": p, "fix": str(fix or "").strip() or None,
            "ask_retake": True}


def no_guess_math(symbol: str, confirm_by: str = "نصًا") -> dict:
    """٢٢٣٦ / ٢٢٥٥ / ٢٢٦٣: يتوقف عن الحساب حتى يُؤكَّد الرمز."""
    s = str(symbol or "").strip()
    if not s:
        return {"ok": False, "reason": "التوقف يحتاج الرمز غير الواضح"}
    return {"ok": True, "symbol": s, "stop_calculation": True,
            "confirm_by": str(confirm_by or "").strip() or "نصًا"}


def core_vs_detail(core: str, details=None) -> dict:
    """٢٢١٣: العنصر الذي يخدم الفكرة، والتفاصيل الجانبية مفصولة عنه."""
    c = str(core or "").strip()
    if not c:
        return {"ok": False, "reason": "التمييز يحتاج العنصر الجوهري"}
    side = [str(d).strip() for d in (details or []) if str(d).strip()]
    return {"ok": True, "core": c, "side_details": side, "idea_first": True}


def image_usefulness(clarity: str, question: str = "", fallback: str = "") -> dict:
    """٢٢١٤ / ٢٢١٦: هل الصورة توضح أم تشتت، واقتراح شرح نصي أو مثال أبسط."""
    c = str(clarity or "").strip()
    if c not in ("واضحة", "ملتبسة", "مشتتة"):
        return {"ok": False, "reason": "التقييم يحتاج وضوحًا أو لبسًا أو تشتيتًا"}
    return {"ok": True, "clarity": c, "question": str(question or "").strip() or None,
            "use_image": c == "واضحة",
            "offer_text_explanation": c != "واضحة",
            "fallback": str(fallback or "").strip() or ("شرح نصي مباشر" if c != "واضحة" else None)}


def analogy_limits(point: str, overreach: str = "") -> dict:
    """٢٢١٥ / ٢٢٢٧: موضع التشابه الصحيح، وتحذير من سحب التشبيه إلى ما وراءه."""
    p = str(point or "").strip()
    if not p:
        return {"ok": False, "reason": "التشبيه يحتاج موضع التشابه"}
    return {"ok": True, "similarity": p,
            "overreach": str(overreach or "").strip() or None,
            "warn_beyond": True, "ask_distinguishing_mark": True}


def cropped_warning(visible: str, missing: str) -> dict:
    """٢٢٢٣ / ٢٢٣٨ / ٢٢٤٩ / ٢٢٥٤: الصورة جزء مقطوع، فلا جزم ولا إجابة مبتورة."""
    v, m = str(visible or "").strip(), str(missing or "").strip()
    if not v or not m:
        return {"ok": False, "reason": "التنبيه يحتاج الظاهر والناقص"}
    return {"ok": True, "visible": v, "missing": m, "partial_answer": False,
            "ask_context": True, "wait": True}


def same_idea_levels(simple: str, applied: str) -> dict:
    """٢٢٢٤: الرسم التطبيقي هو الفكرة المبسطة مع معطيات محددة."""
    a, b = str(simple or "").strip(), str(applied or "").strip()
    if not a or not b:
        return {"ok": False, "reason": "المقارنة تحتاج رسمين"}
    return {"ok": True, "simple": a, "applied": b, "same_idea": True,
            "added_givens": True}


def rotate_view(question: str) -> dict:
    """٢٢٣١: سؤال يختبر الفكرة بعد تغيير زاوية النظر أو الاتجاه."""
    q = str(question or "").strip()
    if not q:
        return {"ok": False, "reason": "التدوير يحتاج سؤالًا"}
    return {"ok": True, "question": q, "change_view": True, "not_memorisation": True}

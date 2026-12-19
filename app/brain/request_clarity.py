"""مراجع غموض صيغة المطلوب (حصاد ChatGPT #2643).

المشكلة: الطالب يطلب حاجة، والموديل يخلط بين **المطلوب إثباته** و**المطلوب
تفسيره** أو **حسابه**. الحل: تحليل صيغة الطلب، ولو فيه أكتر من فعل مطلوب أو
فعل من غير متعلقه، سطر نظام بيقول للموديل يسأل بدل ما يخلط.
"""
from __future__ import annotations

import re

ACTIONS = {
    "إثبات": ("أثبت", "اثبت", "برهن", "برهان"),
    "تفسير": ("اشرح", "فسر", "فسّر", "وضح", "علل"),
    "حساب": ("احسب", "احسبلي", "اوجد", "أوجد", "كم"),
    "مقارنة": ("قارن", "الفرق بين", "فرق بين"),
    "تعريف": ("عرّف", "عرف", "ما هو", "ما هي", "إيه هو", "ايه هو"),
    "تعداد": ("اذكر", "عدّد", "عدد", "اذكرلي"),
    "إعراب": ("أعرب", "اعرب", "إعراب"),
    "رسم": ("ارسم", "أرسم", "ارسملي"),
}

NEEDS = {
    "حساب": "تعبير أو أرقام",
    "مقارنة": "طرفين",
    "إثبات": "دعوى أو معطى",
    "إعراب": "جملة",
    "رسم": "دالة أو بيانات",
}

NUMBER = re.compile(r"\d|[٠-٩]")


class ClarityError(ValueError):
    """مدخلات ناقصة."""


def actions_in(question: str) -> list[str]:
    """الأفعال المطلوبة في السؤال بترتيب ظهورها."""
    body = str(question or "")
    found: list[tuple[int, str]] = []
    for action, words in ACTIONS.items():
        for word in words:
            index = body.find(word)
            if index >= 0:
                found.append((index, action))
                break
    ordered: list[str] = []
    for _index, action in sorted(found):
        if action not in ordered:
            ordered.append(action)
    return ordered


def analyse(question: str) -> dict:
    """تحليل الطلب: الأفعال، والناقص، وهل هو غامض."""
    body = str(question or "").strip()
    if not body:
        raise ClarityError("مفيش سؤال")
    actions = actions_in(body)
    missing: list[str] = []
    if "حساب" in actions and not NUMBER.search(body):
        missing.append("حساب")
    if "مقارنة" in actions and not re.search(r"\sو\s|بين .+ و", body):
        missing.append("مقارنة")
    if "إعراب" in actions and len(body.split()) < 2:
        missing.append("إعراب")
    return {"actions": actions, "missing": missing,
            "ambiguous": len(actions) > 1 or bool(missing), "question": body}


def hint_for(question: str) -> str:
    """سطر نظام للموديل — فاضي لو الطلب واضح."""
    try:
        info = analyse(question)
    except ClarityError:
        return ""
    if not info["ambiguous"]:
        return ""
    parts: list[str] = []
    if len(info["actions"]) > 1:
        parts.append("الطلب فيه أكتر من مطلوب: " + "، ".join(info["actions"]) +
                     " — افصل كل مطلوب وابدأ بالأول، وماتخلطش شرح بحساب بحجة.")
    for action in info["missing"]:
        parts.append(f"«{action}» مطلوب من غير متعلقه ({NEEDS.get(action, 'المطلوب')}) — "
                     f"اسأل الطالب عنه في سطر واحد قبل ما تجاوب.")
    return "\n".join(parts)

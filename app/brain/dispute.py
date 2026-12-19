"""فك الاشتباك: الطالب مصمم على إجابة غلط، والحوار بيتحوّل لمعركة.

المشكلة: الطالب يقول «إنت غلط» أو «أنا متأكد إن الإجابة كذا»، والموديل يرد
بشرح أطول بنفس الطريقة — فالطالب يزيد إصرار والموديل يزيد كلام.

القاعدة اللي البند بيطلبها: مفيش جدال شخصي. مثال مضاد واحد بسيط، وتحديد
نقطة الخلاف في سطر، وبعدها مساحة للطالب يراجع من غير إحراج.

الفحص نصي وبسيط عن قصد: بنمسك الصيغ اللي فيها اعتراض مباشر على كلام كيميت
أو إصرار على صحة كلام الطالب. مش بنحكم مين صح — ده شغل الرد نفسه.
"""

from __future__ import annotations

import re

# اعتراض مباشر على كلام كيميت.
CONTRADICTION = (
    r"إنت\s*غلط",
    r"انت\s*غلط",
    r"كلامك\s*(?:غلط|مش\s*صح)",
    r"ردك\s*(?:غلط|مش\s*صح)",
    r"إنت\s*مش\s*صح",
    r"انت\s*مش\s*صح",
    r"غلط\s*يا\s*كيميت",
)

# إصرار الطالب على صحة كلامه.
INSISTENCE = (
    r"أنا\s*متأكد",
    r"انا\s*متاكد",
    r"أنا\s*واثق",
    r"انا\s*واثق",
    r"أنا\s*صح",
    r"انا\s*صح",
    r"مستحيل\s*(?:تكون|يبقى)",
)

_COMPILED = tuple(re.compile(pattern) for pattern in CONTRADICTION + INSISTENCE)

HINT = (
    "الطالب مصمم إن كلامه صح. ممنوع الجدال: مثال مضاد واحد قصير (رقم أو حالة "
    "تانية توضّح الفرق)، وحدّد نقطة الخلاف في سطر واحد بس، وسيب له مساحة "
    "يراجع من غير إحراج. ممنوع تكرر نفس الشرح أو تطوّل الرد."
)


def signals(text: str | None) -> list[str]:
    """العبارات اللي فيها اعتراض أو إصرار، من غير تكرار."""
    body = str(text or "")
    found: list[str] = []
    for pattern in _COMPILED:
        for match in pattern.finditer(body):
            phrase = " ".join(match.group(0).split())
            if phrase and phrase not in found:
                found.append(phrase)
    return found


def is_dispute(text: str | None) -> bool:
    return bool(signals(text))


def hint_for(text: str | None) -> str:
    """سطر نظام بيتحط قبل الرد لو الكلام فيه اشتباك، وإلا فاضي."""
    return HINT if is_dispute(text) else ""

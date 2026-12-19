"""حقائق عن أحمد مثبتة عندنا — أي بند ذاكرة يخالفها بيترفض قبل ما يتخزن.

ذاكرة فيها معلومة غلط أخطر من ذاكرة فاضية: المعلومة الغلط بتطلع في الإجابات
وبتبان كأنها من كلامه. فالسنة الدراسية والمسار ليهم مصدر واحد: الملف الشخصي.
"""
from __future__ import annotations

import re

# المصدر: ملف المستخدم (المهمة الأساسية — تالتة ثانوي أزهر، دفعة ٢٠٢٧).
AUTHORITATIVE = {
    "study_year": "تالتة ثانوي أزهر",
    "cohort": "٢٠٢٧",
}

# كل صيغة بتقول سنة تانية غير المسجّل عندنا.
_OTHER_YEARS = (
    "اولي ثانوي", "أولى ثانوي", "اولى ثانوية", "أولى ثانوية",
    "تانية ثانوي", "ثانية ثانوي", "ثانية ثانوية", "تانية ثانوية",
)
# ملاحظة مهمة: «ثالثة ثانوي» و«ثالثة ثانوية» مش سنة غلط — دي نفس «تالتة ثانوي»
# بالفصحى، وكانت بتترفض بالغلط فبترفض كلام أحمد الصح عن نفسه. اللي غلط هو
# أولى وتانية بس، أو دفعة مش ٢٠٢٧.


# الأرقام العربية الهندية → اللاتينية، عشان البحث عن سنة يشتغل على الصيغتين.
_DIGIT_MAP = {ord(a): b for a, b in zip("٠١٢٣٤٥٦٧٨٩", "0123456789")}


def _normalise(text: str) -> str:
    from app.memory_repository import normalise_memory_text

    return normalise_memory_text(text)


def conflicting_claim(content: str) -> str | None:
    """رسالة رفض عربية لو البند بيقول سنة دراسية غير المسجّلة، وإلا None."""
    normalised = _normalise(content)
    if "ثانوي" not in normalised and "ثانويه" not in normalised:
        return None
    for phrase in _OTHER_YEARS:
        if _normalise(phrase) in normalised:
            return (
                "البند ده بيقول سنة دراسية غير المسجّلة عندنا "
                f"({AUTHORITATIVE['study_year']} — دفعة {AUTHORITATIVE['cohort']}). "
                "راجع المعلومة قبل ما تتخزن."
            )
    # الأرقام العربية الهندية (٢٠٢٥) كانت بتعدّي من غير ما تتشال، لأن النمط
    # القديم كان بيدوّر على 0-9 بس. بنوحّد الأرقام الأول، وبنربط السنة بكلمة
    # «دفعة» عشان «مسألة من امتحان ٢٠٢٤» ما تترفضش بالغلط.
    ascii_digits = content.translate(_DIGIT_MAP)
    if re.search(r"(?:دفعة|دفعه)\s*(?:٢٠٢[0-6]|202[0-6])", content) or re.search(
        r"(?:دفعة|دفعه)\s*202[0-6]", ascii_digits
    ):
        return (
            "البند ده بيقول دفعة غير المسجّلة عندنا "
            f"(دفعة {AUTHORITATIVE['cohort']})."
        )
    return None

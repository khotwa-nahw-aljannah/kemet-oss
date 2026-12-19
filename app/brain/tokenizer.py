"""تقدير التوكنز حسب نوع الحرف: العربي أغلى من الإنجليزي، والفرق كبير.

المشكلة اللي الملف ده بيصلّحها: التقدير القديم كان `len(text)/3` على كل حاجة.
العربي بيتوكنّز أسوأ بكتير لكل حرف من اللاتيني في كل التوكنيزرات تقريبًا،
فالتقدير القديم كان بيقلّل استهلاك السؤال العربي بضعفين تقريبًا — يعني سقف
٦٠٠٠ كان بيسمح بـ١٢ ألف توكن حقيقي.

مفيش tokenizer في المشروع (مش عايزين dependency جديدة على السيرفر)، فالتقدير
هنا **متحفظ**: بنحسب كل فئة حروف بنسبتها، وبناخد سقف الناتج. الأرقام تقديرية
ومكتوب ده صريح — الحماية الحقيقية إن السقف بيتحسب بيه مع هامش أمان.
"""

from __future__ import annotations

import math

# حرف لكل توكن. العربي متحفظ عن قصد (الأسوأ بيوصل لأقل من كده).
ARABIC_CHARS_PER_TOKEN = 1.5
LATIN_CHARS_PER_TOKEN = 4.0
DIGIT_CHARS_PER_TOKEN = 3.0
OTHER_CHARS_PER_TOKEN = 2.0


def _classify(char: str) -> str:
    code = ord(char)
    if 0x0600 <= code <= 0x06FF or 0x0750 <= code <= 0x077F or 0xFB50 <= code <= 0xFEFF:
        return "arabic"
    if char.isdigit():
        return "digit"
    if ("a" <= char.lower() <= "z"):
        return "latin"
    if char.isspace():
        return "space"
    return "other"


def estimate(text: str | None) -> int:
    """تقدير متحفظ لعدد التوكنز، لكل فئة حروف بنسبتها."""
    body = str(text or "")
    if not body:
        return 0
    counts = {"arabic": 0, "latin": 0, "digit": 0, "other": 0}
    for char in body:
        kind = _classify(char)
        if kind == "space":
            continue
        counts[kind] += 1
    total = (
        counts["arabic"] / ARABIC_CHARS_PER_TOKEN
        + counts["latin"] / LATIN_CHARS_PER_TOKEN
        + counts["digit"] / DIGIT_CHARS_PER_TOKEN
        + counts["other"] / OTHER_CHARS_PER_TOKEN
    )
    # +1 لكل سطر: كل سطر جديد بيكلّف توكن فاصل على الأقل.
    return int(math.ceil(total)) + body.count("\n")


def ratio_note() -> str:
    return (f"عربي ~١ توكن لكل {ARABIC_CHARS_PER_TOKEN} حرف، "
            f"لاتيني ~١ لكل {LATIN_CHARS_PER_TOKEN}")

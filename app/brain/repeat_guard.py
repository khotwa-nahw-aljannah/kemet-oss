"""«آخر كلمة»: مفيش حلقة إعادة بعد ما الشرح اتقال.

المشكلة: الطالب يكرر نفس الاعتراض بعد التوضيح، والموديل يعيد نفس الشرح بنفس
الطول — فيلفّوا في حلقة. القاعدة: توضيح واحد كامل، وبعد كده جملة قصيرة
وخطوة عملية واحدة.

مفيش حالة مخزّنة هنا: الواجهة بتبعت آخر كام رسالة من الطالب مع الطلب، والفحص
بيتشابه النص (تشابه حرفي عالي أو علامات اعتراض متكررة). مفيش تخزين ومفيش
تخمين لمين قال إيه.
"""

from __future__ import annotations

import difflib
import re

SIMILAR_ENOUGH = 0.82
LOOKBACK = 3

# علامات إن الكلام اعتراض متكرر مش سؤال جديد.
OBJECTION_MARKERS = (
    "مش فاهم", "مش مقتنع", "قلت لك", "تاني", "برضو", "لسه", "ليه بس",
    "مش كده", "غلط", "أكد لي", "اكد لي",
)

HINT = (
    "الطالب بيكرر نفس الكلام بعد ما اتشرح. متعيدش الشرح: جملة واحدة قصيرة "
    "بنفس الجواب، وبعدها خطوة عملية واحدة يعملها، واقترح إنك توريه مثال أو "
    "تسأله سؤال محدد. ممنوع تفتح شرح جديد."
)


def _normalise(text: str) -> str:
    body = re.sub(r"[^\w\s]", " ", str(text or ""))
    return " ".join(body.split()).strip()


def similarity(left: str, right: str) -> float:
    a, b = _normalise(left), _normalise(right)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def is_repeat(text: str | None, previous: list[str] | None) -> bool:
    """الكلام الحالي تكرار لكلام سابق (تشابه عالي أو نفس الاعتراض)؟"""
    current = _normalise(text or "")
    if not current:
        return False
    for item in list(previous or [])[-LOOKBACK:]:
        if similarity(current, item) >= SIMILAR_ENOUGH:
            return True
    return False


def hint_for(text: str | None, previous: list[str] | None) -> str:
    """سطر نظام لو ده تكرار، وإلا فاضي."""
    return HINT if is_repeat(text, previous) else ""

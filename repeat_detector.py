"""كاشف الحلقة: نفس السؤال ٥ مرات ورا بعض = رد سطر واحد بدل ٥ نداءات.

المشكلة: «مش فاهم» مكررة أو إعادة إرسال بسبب الشبكة بتخلي الوكيل يعيد نفس
الشغل. الخمسة نداءات بتحرق حصة اليوم في دقيقة.

القاعدة هنا حتمية ومحلية: لو آخر ٤ أسئلة (من تاريخ المحادثة) متطابقة مع
السؤال الحالي بعد التطبيع، بنرد سطر واحد من غير ما نلمس الموديل.
"""

from __future__ import annotations

import re

STREAK = 5
LOOKBACK = STREAK - 1

LINE = (
    "السؤال ده اتكرر خمس مرات — مفيش رد جديد عندي عليه. "
    "قوللي إيه اللي مش واضح بالظبط: المطلوب، ولا الخطوة اللي وقفت عندها، "
    "وأنا أكمّل من هناك."
)


def _normalise(value) -> str:
    body = str(value or "")
    body = re.sub(r"[^\w\s]", " ", body)
    return " ".join(body.split()).strip().lower()


def _text_of(item) -> str:
    if isinstance(item, dict):
        return str(item.get("text") or item.get("content") or item.get("message") or "")
    return str(item or "")


def is_stuck(history, question) -> bool:
    """آخر ٤ أسئلة من المستخدم زي السؤال الحالي؟ (مش بنعد رسايل الوكيل)."""
    target = _normalise(question)
    if not target:
        return False
    asked = []
    for item in reversed(list(history or [])):
        if isinstance(item, dict) and item.get("role") not in (None, "user"):
            continue
        body = _normalise(_text_of(item))
        if not body:
            continue
        asked.append(body)
        if len(asked) >= LOOKBACK:
            break
    if len(asked) < LOOKBACK:
        return False
    return all(body == target for body in asked)

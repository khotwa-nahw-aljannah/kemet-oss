"""حارس السعر: مفيش رقم من غير مصدر، ومفيش تخمين عملة.

المشكلة (من اللقطة الأساسية): الموديل قال سعر من دمّه على أسئلة الاشتراكات
والباقات. السعر معلومة متغيّرة، وتخمينه بيخلي الطالب يدفع على أساس غلط.

القاعدة: سؤال سعر = ممنوع رقم إلا من نتيجة بحث موثوقة في نفس الطلب. لو مفيش
نتيجة، الرد بيقول إنه مش عارف السعر دلوقتي وإن الأسعار بتتغير.
"""

from __future__ import annotations

import re

PRICE_WORDS = (
    r"سعر", r"أسعار", r"بكام", r"بكم", r"تكلفة", r"ثمن", r"اشتراك",
    r"باقة", r"عرض\s*سعر", r"price", r"cost", r"how\s*much", r"subscription",
)

_COMPILED = tuple(re.compile(pattern) for pattern in PRICE_WORDS)

HINT = (
    "ده سؤال سعر. ممنوع رقم من دمّك: مفيش سعر إلا لو نتيجة بحث موثوقة رجّعت "
    "السعر في نفس الطلب. لو مفيش نتيجة، قول: مش عارف السعر دلوقتي — الأسعار "
    "بتتغير، وتقدر تتأكد من الموقع الرسمي. ممنوع تخمين رقم أو عملة أو باقة."
)


def is_price_question(text: str | None) -> bool:
    body = str(text or "")
    if not body.strip():
        return False
    return any(pattern.search(body) for pattern in _COMPILED)


def hint_for(text: str | None) -> str:
    return HINT if is_price_question(text) else ""

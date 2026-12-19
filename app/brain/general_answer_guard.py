"""جواب «من معرفتي العامة» بيقول الحقيقة المسؤول عنها وبس.

١٧ ديسمبر ٢٠٢٦: ٤ من ١٣ جواب عملة على المسار الموسوم كانت بتخترع:
«1 يين = 100 فا»، «1 ينا ≈ ٢٠ جنيه مصري»، «1 يوا = 0.01 من الين».
الوسم «من معرفتي العامة» بيسمح بالجواب، مش بالزينة. وسعر صرف مخترع طالب
ممكن يتصرف على أساسه.
"""
from __future__ import annotations

import re

NUMBERS = re.compile(r"[0-9\u0660-\u0669]")
INVENTED = ("=", "≈", "~", "يعادل", "يساوي", "مقابل", "تساوي")


def trim(question: str, answer: str) -> str:
    """الجملة اللي بتسمّي الحاجة المطلوبة، من غير أرقام ولا وحدات زيادة."""
    body = str(answer or "").strip()
    if not body:
        return ""
    for sentence in re.split(r"(?<=[.!؟])\s+|\n+", body):
        sentence = sentence.strip()
        if not sentence:
            continue
        if NUMBERS.search(sentence) or any(mark in sentence for mark in INVENTED):
            # الرقم جوه جملة: بنشيل الجزء اللي فيه الرقم ونسيب باقي الجملة.
            parts = [part.strip() for part in re.split(r"[،,]", sentence)]
            clean = [part for part in parts
                     if part and not NUMBERS.search(part)
                     and not any(mark in part for mark in INVENTED)
                     and not ("(" in part and ")" in part)]
            if clean:
                return "، ".join(clean).rstrip("، ") + "."
            continue
        if "(" in sentence and ")" in sentence:
            continue
        return sentence
    first = re.split(r"(?<=[.!؟])\s+|\n+", body)[0].strip()
    return re.sub(r"\s*[\(（][^)）]*[\)）]", "", first).strip()

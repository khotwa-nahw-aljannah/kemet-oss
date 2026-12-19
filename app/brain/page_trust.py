"""ثقة الصفحة: صفحة ممسوحة تتقيّم مرة واحدة، مش جملة جملة.

القياس اليدوي على ٤٠ جملة من الصفحات اللي مفيهاش «(((»: ٣١ تالفة (٧٨٪).
التلف الغالب كلمة واحدة بايظة وسط جملة سليمة — «خرب كان» بدل «خبر كان»،
«1484 من الحجم الكلي» بدل ٨٤٪ — ومفيش قاعدة حروف بتمسكها. الحكم على جملة
واحدة مش ممكن بالموجود؛ الحكم على صفحة ممكن: عيّنة من جملها وعدد اللي
بيعدّي الفحص. الصفحة اللي بتفشل ماتتقتبسش تاني، والرد يبقى «الصفحة دي مش
مقروءة عندي». (قرار الوالد ١٧ ديسمبر ٢٠٢٦.)
"""
from __future__ import annotations

import re

from app.brain import text_quality

MIN_SENTENCES = 3
# كل جملة لازم تعدّي، مش أغلبها. القياس اليدوي على ٤٠ جملة من الصفحات
# «النضيفة»: ٣١ تالفة، والتلف الغالب كلمة واحدة بايظة وسط جملة سليمة.
# نسبة ٦٠٪ كانت بتسيب ٢٣١١ صفحة من ٦٠٠٣ (٣٨٪)، وده رقم متفائل مش دليل.
# بالشرط الكامل: ٥٠٧ صفحات (٨٫٤٪)، ونحو ٢ من ٢٤٨.
MIN_CLEAN_SHARE = 1.0


def sentences(body: str) -> list[str]:
    out: list[str] = []
    for line in str(body or "").splitlines():
        line = line.strip()
        if not line:
            continue
        out.extend(part for part in re.split(r"(?<=[.!?\u061F\u061B])\s+", line)
                   if part.strip())
    return out


def grade(body: str) -> dict:
    """{trusted, sentences, clean, share, why} لصفحة واحدة."""
    spans = [s for s in sentences(body) if len(s) >= text_quality.MIN_SENTENCE_CHARS]
    if len(spans) < MIN_SENTENCES:
        return {"trusted": False, "sentences": len(spans), "clean": 0,
                "share": 0.0, "why": "أقل من ثلاث جمل"}
    clean = sum(1 for s in spans if text_quality.usable(s))
    share = clean / len(spans)
    if share < MIN_CLEAN_SHARE:
        return {"trusted": False, "sentences": len(spans), "clean": clean,
                "share": round(share, 2), "why": "أغلب الجمل تالفة"}
    return {"trusted": True, "sentences": len(spans), "clean": clean,
            "share": round(share, 2), "why": ""}


def trusted(body: str) -> bool:
    return grade(body)["trusted"]

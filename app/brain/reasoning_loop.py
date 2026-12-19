"""كاشف دوران الاستدلال (حصاد ChatGPT #2610).

المشكلة: الموديل يعيد صياغة نفس الحجة مرارًا من غير معلومة جديدة، فيطول الرد
من غير فايدة. الحل: قياس حتمي على جمل الرد — تشابه عالي مع جملة سابقة، أو جمل
متتالية مابتضيفش ولا كلمة محتوى جديدة.
"""
from __future__ import annotations

import re

from app.brain import repeat_guard

SIMILARITY = 0.88
MIN_SENTENCES = 3
STOP = {"من", "في", "على", "عن", "إلى", "الى", "أن", "ان", "إن", "هو", "هي", "ده",
        "دي", "اللي", "التي", "الذي", "ما", "لا", "مع", "كل", "بس", "ثم", "أو", "او",
        "و", "يا", "كان", "كانت", "يكون", "بيكون", "مش", "دا", "كده", "هنا", "بعد",
        "قبل", "زي", "يعني", "لأن", "لان", "لو", "إذا", "اذا", "حتى", "حتي"}


def sentences(text: str) -> list[str]:
    """جمل الرد بعد التقطيع على علامات الوقف."""
    body = str(text or "")
    parts = re.split(r"[.!؟?\n]+", body)
    return [part.strip() for part in parts if len(part.strip()) > 12]


def content_words(sentence: str) -> set[str]:
    """كلمات المحتوى (من غير أدوات الربط والضمائر)."""
    words = re.findall(r"[\w\u0621-\u064A]+", str(sentence or ""))
    return {word for word in words if len(word) > 2 and word not in STOP}


def detect(text: str) -> dict:
    """هل الرد بيدور في نفس الحجة؟"""
    items = sentences(text)
    if len(items) < MIN_SENTENCES:
        return {"looped": False, "reason": "short", "sentences": len(items),
                "groups": [], "stalled": 0}
    groups: list[list[int]] = []
    for index, sentence in enumerate(items):
        for earlier in range(index):
            if repeat_guard.similarity(sentence, items[earlier]) >= SIMILARITY:
                for group in groups:
                    if earlier in group:
                        group.append(index)
                        break
                else:
                    groups.append([earlier, index])
                break
    seen: set[str] = set()
    stalled = 0
    for sentence in items:
        words = content_words(sentence)
        if words and words <= seen:
            stalled += 1
        seen |= words
    looped = bool(groups) or stalled >= 2
    return {"looped": looped, "sentences": len(items), "groups": groups,
            "stalled": stalled,
            "reason": "similar" if groups else ("no_new_info" if stalled >= 2 else "")}


def note(text: str) -> str:
    """ملاحظة قصيرة للطالب — فاضية لو مفيش دوران."""
    info = detect(text)
    if not info["looped"]:
        return ""
    if info["groups"]:
        count = max(len(group) for group in info["groups"])
        return f"الرد بيكرر نفس الجملة {count} مرات — مفيش معلومة جديدة بعد كده."
    return (f"آخر {info['stalled']} جمل مابيضيفوش معلومة جديدة — "
            f"وقفت عند اللي فيه فايدة.")

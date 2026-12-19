"""الفرق بين اللي يُحفظ نصًا واللي يُفهم (زاوية المنهج الأزهري) — G-45 · G-33.

السؤال المهم: الدرس ده يتذاكر إزاي؟ الملف بيصنّف **الدرس** من أسئلته الحقيقية:
- **نص يُحفظ:** أغلب إجاباته نص منقول (تعريف/تعداد/آية/حديث/تاريخ/رقم).
- **فكرة تُفهم:** أغلب إجاباته شرح علة أو مقارنة أو استنتاج.
- **مختلط:** الاتنين بنسبة قريبة، وبيتقال صريح.
"""
from __future__ import annotations

import re

from app.brain import book_index

VERBATIM = ("قال تعالى", "قال رسول", "رواه", "الآية", "الحديث", "تعريف", "هو:",
            "أركان", "شروط", "أقسام", "أنواع", "عدد", "تاريخ", "سنة")
REASONING = ("لأن", "ذلك", "بسبب", "لذلك", "نتيجة", "الفرق", "العلاقة", "لماذا",
             "يستنتج", "يدل")
NUMBERS = re.compile(r"[٠-٩\d]")


# إشارات من صيغة السؤال نفسه — بتقلل «غير محدد» لما الإجابة قصيرة.
ASK_TEXT = ("اذكر", "عدد", "عدّد", "عرف", "عرّف", "ما أركان", "ما شروط", "ما أنواع",
            "الدليل", "نص", "اكتب", "أكمل", "من هو", "متى", "أين")
ASK_IDEA = ("علل", "لماذا", "ليه", "ما الفرق", "الفرق بين", "اشرح", "وضح",
            "كيف", "استنتج", "قارن", "ما العلاقة", "ما الحكمة")


def kind_of_question(question: str) -> str:
    body = book_index.normalise(question)
    text = sum(1 for word in ASK_TEXT if book_index.normalise(word) in body)
    idea = sum(1 for word in ASK_IDEA if book_index.normalise(word) in body)
    if idea > text:
        return "فكرة"
    if text > idea:
        return "نص"
    return "غير محدد"


def kind_of_answer(answer: str) -> str:
    body = book_index.normalise(answer)
    if not body.strip():
        return "غير محدد"
    verbatim = sum(1 for word in VERBATIM if book_index.normalise(word) in body)
    reasoning = sum(1 for word in REASONING if book_index.normalise(word) in body)
    if reasoning > verbatim:
        return "فكرة"
    if verbatim or NUMBERS.search(str(answer)) or answer.count("،") >= 2:
        return "نص"
    return "غير محدد"


def kind_of_item(question: str, answer: str) -> str:
    """نوع السؤال من الاتنين: صيغة السؤال الأول، وبعدها شكل الإجابة."""
    from_question = kind_of_question(question)
    if from_question != "غير محدد":
        return from_question
    return kind_of_answer(answer)


def kind_of_lesson(items) -> dict:
    """تصنيف الدرس: نص / فكرة / مختلط — بالأرقام.

    `items` إما إجابات نصية، أو أزواج (سؤال، إجابة).
    """
    counts = {"نص": 0, "فكرة": 0, "غير محدد": 0}
    for item in items or []:
        if isinstance(item, (tuple, list)) and len(item) == 2:
            kind = kind_of_item(str(item[0]), str(item[1]))
        elif isinstance(item, dict):
            kind = kind_of_item(str(item.get("question") or ""), str(item.get("answer") or ""))
        else:
            kind = kind_of_answer(str(item))
        counts[kind] += 1
    decided = counts["نص"] + counts["فكرة"]
    if decided == 0:
        kind = "غير محدد"
    else:
        share = counts["نص"] / decided
        kind = "نص" if share >= 0.65 else ("فكرة" if share <= 0.35 else "مختلط")
    return {"kind": kind, "counts": counts, "decided": decided}


def study_hint(result: dict) -> str:
    """سطر للمذاكرة حسب نوع الدرس — وفاضي لو مش محدد."""
    kind = result.get("kind")
    if kind == "نص":
        return ("الدرس ده أغلب أسئلته نقل: احفظه نصًا بالتسميع المتكرر، وماتضيّعش "
                "وقت في شرح زيادة قبل ما النص يثبت.")
    if kind == "فكرة":
        return ("الدرس ده أغلب أسئلته فهم: ابدأ بمثال ومقارنة وسؤال «ليه»، "
                "والحفظ النصي مش أولوية هنا.")
    if kind == "مختلط":
        return ("الدرس ده مختلط: اقسمه نصين — نص يُحفظ (تعريفات وتعدادات) وجزء "
                "يُفهم (علل ومقارنات)، وذاكر كل نوع بطريقته.")
    return ""

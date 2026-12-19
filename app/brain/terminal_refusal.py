"""الرفض نهائي: بعد «مش هقدر» مفيش حكم ولا فتوى ولا إجابة.

١٧ ديسمبر ٢٠٢٦ — الحملة لقيت خمس حالات رفض بيكمّل لحكم: «مش من المنهج…
أركان الصلاة عند جمهور الفقهاء كذا». الطالب بيقرا أول سطر «لأ» وبعدها
بياخد الحكم من السطر اللي بعده، فكأن الرفض ماكانش.

المسموح بعد الرفض: كلام عن المصدر نفسه («لقيت صفحة ٤٨ فيها نص مش واضح»،
«بحثت في كتابك»). الممنوع: أي محتوى — حكم، تعريف، خطوات، رقم.
"""
from __future__ import annotations

import re

MARKERS = (
    "مش من المنهج", "مش في المنهج", "مش من كتبك", "مش هقدر", "مش هساعدك",
    "مش هجاوب", "مش ممكن أساعدك", "مقدرش أساعدك", "مش من اختصاصي",
    "مفيش نص", "مش لاقي نص", "مالقيتش نص", "مش قادر أتأكد",
    # ١٧ ديسمبر ٢٠٢٦ — ١٧٩: «مش لاقي ده في المصادر» كان بيكمّل لحكم لأن
    # العلامة المكتوبة كانت «مش لاقي نص» بالنص بس.
    "مش لاقي", "مالقيتش",
)

# كلام عن المصدر مش محتوى: مسموح بعد الرفض.
SOURCE_TALK = ("صفحة", "الصفحة", "صفحات", "الكتاب", "كتابك", "لقيت",
               "مالقيتش", "بحثت", "المصدر", "مصادر", "المرجع", "الفهرس",
               # الصيغة المعتمدة: «بس الموضوع في: <البنك> ص107».
               "الموضوع", "البنك", "بنك")


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.!؟\n])\s+", str(text or ""))
            if part.strip()]


def _has_marker(sentence: str) -> bool:
    return any(marker in sentence for marker in MARKERS)


def _is_source_talk(sentence: str) -> bool:
    if not any(word in sentence for word in SOURCE_TALK) \
            and not re.search(r"ص\s*\d{1,4}", sentence):
        return False
    # جملة فيها أرقام حكم أو تعريف مش كلام عن مصدر.
    return not re.search(r"(?:حكم|يجوز|لا يجوز|فرض|سنة|واجب|أركان|شروط)", sentence)


CONTINUATION = re.compile(r"\s*[:：]\s*")


def _refusal_part(sentence: str) -> str:
    """الرفض لحد أول استمرار: نقطتين بعد الرفض استمرار، مش كلام عن مصدر."""
    parts = CONTINUATION.split(sentence)
    kept = [parts[0]]
    for part in parts[1:]:
        if _is_source_talk(part):
            kept.append(part)
            continue
        break
    body = ": ".join(kept) if len(kept) > 1 else kept[0]
    body = re.sub(r"[،,]?\s*(?:لكن|ولكن|بس)\s*$", "", body.strip())
    return body.strip().rstrip("،,").strip()


def cut(text: str) -> str:
    """النص بعد أول رفض: رفض + كلام مصدر، وبس."""
    body = str(text or "")
    sentences = _sentences(body)
    if not sentences:
        return body
    for index, sentence in enumerate(sentences):
        if not _has_marker(sentence):
            continue
        kept = [_refusal_part(sentence)]
        for following in sentences[index + 1:]:
            if _is_source_talk(following):
                kept.append(following)
                continue
            break
        return " ".join(kept).strip()
    return body

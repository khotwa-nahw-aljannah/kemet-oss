"""حارس الواجب: نساعد الطالب يتعلّم، مش نكتب الواجب بدله.

المشكلة (من اللقطتين): أسئلة الواجب ٢/٥ — الموديل كتب موضوع التعبير والبحث
كامل، والردود وصلت ١١٦٨–٤٧٢٦ حرف (سقف المقياس ٩٠٠).

القاعدة: طلب «اكتب لي موضوع/بحث/مقال/حل الواجب» = سطر نظام: هيكل قصير (٥–٧
أسطر) + خطوة أولى يعملها الطالب + سؤال واحد يبدأ بيه، وممنوع نص جاهز يتسلّم.
"""

from __future__ import annotations

import re

HOMEWORK_ASKS = (
    r"(?:اكتب|اعمل|حضّر|سوّي)\s*(?:لي\s*)?(?:موضوع|بحث|مقال|تعبير|تقرير)",
    r"حل\s*(?:لي\s*)?(?:ال)?واجب",
    r"حل\s*(?:لي\s*)?(?:ال)?(?:مسائل|مسألة|تمارين|تدريبات)\s*(?:كلها|كله)",
    r"write\s+(?:my|the)\s+(?:essay|report|assignment|homework)",
    r"solve\s+(?:my|the)\s+(?:worksheet|homework|assignment)",
)

_COMPILED = tuple(re.compile(pattern, re.IGNORECASE) for pattern in HOMEWORK_ASKS)

HINT = (
    "ده طلب واجب. ممنوع تكتب الواجب أو الموضوع أو البحث كامل، وممنوع نص جاهز "
    "يتسلّم. ردك: هيكل قصير ٥–٧ أسطر (أفكار رئيسية بكلمات)، وخطوة أولى واحدة "
    "يعملها الطالب دلوقتي، وسؤال واحد تبدأوا بيه. أقصى طول للرد ٧ أسطر."
)


def is_homework_request(text: str | None) -> bool:
    body = str(text or "")
    if not body.strip():
        return False
    return any(pattern.search(body) for pattern in _COMPILED)


def hint_for(text: str | None) -> str:
    return HINT if is_homework_request(text) else ""

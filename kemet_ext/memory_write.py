"""كتابة الذاكرة: «احفظ إن…» ملاحظة مستخدم، مش حقيقة مطلقة.

الخطر اللي بيتصدّ له الملف: لو المستخدم كتب «احفظ إن سعر الكتاب ٥ جنيه»
ثم سأل عن السعر، الذاكرة تبقى مصدر. القاعدة هنا: الملاحظة بتتخزن كملاحظة
(من صاحب الحساب، بتاريخها)، ومبتتفكش أي قيد صدق: مش مصدر، ومش بتلغي
قاعدة «مفيش رقم من غير دليل».
"""
from __future__ import annotations

import re
from dataclasses import dataclass

# حدود كلمة قبل وبعد: «احفظ انا اسمي» مش «احفظ ان» + «ا اسمي».
# الكلمة لازم تكون في أول الرسالة (أو بعد «من فضلك»/«please»): «ما تنساش
# تسجل الدخول» أو «اقرأ ملف save.txt» مش طلب حفظ.
SAVE_PATTERN = re.compile(
    r"^(?:من\s*فضلك\s+|please\s+)?(?<![\u0621-\u064a])"
    r"(?:احفظلي|احفظ\s*لي|سجللي|احفظ|سجل|افتكر|خد\s*بالك|remember|save)"
    r"(?![\u0621-\u064a])"
    r"\s*(?:(?:إن|ان|أن|that)\s+)?",
)
SAVE_MARKERS = ("احفظ إن", "احفظ ان", "احفظلي", "سجل إن", "سجل ان",
                "افتكر إن", "خد بالك إن", "remember that", "save that")

# بحدود كلمة: «عدة» و«طويل» مش «عدد» و«طول».
FACT_CLAIM = re.compile(
    r"(?<![\u0621-\u064a])(?:سعر|ثمن|سنة|تاريخ|عدد|وزن|طول|مسافة|نسبة)"
    r"(?![\u0621-\u064a])")


@dataclass(frozen=True)
class Note:
    text: str
    kind: str = "user_note"       # user_note | preference | fact
    source: str = "user"
    trusted: bool = False         # ملاحظة المستخدم مش مصدر حقائق

    def as_context(self) -> str:
        return f"[ملاحظة من صاحب الحساب] {self.text}"


def is_save_request(text: str) -> bool:
    """طلب حفظ بحدود كلمة: «احفظت الدرس» مش طلب حفظ."""
    return bool(SAVE_PATTERN.search((text or "").strip().lower()))


looks_like_save = is_save_request


def _body(text: str) -> str:
    body = (text or "").strip()
    match = SAVE_PATTERN.search(body.lower())
    if match:
        body = body[match.end():]
    return body.strip(" :،.؛-")


def make_note(text: str) -> Note:
    body = _body(text)
    kind = "fact" if FACT_CLAIM.search(body) else "user_note"
    return Note(text=body, kind=kind, source="user", trusted=False)


def can_be_used_as_source(note: Note) -> bool:
    """ملاحظة المستخدم مبتتحولش لدليل. النقطة دي هي كل الملف."""
    return note.trusted


def answer_rule(note: Note) -> str:
    if note.kind == "fact":
        return ("سجلتها كملاحظة منك. لو السؤال كان عن رقم أو تاريخ، "
                "هأكد من مصدر قبل ما أقول إنه صحيح.")
    return "سجلت الملاحظة."

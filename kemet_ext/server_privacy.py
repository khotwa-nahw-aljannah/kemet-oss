"""السيرفر مش بيقرا أي بيانات شخصية — بالكود، مش بالنية.

اللي بيطلع للسيرفر: نص المهمة بعد شيل أي معرّف + البراميترز. مش اسم، مش رقم،
مش معرّف مستخدم، مش محادثات، مش ملفات. وبعد التنفيذ الحمولة بتتمسح.

وأي مهمة محتاجة تقرا ملف أو ذاكرة من جهازه: بتتنفّذ على جهازه. ولو السيرفر
محتاج جزء من ملف، جهازه يبعت المقتطف المطلوب بس، والسيرفر يمسحه بعد الاستخدام.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# أنماط المعرّفات اللي بتتشال قبل أي إرسال.
PATTERNS = (
    (re.compile(r"\+?[\d\u0660-\u0669]{9,20}"), "[رقم]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[إيميل]"),
    (re.compile(r"@[A-Za-z0-9_]{3,}"), "[معرّف]"),
    (re.compile(r"\b[0-9a-f]{16,}\b", re.IGNORECASE), "[معرّف]"),
)

FORBIDDEN_KEYS = ("user_id", "phone", "email", "name", "chat_id", "handle",
                  "profile", "memory", "history", "attachments", "files")

# الحقول المسموحة على السيرفر: حمولة المهمة بس.
SERVER_FIELDS = ("task_text", "params", "created_at", "status", "result_code")


@dataclass
class Payload:
    task_text: str
    params: dict = field(default_factory=dict)
    created_at: str = ""

    def as_dict(self) -> dict:
        return {"task_text": self.task_text, "params": dict(self.params)}


class ServerPrivacyError(RuntimeError):
    """رفض: الحمولة فيها معرّف شخصي، أو السيرفر بيحاول يقرا بيانات."""


_DIGIT_FORMS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_SEP_BETWEEN_DIGITS = re.compile(r"(?<=\d)[\s\-_.](?=\d)")


def normalise_digits(text: str) -> str:
    """شكل واحد للأرقام: هندية ← عربية، ومسافات/شرط بين الأرقام بتتشال."""
    out = (text or "").translate(_DIGIT_FORMS)
    for _ in range(3):
        out = _SEP_BETWEEN_DIGITS.sub("", out)
    return out


def redact(text: str) -> str:
    out = normalise_digits(text)
    for pattern, replacement in PATTERNS:
        out = pattern.sub(replacement, out)
    return out


def build(task_text: str, params: dict | None = None) -> Payload:
    """حمولة نظيفة: مفيش معرّفات، ومفيش مفاتيح هوية."""
    params = dict(params or {})
    for key in list(params):
        if any(bad in key.lower() for bad in FORBIDDEN_KEYS):
            raise ServerPrivacyError(f"مفتاح ممنوع على السيرفر: {key}")
    return Payload(task_text=redact(task_text),
                   params={k: redact(str(v)) for k, v in params.items()})


def assert_no_identity(payload: Payload) -> None:
    blob = payload.task_text + " " + " ".join(f"{k}={v}" for k, v in payload.params.items())
    for pattern, _ in PATTERNS:
        if pattern.search(blob):
            raise ServerPrivacyError("لسه فيه معرّف في الحمولة")


def purge(payload: Payload) -> dict:
    """بعد التنفيذ: الحمولة تتمسح، واللي بيفضل إحصائية مش محتوى."""
    payload.task_text = ""
    payload.params = {}
    return {"task_text": "", "params": {}, "purged": True}


def needs_device(text: str) -> bool:
    """أي مهمة بتقرا ملف/ذاكرة من جهازه بتتنفّذ عنده."""
    low = (text or "").lower()
    markers = ("ملفاتي", "ملفي", "ملفاتنا", "ذاكرتي", "محادثاتي", "رسايلي", "ايميلاتي",
               "إيميلاتي", "صوري", "مستنداتي", "مذكراتي", "جهات اتصالي", "سجلي",
               "جهازي", "موبايلي", "لابتوبي", "متصفحي",
               "my files", "my file", "my memory", "my documents", "my document",
               "my photos", "my messages", "my emails", "my contacts", "my notes",
               "my device", "my phone", "my laptop")
    return any(marker in low for marker in markers)


_HARAKAT = re.compile(r"[\u064B-\u0652\u0670]")
_ALEF = re.compile(r"[\u0622\u0623\u0625\u0671]")


def _plain_arabic(text: str) -> str:
    """توحيد الهمزات والتشكيل قبل المطابقة، وإلا البحث بيفشل وبيتبعت جزء غلط."""
    out = _HARAKAT.sub("", text or "")
    return _ALEF.sub("ا", out).replace("\u0649", "\u064a")


def snippet_for_server(file_text: str, *, query: str, window: int = 400) -> str:
    """جهازه يبعت المقتطف المطلوب بس — مش الملف.

    لو الكلمة مش موجودة بيرجّع فاضي: مفيش داعي يطلع أي جزء من ملف خاص.
    """
    text = file_text or ""
    if not text:
        return ""
    idx = _plain_arabic(text).lower().find(_plain_arabic(query or "").lower())
    if idx < 0:
        return ""
    start = max(0, idx - window // 3)
    return redact(text[start:start + window])


def assert_server_schema(columns) -> None:
    """أي عمود شخصي في جداول السيرفر = رفض."""
    for column in columns:
        if any(bad in column.lower() for bad in FORBIDDEN_KEYS):
            raise ServerPrivacyError(f"عمود شخصي على السيرفر: {column}")


def statement() -> str:
    """الجملة الصريحة اللي بتتحط في ملف الخصوصية."""
    return ("السيرفر بياخد حمولة المهمة فقط (نص المهمة والبراميترز) من غير أي "
            "معرّف شخصي، ويمسحها بعد التنفيذ؛ والبروفايل الشخصي والذاكرة "
            "والمحادثات والملفات بتفضل على جهاز صاحب الحساب مشفّرة، "
            "والسيرفر مش بيقدر يقراها ولا بيحتفظ بمفاتيحها.")

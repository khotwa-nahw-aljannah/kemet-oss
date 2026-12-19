"""مراجع المجال المقبول للحل (حصاد ChatGPT #2650).

المشكلة: الموديل يطلع قيمة مستحيلة — احتمال ١٫٤، أو طول بالسالب، أو عدد أشخاص
٤٫٥ — والطالب ياخدها. الحل: مجال مقبول معلن لكل كمية، والرقم بيتحاكم عليه.
"""
from __future__ import annotations

import re

DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
NUMBER = re.compile(r"-?\d+(?:\.\d+)?")

# الكمية ← (أقل قيمة، أعلى قيمة، لازم صحيح؟، نص المجال)
DOMAINS = {
    "احتمال": (0.0, 1.0, False, "بين 0 و1"),
    "نسبة": (0.0, 1.0, False, "بين 0% و100%"),
    "طول": (0.0, None, False, "أكبر من أو يساوي صفر"),
    "مسافة": (0.0, None, False, "أكبر من أو يساوي صفر"),
    "كتلة": (0.0, None, False, "أكبر من أو يساوي صفر"),
    "زمن": (0.0, None, False, "أكبر من أو يساوي صفر"),
    "سرعة": (0.0, None, False, "أكبر من أو يساوي صفر (والاتجاه بيتقال لوحده)"),
    "زاوية": (0.0, 360.0, False, "بين 0 و360 درجة"),
    "عدد": (0.0, None, True, "عدد صحيح غير سالب"),
    "مول": (0.0, None, False, "أكبر من أو يساوي صفر"),
}


class DomainError(ValueError):
    """كمية أو قيمة مش مفهومة."""


def check(quantity: str, value, unit: str = "") -> dict:
    """القيمة في المجال المقبول للكمية؟"""
    name = str(quantity or "").strip()
    if not name:
        raise DomainError("محتاج اسم الكمية")
    key = next((word for word in DOMAINS if word in name), "")
    if not key:
        raise DomainError(f"الكمية «{name}» مش في جدول المجالات — محتاجة تتسجل الأول")
    low, high, integer, text = DOMAINS[key]
    try:
        number = float(str(value).translate(DIGITS))
    except (TypeError, ValueError) as exc:
        raise DomainError(f"القيمة «{value}» مش رقم") from exc
    problems = []
    if low is not None and number < low:
        problems.append(f"أقل من {low:g}")
    if high is not None and number > high:
        problems.append(f"أكبر من {high:g}")
    if integer and abs(number - round(number)) > 1e-9:
        problems.append("مش عدد صحيح")
    suffix = f" {unit}" if unit else ""
    if problems:
        return {"ok": False, "quantity": key, "value": number, "domain": text,
                "text": f"{name} {number:g}{suffix} مستحيل (المجال {text})."}
    return {"ok": True, "quantity": key, "value": number, "domain": text,
            "text": f"{name} = {number:g}{suffix} داخل المجال المقبول ({text})."}


CLAIM = re.compile(r"(" + "|".join(DOMAINS) + r")[^\d\-]{0,20}?(-?\d+(?:\.\d+)?)")


def notes_in(reply: str) -> list[str]:
    """ملاحظات على قيم مستحيلة مكتوبة في الرد."""
    notes: list[str] = []
    body = str(reply or "").translate(DIGITS)
    for match in CLAIM.finditer(body):
        quantity, raw = match.group(1), match.group(2)
        try:
            verdict = check(quantity, raw)
        except DomainError:
            continue
        if not verdict["ok"]:
            notes.append(verdict["text"])
    return notes

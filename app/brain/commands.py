"""أوامر صريحة في الشات: /deep و/rescue.

المشكلة: المزوّدين المجانيين لهم حدود يومية، ولما السلسلة الافتراضية تخلص
بنقابل الطالب برسالة خطأ. والأسوأ: إن كيميت يستخدم مزوّد فوق حده من نفسه.

القاعدة: الخانتين الاحتياطيتين بيشتغلوا **بأمر صريح من المستخدم بس**:
- `/deep` = جرّب الدرجة العميقة (أقوى موديل مجاني متاح).
- `/rescue` = اسمح باستخدام مزوّد فوق حده اليومي، والرد بيقول كده.

مفيش تفعيل أوتوماتيك.
"""

from __future__ import annotations

import re

COMMANDS = ("deep", "rescue")
PATTERN = re.compile(r"^\s*/(deep|rescue)\b[:\s]*", re.IGNORECASE)


def parse(text: str | None) -> tuple[str, str]:
    """(الأمر أو ""، النص من غير الأمر)."""
    body = str(text or "")
    match = PATTERN.match(body)
    if not match:
        return "", body
    return match.group(1).lower(), body[match.end():].strip()


def hint_for(command: str) -> str:
    """سطر بيتقال للمستخدم لما الأمر يتنفّذ."""
    if command == "rescue":
        return "(استخدمت مزوّد فوق حده اليومي بأمرك — الحد بيرجع بكرة.)"
    if command == "deep":
        return "(جرّبت الدرجة العميقة بأمرك.)"
    return ""

"""توصيل دوال موجودة بمسار الرد الفعلي.

- `sanitize` (بند ٨٢): بتشيل تفاصيل الخطأ الداخلية من أي نص بيروح للطالب،
  وبنتحقق بالدالة الأصلية `kemet_ext.archive_export.strip_internal_errors`.
- `trim` (بند ٩): بتقصّر الرد في وضع توفير البيانات بالدالة الأصلية
  `kemet_ext.netguard.trim_for_data_saver`.
"""

from __future__ import annotations

import os
import re

SAFE_LINE = "حصلت مشكلة تقنية مؤقتة — جرّب تاني بعد شوية."

_SCRUB = [
    (re.compile(r"Traceback[\s\S]*", re.IGNORECASE), ""),
    (re.compile(r'File "[^"]*", line \d+[^\n]*'), ""),
    (re.compile(r"0x[0-9a-f]{6,}"), ""),
    (re.compile(r"\b(sqlalchemy|asyncpg|psycopg|greenlet)\.[\w.]+"), ""),
    (re.compile(r"\b[A-Za-z_]*(Exception|Error)\b\s*:?[^\n]*"), ""),
]


def _detector():
    from kemet_ext.archive_export import strip_internal_errors

    return strip_internal_errors


def sanitize(text: str) -> dict:
    """بيرجّع {text, redacted}. أي تفاصيل داخلية بتتشال قبل الرد."""
    body = str(text or "")
    if not body.strip():
        return {"text": body, "redacted": False}
    check = _detector()(body)
    if check.get("ok"):
        return {"text": body, "redacted": False}
    cleaned = body
    for pattern, replacement in _SCRUB:
        cleaned = pattern.sub(replacement, cleaned)
    cleaned = " ".join(cleaned.split()).strip()
    if not cleaned:
        cleaned = SAFE_LINE
    return {"text": cleaned, "redacted": True, "found": check.get("found", [])}


def saver_enabled(payload: dict | None = None) -> bool:
    """وضع توفير البيانات: طلب صريح، أو متغيّر بيئة، وإلا مقفول."""
    body = payload or {}
    if body.get("data_saver") is True:
        return True
    return os.environ.get("KEMET_DATA_SAVER", "").strip().lower() in ("1", "true", "yes")


def trim(text: str, enabled: bool, max_chars: int = 240) -> dict:
    if not enabled:
        return {"text": str(text or ""), "trimmed": False}
    from kemet_ext.netguard import trim_for_data_saver

    return trim_for_data_saver(text, max_chars=max_chars)

# نص المزوّد الداخلي مش رد: الطالب شاف مرة «خطأ في الموديل: 4006: you have used
# up your daily free allocation of 10,000 neurons, please upgrade to Cloudflare's
# Workers Paid plan» — رسالة إنجليزي فيها اسم خطة مدفوعة، ومش مفهومة.
# الحارس ده بيشتغل عند آخر خطوة قبل ما النص يبقى رسالة: أي نص فيه بصمة خطأ
# مزوّد بيتحوّل لسطر مصري واحد. (١٩ ديسمبر ٢٠٢٦)
TROUBLE_LINE = ("كيميت تعبان شوية دلوقتي — مش قادر يرد في اللحظة دي. "
                "جرّب تاني بعد شوية وهتلاقي إجابة.")

_PROVIDER_SIGNATURES = (
    "neurons",
    "workers paid",
    "free allocation",
    "4006",
    "quota exceeded",
    "daily limit",
    "rate limit reached",
    "api.cloudflare.com",
    "brainserror",
    "brainerror",
    "providernotconfigured",
    "خطأ في الموديل",
    "خطأ من الموديل",
    "كل المزوّدين رفضوا",
)


def looks_like_provider_text(text: str) -> bool:
    """النص ده نص مزوّد/استثناء بدل إجابة؟"""
    low = " ".join(str(text or "").lower().split())
    return any(signature in low for signature in _PROVIDER_SIGNATURES)


def scrub_provider_text(text: str) -> str:
    """أي نص بيروح للطالب بيتفلتر هنا: صفر تفاصيل مزوّد، صفر أسماء خطط."""
    body = str(text or "")
    if not body.strip():
        return body
    if looks_like_provider_text(body):
        return TROUBLE_LINE
    return body

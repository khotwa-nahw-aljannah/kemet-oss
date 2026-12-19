"""عقد موحّد لنتائج الأدوات: حالة واضحة، فحص نوع وحقول، فصل الفاضي عن الفشل،
كشف النجاح الوهمي، حماية من JSON المبتور وصفحة الخطأ، ورسائل خطأ مصرية مفهومة.

بنود دفعة ٨ (high): ٩٠١–٩١٢.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

STATUSES = ("success", "empty", "partial", "failed", "contract_error", "unavailable")


# ---------------------------------------------------------------- ٩٠١ العقد

@dataclass
class ToolResult:
    status: str
    data: object = None
    error: str = ""
    source: str = ""
    partial: bool = False
    raw: object = None
    message: str = ""

    def __post_init__(self) -> None:
        if self.status not in STATUSES:
            raise ValueError(f"حالة غير معروفة: {self.status}")

    def as_dict(self) -> dict:
        return {"status": self.status, "data": self.data, "error": self.error,
                "source": self.source, "partial": self.partial, "message": self.message}

    @property
    def ok(self) -> bool:
        return self.status in ("success", "empty")


def wrap(response, *, source: str = "", allow_empty: bool = True) -> ToolResult:
    """يحوّل أي استجابة لشكل موحّد، ويرفض اللي مش على العقد مع حفظ الأصل."""
    if isinstance(response, ToolResult):
        return response
    if not isinstance(response, dict):
        return ToolResult("contract_error", data=None, raw=response, source=source,
                          message="الخدمة رجّعت شكل مش متوقع بدل البيانات")
    if "status" not in response:
        return ToolResult("contract_error", data=response, raw=response, source=source,
                          message="الاستجابة مش على العقد (مفيش حالة)")
    return ToolResult(str(response["status"]), data=response.get("data"),
                      error=str(response.get("error") or ""), source=source,
                      partial=bool(response.get("partial")),
                      raw=response, message=str(response.get("message") or ""))


# ---------------------------------------------------------------- ٩٠٢ الأنواع

TYPE_MAP = {"list": list, "dict": dict, "str": str, "number": (int, float),
            "bool": bool, "any": object}


def check_types(value, expected) -> dict:
    """نوع المخرج لازم يطابق المتوقع للأداة (البند ٩٠٢)."""
    want = TYPE_MAP.get(str(expected), expected)
    if isinstance(value, bool) and want in ((int, float), int, float):
        return {"ok": False, "expected": str(expected), "got": "bool",
                "verdict": "الخدمة رجّعت صح/غلط مكان رقم"}
    if not isinstance(value, want):
        got = type(value).__name__
        return {"ok": False, "expected": str(expected), "got": got,
                "verdict": f"نوع المخرج غلط: متوقع {expected} وجاي {got}"}
    return {"ok": True, "expected": str(expected), "got": type(value).__name__,
            "verdict": "النوع مطابق"}


# ---------------------------------------------------------------- ٩٠٣ الحقول

FIELD_NAMES = {
    "prayer_times": "مواعيد الصلاة", "file_id": "معرّف الملف", "id": "المعرّف",
    "items": "العناصر", "text": "النص", "url": "الرابط", "title": "العنوان",
    "date": "التاريخ", "time": "الوقت", "amount": "المبلغ", "status": "الحالة",
}


def check_required(payload, required) -> dict:
    """حقل أساسي ناقص = خطأ عقد، وممنوع نخترع قيمة بدالها (البند ٩٠٣)."""
    body = payload if isinstance(payload, dict) else {}
    missing = [name for name in required or []
               if body.get(name) in (None, "", [], {})]
    if missing:
        names = "، ".join(FIELD_NAMES.get(m, m) for m in missing)
        return {"ok": False, "missing": missing,
                "verdict": f"الخدمة رجّعت بيانات ناقصة: {names} مش موجود"}
    return {"ok": True, "missing": [], "verdict": "كل الحقول المطلوبة موجودة"}


# ---------------------------------------------------------------- ٩٠٤ الفاضي ≠ الفشل

def classify_empty(data, allow_empty: bool = True, error: str = "") -> ToolResult:
    """قائمة فاضية نتيجة طبيعية مش عطل — إلا لو الأداة مش بتسمح بالفاضي (البند ٩٠٤)."""
    if error:
        return ToolResult("failed", data=data, error=error,
                          message="الخدمة رجّعت خطأ")
    if isinstance(data, (list, tuple)) and len(data) == 0:
        if allow_empty:
            return ToolResult("empty", data=data,
                              message="مفيش نتايج مطابقة — ده مش عطل")
        return ToolResult("failed", data=data,
                          message="المفروض ترجّع نتيجة ومفيش أي نتيجة — دي مشكلة في الخدمة")
    if isinstance(data, dict) and not data:
        return ToolResult("empty", data=data, message="مفيش بيانات في الرد")
    return ToolResult("success", data=data, message="النتيجة وصلت")


# ---------------------------------------------------------------- ٩٠٥ النجاح الوهمي

_ERROR_KEYS = ("error", "errors", "fault", "failure")


def detect_fake_success(http_status: int, body) -> dict:
    """HTTP 200 مش دليل نجاح لو الجسم فيه خطأ (البند ٩٠٥)."""
    if int(http_status) != 200:
        return {"fake": False, "reason": "", "status": int(http_status),
                "verdict": "الرمز نفسه مش 200"}
    if not isinstance(body, dict):
        return {"fake": False, "reason": "", "status": 200, "verdict": "مفيش جسم JSON"}
    for key in _ERROR_KEYS:
        if body.get(key):
            return {"fake": True, "reason": key, "status": 200,
                    "verdict": f"الرمز 200 بس الجسم فيه «{key}» — دي مش نجاح"}
    if body.get("success") is False or body.get("ok") is False:
        return {"fake": True, "reason": "success=false", "status": 200,
                "verdict": "الرمز 200 والجسم بيقول فشل — مش نجاح"}
    if str(body.get("status") or "").lower() in ("error", "failed", "failure"):
        return {"fake": True, "reason": "status", "status": 200,
                "verdict": "الرمز 200 وحقل الحالة بيقول خطأ — مش نجاح"}
    return {"fake": False, "reason": "", "status": 200, "verdict": "نجاح حقيقي"}


# ---------------------------------------------------------------- ٩٠٦–٩٠٧ الجسم

def guard_truncated(text) -> dict:
    """JSON مبتور ميتستعملش كبيانات نهائية، والقراءة التانية مرة واحدة بس (البند ٩٠٦)."""
    body = str(text or "")
    try:
        return {"ok": True, "data": json.loads(body), "retry": False,
                "verdict": "JSON كامل"}
    except json.JSONDecodeError as exc:
        return {"ok": False, "data": None, "retry": True, "why": str(exc),
                "verdict": "الرد مبتور أو مش JSON — قراءة تانية مرة واحدة، ومفيش استخدام للجزء الناقص"}


HTML_MARKS = ("<html", "<!doctype", "<body", "cloudflare", "maintenance", "blocked")


def guard_content_type(content_type: str, body: str = "") -> dict:
    """صفحة HTML بدل JSON = الخدمة مش متاحة، ومش بنعرض محتواها (البند ٩٠٧)."""
    ctype = str(content_type or "").lower()
    text = str(body or "")[:400].lower()
    if "html" in ctype or any(mark in text for mark in HTML_MARKS):
        return {"ok": False, "status": "unavailable",
                "verdict": "الخدمة رجّعت صفحة ويب (حظر أو صيانة) بدل بيانات — مش متاحة دلوقتي"}
    return {"ok": True, "status": "success", "verdict": "النوع متوقع"}


# ---------------------------------------------------------------- ٩٠٨–٩١٠ الأخطاء

HTTP_MEANINGS = {
    400: "الطلب فيه حقل غلط",
    401: "بيانات الدخول للخدمة مش صالحة",
    403: "الخدمة مش سمحت بالعملية دي",
    404: "الحاجة المطلوبة مش موجودة",
    409: "فيه تعارض في البيانات",
    422: "البيانات مش مقبولة من الخدمة",
    429: "الطلبات كتير في وقت قصير",
    500: "الخدمة عندها مشكلة داخلية",
    502: "الخدمة مردّتش صح",
    503: "الخدمة مش متاحة دلوقتي",
    504: "الخدمة اتأخرت في الرد",
}


def explain_http(code: int, action: str = "", changed: bool = False) -> dict:
    """رمز الفشل بيتقال بالمصري مع سياق العملية وهل البيانات اتغيرت (البند ٩٠٨)."""
    meaning = HTTP_MEANINGS.get(int(code), "الخدمة رجّعت خطأ مش معروف")
    tail = "ومفيش حاجة اتغيرت" if not changed else "وفيه تغيير محتاج مراجعة"
    text = f"{meaning}" + (f" في «{action}»" if action else "") + f"، {tail}."
    return {"code": int(code), "message": text, "changed": changed,
            "verdict": text}


def classify_auth(code: int, provider_error: str = "") -> dict:
    """401 مش معناها دايمًا إن المفتاح انتهى (البند ٩٠٩)."""
    detail = str(provider_error or "").lower()
    if int(code) == 403 or "scope" in detail or "permission" in detail or "forbidden" in detail:
        return {"kind": "نقص صلاحية", "ask_secret": False,
                "verdict": "الحساب متوصل بس مش مسموح له بالعملية دي — مش محتاج تسأل عن أسرار"}
    if int(code) == 401 or "invalid_grant" in detail or "expired" in detail or "unauthorized" in detail:
        return {"kind": "دخول غير صالح", "ask_secret": False,
                "verdict": "بيانات دخول الخدمة مش صالحة — الخدمة مش متاحة لحد ما تتجدد من صاحبها"}
    return {"kind": "غير معروف", "ask_secret": False,
            "verdict": "خطأ مش معروف — مفيش طلب أسرار من الطالب"}


VALIDATION_HINTS = (
    (r"date|تاريخ|iso", "صيغة التاريخ المطلوبة سنە-شهر-يوم"),
    (r"time|وقت", "صيغة الوقت المطلوبة ساعة:دقيقة بنظام ٢٤"),
    (r"email|بريد", "الإيميل مش بصيغة صحيحة"),
    (r"phone|موبايل|رقم", "رقم الموبايل لازم يكون بصيغة دولية"),
    (r"required|missing|مطلوب", "فيه حقل مطلوب ناقص في الطلب"),
)


def explain_validation(error_text: str, sent_fields=None) -> dict:
    """خطأ حقل إدخال بيتحوّل لتوضيح الحقل المطلوب تصحيحه (البند ٩١٠)."""
    text = str(error_text or "")
    low = text.lower()
    for pattern, hint in VALIDATION_HINTS:
        if re.search(pattern, low):
            return {"hint": hint, "field": _field_from(text, sent_fields),
                    "verdict": f"{hint}" + (f" — الحقل: {_field_from(text, sent_fields)}"
                                            if _field_from(text, sent_fields) else "")}
    return {"hint": "فيه حقل في الطلب محتاج تصحيح", "field": _field_from(text, sent_fields),
            "verdict": "الخدمة رفضت حقل في الطلب — محتاج تصحيح قبل إعادة المحاولة"}


def _field_from(text: str, sent_fields=None) -> str:
    for name in sent_fields or []:
        if name and name in text:
            return str(name)
    return ""


# ---------------------------------------------------------------- ٩١١–٩١٢ الترميز والتوقيت

def guard_arabic(text: str) -> dict:
    """العربي لازم يوصل سليم — وممنوع نستخدم نص اتشوّه (البند ٩١١)."""
    original = str(text or "")
    broken = ("?" in original and re.search(r"[\u0621-\u064a]", original) is None
              and bool(re.search(r"\?{2,}", original)))
    replacement = "\ufffd" in original
    if broken or replacement:
        return {"ok": False, "original": original,
                "verdict": "النص العربي وصل مشوّه (علامات استفهام أو رموز بديلة) — مرفوض ومحفوظ الأصل"}
    try:
        original.encode("utf-8").decode("utf-8")
    except (UnicodeDecodeError, UnicodeEncodeError):
        return {"ok": False, "original": original, "verdict": "ترميز النص غير سليم"}
    return {"ok": True, "original": original, "verdict": "النص العربي سليم UTF-8"}


def to_user_tz(utc_iso: str, offset_hours: float = 2.0) -> dict:
    """التوقيت بيتخزن UTC وبيتعرض بتوقيت المستخدم (البند ٩١٢)."""
    try:
        stamp = datetime.fromisoformat(str(utc_iso).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return {"ok": False, "verdict": "التوقيت مش بصيغة معروفة"}
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    local = stamp.astimezone(timezone(timedelta(hours=float(offset_hours))))
    return {"ok": True, "utc": stamp.astimezone(timezone.utc).isoformat(),
            "local": local.isoformat(), "day": local.date().isoformat(),
            "verdict": f"بيتعرض {local.strftime('%Y-%m-%d %H:%M')} بتوقيت المستخدم"}


def absolutize(local_iso: str, offset_hours: float = 2.0) -> dict:
    """وقت محلي من خدمة تانية بيتحوّل لتوقيت مطلق قبل المقارنة (البند ٩١٢)."""
    try:
        naive = datetime.fromisoformat(str(local_iso))
    except (ValueError, TypeError):
        return {"ok": False, "verdict": "التوقيت المحلي مش بصيغة معروفة"}
    if naive.tzinfo is None:
        naive = naive.replace(tzinfo=timezone(timedelta(hours=float(offset_hours))))
    return {"ok": True, "utc": naive.astimezone(timezone.utc).isoformat(),
            "verdict": "اتحوّل لتوقيت مطلق UTC قبل أي مقارنة"}

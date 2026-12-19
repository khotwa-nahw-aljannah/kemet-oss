"""فحوصات بيانات المصادر: نسخ الأوراق، أسعار العملات والأسهم، الوحدات والدقة
المالية، الإحداثيات والعناوين والمسارات، وصلاحية الملفات وأنواعها ونسخها.

بنود دفعة ٨: ٩٨٣–٩٩٦.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

# ---------------------------------------------------------------- ٩٨٣ نسخ الورقة

def paper_version(paper_id: str, version: str, latest: str | None = None) -> dict:
    """معرّف الورقة الأساسي ثابت ورقم النسخة بيتحفظ (البند ٩٨٣)."""
    if not str(paper_id or "").strip():
        return {"ok": False, "verdict": "مفيش معرّف أساسي للورقة"}
    changed = bool(latest) and str(version) != str(latest)
    return {"ok": True, "id": paper_id, "version": version,
            "latest": latest or version, "changed": changed,
            "verdict": (f"الورقة {paper_id} ليها نسخة أحدث ({latest}) — النسخة المعروضة {version}"
                        if changed else f"الورقة {paper_id} نسخة {version}")}


# ---------------------------------------------------------------- ٩٨٤ العملات

def fx_rate(base: str, quote: str, rate, date: str, asked_date: str = "",
            kind: str = "reference") -> dict:
    """سعر مرجعي بتاريخه مش سعر لحظي (البند ٩٨٤)."""
    if not str(base or "").strip() or not str(quote or "").strip():
        return {"ok": False, "verdict": "العملة ناقصة — مفيش تحويل"}
    if not str(date or "").strip():
        return {"ok": False, "verdict": "مفيش تاريخ للسعر — مفيش تحويل"}
    if asked_date and str(asked_date) != str(date):
        return {"ok": False, "date": date, "asked": asked_date,
                "verdict": f"السعر بتاريخ {date} مش {asked_date} — مرفوض للتاريخ المطلوب"}
    label = "سعر مرجعي يومي" if kind == "reference" else "سعر"
    return {"ok": True, "base": base, "quote": quote, "rate": rate, "date": date,
            "verdict": f"{label}: 1 {base} = {rate} {quote} بتاريخ {date}"}


# ---------------------------------------------------------------- ٩٨٥–٩٨٦ الأسهم والعملات الرقمية

STOCK_NOTICE_KEYS = ("Information", "Note", "information", "note", "message")


def stock_guard(payload: dict) -> dict:
    """رد فيه «Information/Note» = ملاحظة حدود مش سعر (البند ٩٨٥)."""
    for key in STOCK_NOTICE_KEYS:
        if payload.get(key):
            return {"ok": False, "notice": str(payload[key])[:120],
                    "verdict": "الرد ملاحظة حدود استخدام مش بيانات سعر — مفيش عرض"}
    kind = payload.get("interval") or payload.get("type") or "غير محدد"
    updated = payload.get("last_updated") or payload.get("updated_at") or ""
    if not payload.get("close") and not payload.get("price"):
        return {"ok": False, "verdict": "مفيش سعر في الرد"}
    return {"ok": True, "kind": kind, "last_updated": updated,
            "verdict": f"بيانات {kind}" + (f" — آخر تحديث {updated}" if updated else "")}


def crypto_fields(payload: dict, coin: str = "USD") -> dict:
    """السعر والقيمة السوقية وحجم التداول أرقام مختلفة المعنى (البند ٩٨٦)."""
    out = {}
    for key, label in (("price", "السعر"), ("market_cap", "القيمة السوقية"),
                       ("volume", "حجم التداول")):
        if payload.get(key) is not None:
            out[label] = f"{payload[key]} {coin}"
    if not out:
        return {"ok": False, "verdict": "مفيش قيم في الرد"}
    return {"ok": True, "fields": out, "coin": coin,
            "verdict": "؛ ".join(f"{k}: {v}" for k, v in out.items())}


# ---------------------------------------------------------------- ٩٨٧–٩٨٨ الفلوس

def smallest_unit(amount, unit: str = "cent", per_unit: int = 100) -> dict:
    """أرقام بعض المزودين بأصغر وحدة نقدية — التحويل بـDecimal (البند ٩٨٧)."""
    try:
        raw = Decimal(str(amount))
    except Exception:  # noqa: BLE001
        return {"ok": False, "verdict": "المبلغ مش رقم"}
    value = raw / Decimal(int(per_unit))
    return {"ok": True, "raw": float(raw), "unit": unit,
            "value": float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
            "verdict": f"{raw} {unit} = {value.quantize(Decimal('0.01'))} من الوحدة"}


def money_sum(values, places: int = 2) -> dict:
    """الجمع بـDecimal والتقريب مرة واحدة في الآخر (البند ٩٨٨)."""
    total = Decimal("0")
    for value in values or []:
        try:
            total += Decimal(str(value))
        except Exception:  # noqa: BLE001
            return {"ok": False, "verdict": f"قيمة مش رقم: {value}"}
    quant = Decimal(1).scaleb(-int(places))
    rounded = total.quantize(quant, rounding=ROUND_HALF_UP)
    naive = sum(float(v) for v in values or [])
    return {"ok": True, "exact": float(total), "rounded": float(rounded),
            "float_sum": round(naive, places),
            "verdict": f"المجموع الدقيق {total} والتقريب مرة واحدة {rounded}"}


# ---------------------------------------------------------------- ٩٨٩–٩٩١ الخرائط

def geo_point(lat, lon) -> dict:
    """خطوط الطول والعرض في مجالهم، ومقلوبين بيتمسكوا (البند ٩٨٩)."""
    try:
        latitude, longitude = float(lat), float(lon)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الإحداثيات مش أرقام"}
    if not -90 <= latitude <= 90:
        if -90 <= longitude <= 90 and -180 <= latitude <= 180:
            return {"ok": False, "swapped": True,
                    "verdict": "الإحداثيات مقلوبة (خط العرض بره المدى) — رفض"}
        return {"ok": False, "verdict": f"خط العرض {latitude} بره المدى"}
    if not -180 <= longitude <= 180:
        return {"ok": False, "verdict": f"خط الطول {longitude} بره المدى"}
    return {"ok": True, "lat": latitude, "lon": longitude,
            "verdict": f"إحداثيات صالحة ({latitude}, {longitude})"}


def geocode_precision(result: dict) -> dict:
    """العنوان التقريبي بيتقال تقريبي مش مؤكد (البند ٩٩٠)."""
    kind = str(result.get("location_type") or result.get("precision") or "").lower()
    exact = kind in ("rooftop", "premise", "street_address", "exact", "house")
    label = result.get("address") or result.get("formatted") or "العنوان"
    if exact:
        return {"ok": True, "exact": True, "label": f"{label} (مطابقة دقيقة)",
                "verdict": f"{label} — مطابقة دقيقة"}
    return {"ok": True, "exact": False,
            "label": f"{label} (تقريبي — مش عنوان مؤكد)",
            "verdict": f"{label} — عنوان تقريبي، مش مؤكد"}


def route_fields(route: dict) -> dict:
    """مسار بدون مدة أو مسافة مبيخترعش وقت وصول (البند ٩٩١)."""
    missing = [name for name in ("distance", "duration") if route.get(name) in (None, "", 0)]
    if "distance" in missing and "duration" in missing:
        return {"ok": False, "missing": missing,
                "verdict": "المسار من غير مسافة ولا مدة — مفيش حساب"}
    if missing:
        return {"ok": True, "missing": missing, "partial": True,
                "verdict": f"ناقص: {'، '.join(missing)} — مفيش وقت وصول مخترع"}
    return {"ok": True, "missing": [], "partial": False,
            "verdict": f"المسار {route['distance']} و{route['duration']}"}


# ---------------------------------------------------------------- ٩٩٢–٩٩٦ الملفات

def drive_access(file: dict) -> dict:
    """الملف موجود مش معناه قابل للقراءة (البند ٩٩٢)."""
    if not file.get("id"):
        return {"ok": False, "exists": False, "readable": False,
                "verdict": "الملف مش موجود"}
    if file.get("can_download") is False or file.get("capabilities", {}).get("canDownload") is False:
        return {"ok": False, "exists": True, "readable": False,
                "verdict": "الملف موجود بس محتاج صلاحية وصول من صاحبه"}
    return {"ok": True, "exists": True, "readable": True,
            "verdict": f"الملف «{file.get('name') or file['id']}» متاح للقراءة"}


MIME_BY_EXT = {"pdf": "application/pdf", "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
               "png": "image/png", "jpg": "image/jpeg", "txt": "text/plain"}


def real_type(filename: str, declared_mime: str, sniffed: str = "") -> dict:
    """الامتداد مش دليل — النوع الفعلي هو الحكم (البند ٩٩٣)."""
    ext = str(filename or "").rsplit(".", 1)[-1].lower() if "." in str(filename or "") else ""
    expected = MIME_BY_EXT.get(ext)
    actual = sniffed or declared_mime or ""
    if not actual:
        return {"ok": False, "verdict": "النوع الفعلي غير معروف — مرفوض"}
    if expected and actual.split(";")[0].strip() != expected:
        return {"ok": False, "expected": expected, "actual": actual,
                "verdict": f"الامتداد {ext} متوقع {expected} والنوع الفعلي {actual} — مرفوض"}
    return {"ok": True, "mime": actual, "verdict": f"النوع مطابق ({actual})"}


EXPORTS = {"document": ("pdf", "docx", "txt"), "spreadsheet": ("pdf", "xlsx", "csv"),
           "presentation": ("pdf", "pptx")}


def export_format(doc_type: str, fmt: str, content_type: str = "", size: int = 0) -> dict:
    """صيغة تصدير مدعومة للنوع، والناتج بيتفحص (البند ٩٩٤)."""
    allowed = EXPORTS.get(str(doc_type))
    if allowed is None:
        return {"ok": False, "verdict": f"نوع مستند غير معروف: {doc_type}"}
    if str(fmt) not in allowed:
        return {"ok": False, "allowed": list(allowed),
                "verdict": f"الصيغة {fmt} مش مدعومة لـ{doc_type} — المتاح: {'، '.join(allowed)}"}
    if content_type and "json" in content_type.lower():
        return {"ok": False, "verdict": "الخدمة رجّعت بيانات مش ملف — التصدير فشل"}
    if size and size < 100:
        return {"ok": False, "verdict": "الملف الناتج صغير جدًا — تصدير ناقص"}
    return {"ok": True, "format": fmt, "verdict": f"تصدير {doc_type} إلى {fmt} تمام"}


def temp_file(path: str, permanent: bool = False, sent: bool = False,
              ttl_hours: int = 24) -> dict:
    """الملفات المؤقتة بتتمسح، والدائم بيتحفظ لو الطالب طلب (البند ٩٩٥)."""
    if permanent:
        return {"keep": True, "cleanup": False,
                "verdict": f"{path} محفوظ لأن الطالب طلبه"}
    return {"keep": False, "cleanup": True, "ttl_hours": ttl_hours,
            "verdict": (f"{path} مؤقت وهيتشال بعد الإرسال" if sent
                        else f"{path} مؤقت وهيتشال بعد {ttl_hours} ساعة")}


def download_fresh(meta_version: str, current_version: str) -> dict:
    """رابط تنزيل قديم مبيتستعملش لو الملف اتغير (البند ٩٩٦)."""
    if str(meta_version) != str(current_version):
        return {"ok": False, "verdict": "الملف اتغير بعد ما عرضنا معلوماته — محتاج قراءة تانية"}
    return {"ok": True, "version": current_version, "verdict": "النسخة زي ما هي"}

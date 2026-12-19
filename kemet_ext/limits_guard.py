"""حدود التنفيذ: استعلامات آمنة، عدد الصفوف، الحذف الجماعي، قيود القاعدة،
الاستيراد، الدفعات، حدود المزودين والحصص، وميزانيات النداءات والوقت.

بنود دفعة ٨ (high): ١٠٢٥–١٠٣٨.
"""
from __future__ import annotations

import re

# ---------------------------------------------------------------- ١٠٢٥–١٠٢٧ SQL

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,62}$")


def safe_query(table: str, columns, known_tables, known_columns=None) -> dict:
    """أسماء الجداول والأعمدة من قائمة معروفة، والقيم بمعاملات (البند ١٠٢٥)."""
    if not _IDENT.match(str(table or "")) or table not in set(known_tables or []):
        return {"ok": False, "verdict": f"الجدول {table} مش من الجداول المعروفة"}
    cols = list(columns or [])
    if not cols:
        return {"ok": False, "verdict": "مفيش أعمدة محددة"}
    bad = [c for c in cols if not _IDENT.match(str(c)) or
           (known_columns is not None and c not in set(known_columns))]
    if bad:
        return {"ok": False, "bad": bad,
                "verdict": "أعمدة مش معروفة: " + "، ".join(bad)}
    return {"ok": True, "table": table, "columns": cols, "parameterized": True,
            "verdict": f"استعلام على {table} بـ{len(cols)} عمود معروف والقيم بمعاملات"}


def rows_affected(expected: int, limit: int = 1) -> dict:
    """تحديث بيطابق أكتر من الصف المقصود بيتوقف (البند ١٠٢٦)."""
    try:
        count = int(expected)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الصفوف غير معروف — مفيش تنفيذ"}
    if count > int(limit):
        return {"ok": False, "count": count, "limit": int(limit),
                "verdict": f"العملية هتأثر في {count} صف والحد {limit} — متوقفة"}
    return {"ok": True, "count": count, "verdict": f"هتأثر في {count} صف (جوه الحد)"}


def bulk_delete(ids, allow_bulk: bool = False) -> dict:
    """الحذف بمعرفات صريحة بس، وأكتر من سجل محتاج موافقة خاصة (البند ١٠٢٧)."""
    rows = list(ids or [])
    if not rows:
        return {"ok": False, "verdict": "حذف من غير معرفات صريحة — مرفوض"}
    if any(not str(r).strip() for r in rows):
        return {"ok": False, "verdict": "فيه معرف فاضي — مرفوض"}
    if len(rows) > 1 and not allow_bulk:
        return {"ok": False, "count": len(rows), "needs_approval": True,
                "verdict": f"حذف {len(rows)} سجل محتاج موافقة خاصة"}
    return {"ok": True, "count": len(rows), "verdict": f"حذف {len(rows)} سجل بمعرفاتهم"}


# ---------------------------------------------------------------- ١٠٢٨–١٠٣١ القاعدة

CONSTRAINT_KINDS = (
    (r"duplicate key|unique", "قيمة مكررة في حقل لازم يكون فريد"),
    (r"foreign key", "مرجع مش موجود في الجدول المرتبط"),
    (r"not.null|null value", "حقل مطلوب فاضي"),
    (r"check constraint", "قيمة مش مسموحة حسب شرط الجدول"),
    (r"too long|value too long", "النص أطول من المسموح"),
)


def constraint_error(detail: str) -> dict:
    """رمز خطأ القاعدة بيتحوّل لتفسير عملي من غير SQL أو أسماء داخلية (البند ١٠٢٨)."""
    low = str(detail or "").lower()
    for pattern, message in CONSTRAINT_KINDS:
        if re.search(pattern, low):
            field = re.search(r"column \"?([a-z_]+)\"?", low)
            return {"ok": False, "kind": message,
                    "field": field.group(1) if field else "",
                    "verdict": message + (f" — الحقل: {field.group(1)}" if field else "")}
    return {"ok": False, "kind": "غير معروف",
            "verdict": "القاعدة رفضت السجل بسبب قيد مش معروف — محتاج مراجعة"}


def query_result(rows, cardinality: str = "list") -> dict:
    """النتيجة الفاضية والعنصر الواحد والقائمة تمثيلات مختلفة (البند ١٠٢٩)."""
    data = list(rows or [])
    if cardinality == "one":
        if not data:
            return {"ok": False, "state": "مفيش", "value": None,
                    "verdict": "مفيش سجل مطابق"}
        if len(data) > 1:
            return {"ok": False, "state": "أكتر من واحد", "count": len(data),
                    "verdict": f"متوقع سجل واحد وجاي {len(data)}"}
        return {"ok": True, "state": "واحد", "value": data[0], "verdict": "سجل واحد"}
    if cardinality == "optional":
        return {"ok": True, "state": "موجود" if data else "مفيش",
                "value": data[0] if data else None,
                "verdict": "سجل اختياري" + (" موجود" if data else " مش موجود")}
    if cardinality == "list":
        return {"ok": True, "state": "قائمة", "count": len(data), "value": data,
                "verdict": f"قائمة بـ{len(data)} سجل"}
    return {"ok": False, "verdict": f"نوع نتيجة غير معروف: {cardinality}"}


def import_rows(rows, required) -> dict:
    """استيراد: كل صف بيتفحص، والتقرير بيقول المقبول والمرفوض وسببه (البند ١٠٣٠)."""
    accepted, rejected = [], []
    for index, row in enumerate(rows or []):
        missing = [f for f in required or [] if row.get(f) in (None, "")]
        if missing:
            rejected.append({"row": index + 1, "why": "ناقص: " + "، ".join(missing)})
        else:
            accepted.append(row)
    if rejected:
        return {"ok": False, "accepted": accepted, "rejected": rejected,
                "verdict": f"اتقبل {len(accepted)} واترفض {len(rejected)} صف — مفيش إدخال جزئي بصمت"}
    return {"ok": True, "accepted": accepted, "rejected": [],
            "verdict": f"كل الصفوف ({len(accepted)}) صالحة"}


def batch_limits(items, max_batch: int = 50) -> dict:
    """الدفعة الكبيرة بتتقسم، ونجاح جزء مش نجاح الدفعة (البند ١٠٣١)."""
    rows = list(items or [])
    limit = max(1, int(max_batch))
    batches = [rows[i:i + limit] for i in range(0, len(rows), limit)]
    return {"batches": batches, "count": len(batches), "size": limit,
            "verdict": f"{len(rows)} عنصر في {len(batches)} دفعة بحد {limit}"}


def batch_result(results) -> dict:
    """نتيجة كل عنصر، والفشل بيمنع إعلان نجاح الدفعة (البند ١٠٣١)."""
    rows = list(results or [])
    failed = [r for r in rows if not r.get("ok")]
    if failed:
        return {"ok": False, "done": len(rows) - len(failed), "failed": len(failed),
                "verdict": f"نجح {len(rows) - len(failed)} وفشل {len(failed)} — الدفعة مش ناجحة كاملة"}
    return {"ok": True, "done": len(rows), "failed": 0, "verdict": f"كل العناصر ({len(rows)}) نجحت"}


# ---------------------------------------------------------------- ١٠٣٢–١٠٣٥ الحصص

def slack_limit(status: int, retry_after: float | None = None) -> dict:
    """Slack 429: نحترم Retry-After ونوقف نفس المسار (البند ١٠٣٢)."""
    if int(status) != 429:
        return {"ok": True, "wait": 0.0, "verdict": "مفيش حد طلبات"}
    wait = float(retry_after or 0)
    if wait <= 0:
        return {"ok": False, "wait": None,
                "verdict": "429 من غير Retry-After — نوقف الطلبات على المسار ده"}
    return {"ok": False, "wait": wait,
            "verdict": f"حد طلبات: نستنى {wait:g} ثانية على نفس المسار"}


def github_limit(headers: dict, search: bool = False) -> dict:
    """حدود البحث منفصلة عن الحد الأساسي (البند ١٠٣٣)."""
    prefix = "x-ratelimit" if not search else "x-ratelimit"
    low = {str(k).lower(): v for k, v in (headers or {}).items()}
    remaining = low.get(f"{prefix}-remaining")
    reset = low.get(f"{prefix}-reset")
    if remaining is None:
        return {"ok": True, "known": False, "verdict": "مفيش بيانات حصة في الرد"}
    left = int(remaining)
    scope = "البحث" if search else "API الأساسي"
    if left <= 0:
        return {"ok": False, "remaining": left, "reset": reset, "scope": scope,
                "verdict": f"حصة {scope} خلصت — بنوقف العمليات غير العاجلة"}
    if left <= 5:
        return {"ok": True, "remaining": left, "reset": reset, "scope": scope,
                "warn": True, "verdict": f"فاضل {left} في حصة {scope} — نقرب من الحد"}
    return {"ok": True, "remaining": left, "reset": reset, "scope": scope,
            "verdict": f"فاضل {left} في حصة {scope}"}


GOOGLE_QUOTA_MARKS = ("quotaexceeded", "userratelimitexceeded", "ratelimitexceeded",
                      "dailylimitexceeded")


def google_quota(error_text: str, service: str = "") -> dict:
    """حد خدمة Google معينة مش تعطيل لكل خدماتها (البند ١٠٣٤)."""
    low = str(error_text or "").lower()
    hit = next((m for m in GOOGLE_QUOTA_MARKS if m in low), "")
    if hit:
        return {"ok": False, "reason": hit, "service": service,
                "verdict": f"حد حصة {service or 'الخدمة'} اتعدى — الخدمات التانية زي ما هي"}
    return {"ok": True, "verdict": "مفيش تجاوز حصة"}


def quota_key(provider: str, account: str, service: str) -> dict:
    """مفتاح الحصة: لكل حساب متصل مش لكل مشروع (البند ١٠٣٥)."""
    if not str(account or "").strip():
        return {"ok": False, "verdict": "مفيش حساب متصل — الحصة مش معروفة"}
    return {"ok": True, "key": f"{provider}:{service}:{account}",
            "verdict": f"الحصة محسوبة على {provider}/{service} للحساب {account} بس"}


def quota_usage(usages, key: str, limit: int) -> dict:
    """استهلاك حسابين مبيتجمعش في سقف واحد (البند ١٠٣٥)."""
    used = int((usages or {}).get(key, 0))
    if used >= int(limit):
        return {"ok": False, "used": used, "limit": int(limit),
                "verdict": f"الحساب ده استهلك {used} من {limit} — وقف للحد"}
    return {"ok": True, "used": used, "limit": int(limit),
            "verdict": f"استهلك {used} من {limit}"}


# ---------------------------------------------------------------- ١٠٣٦–١٠٣٨ الميزانيات

def call_budget(used: int, budget: int = 8) -> dict:
    """سقف نداءات الأدوات في الطلب الواحد (البند ١٠٣٦)."""
    if int(used) >= int(budget):
        return {"ok": False, "used": int(used), "budget": int(budget),
                "verdict": f"استهلكنا ميزانية النداءات ({budget}) — بنوقف ونقول اللي ماتنفذش"}
    return {"ok": True, "used": int(used), "budget": int(budget),
            "left": int(budget) - int(used),
            "verdict": f"فاضل {int(budget) - int(used)} نداء من {budget}"}


def deadline(started_at: float, now: float, seconds: float = 25.0,
             reserve: float = 0.0) -> dict:
    """ميزانية زمن موحدة للطلب، ومفيش خطوة جديدة بعد نهايتها (البند ١٠٣٧)."""
    elapsed = float(now) - float(started_at)
    left = float(seconds) - elapsed
    if left <= float(reserve):
        return {"ok": False, "left": round(left, 2), "elapsed": round(elapsed, 2),
                "verdict": "الميزانية الزمنية للطلب خلصت — مفيش خطوات جديدة"}
    return {"ok": True, "left": round(left, 2), "elapsed": round(elapsed, 2),
            "verdict": f"فاضل {left:.1f} ثانية من {seconds:g}"}


ESSENTIAL = ("quran", "prayer", "prayer_times", "calendar", "search_lesson")


def tool_priority(tool: str, left_seconds: float, reserve: float = 8.0) -> dict:
    """الأدوات المساندة بتتلغي لو الوقت المتبقي قليل، والأساسية محجوزلها (البند ١٠٣٨)."""
    name = str(tool or "").lower()
    essential = any(mark in name for mark in ESSENTIAL)
    if not essential and float(left_seconds) <= float(reserve):
        return {"ok": False, "essential": False,
                "verdict": f"الوقت المتبقي {left_seconds:.0f} ثانية — الأداة المساندة {tool} بتتلغي"}
    return {"ok": True, "essential": essential,
            "verdict": ("أداة أساسية — الوقت محجوز لها" if essential
                        else f"أداة مساندة والوقت كافي ({left_seconds:.0f} ثانية)")}

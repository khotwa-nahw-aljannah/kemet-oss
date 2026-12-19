"""صمود التنفيذ: توازٍ لكل مزود، حجز حصة ذري، سقف بيانات، أوزان العمليات،
فصل فحوص الصحة، إعادة الطلب الآمن، تصنيف المهل، جسم مقطوع، ترويسات متناقضة،
مفاتيح موارد مركبة، حقول غير معروفة، ومصفوفة أعطال لكل أداة.

بنود دفعة ٨ (high): ١٠٣٩–١٠٥٠.
"""
from __future__ import annotations

# --------------------------------------------------------------- ١٠٣٩ التوازي

DEFAULT_PARALLEL = {
    "slack": 4, "github": 6, "google": 5, "notion": 3, "dropbox": 3,
    "supabase": 4, "default": 2,
}


class ConcurrencyGuard:
    """حد توازٍ منفصل لكل مزود؛ اللي بيزيد يستنى دوره مش بيفتح اتصال (البند ١٠٣٩)."""

    def __init__(self, limits=None):
        self.limits = dict(DEFAULT_PARALLEL, **(limits or {}))
        self.active = {}

    def limit_for(self, provider: str) -> int:
        return int(self.limits.get(provider, self.limits["default"]))

    def enter(self, provider: str) -> dict:
        cap = self.limit_for(provider)
        used = self.active.get(provider, 0)
        if used >= cap:
            return {"ok": False, "provider": provider, "wait": True, "cap": cap,
                    "verdict": f"{provider}: الحد {cap} استدعاء متزامن — الطلب ده يستنى دوره"}
        self.active[provider] = used + 1
        return {"ok": True, "provider": provider, "active": used + 1, "cap": cap,
                "verdict": f"{provider}: {used + 1}/{cap} شغال"}

    def exit(self, provider: str) -> dict:
        used = max(0, self.active.get(provider, 0) - 1)
        self.active[provider] = used
        return {"ok": True, "provider": provider, "active": used,
                "verdict": f"{provider}: {used}/{self.limit_for(provider)} شغال"}


# --------------------------------------------------------------- ١٠٤٠ الحصة

def reserve_quota(store: dict, key: str, units: int, limit: int) -> dict:
    """حجز وحدات الحصة ذريًا: مهمتين متزامنتين مش بياخدوا نفس الوحدة (البند ١٠٤٠)."""
    used = int(store.get(key, 0))
    need = max(0, int(units))
    if used + need > int(limit):
        return {"ok": False, "used": used, "need": need, "limit": int(limit),
                "verdict": f"مفيش وحدات كافية ({used}+{need} من {limit}) — الطلب مؤجل"}
    store[key] = used + need
    return {"ok": True, "reservation": f"{key}#{used + need}", "used": store[key],
            "limit": int(limit), "verdict": f"اتحجز {need} — المستهلك {store[key]} من {limit}"}


def release_quota(store: dict, key: str, units: int) -> dict:
    """الحجز بيترجع لو الطلب ماتنفذش فعلاً (البند ١٠٤٠)."""
    used = int(store.get(key, 0))
    back = min(used, max(0, int(units)))
    store[key] = used - back
    return {"ok": True, "used": store[key], "released": back,
            "verdict": f"اتحرر {back} — المستهلك بقى {store[key]}"}


# --------------------------------------------------------------- ١٠٤١–١٠٤٢ التكلفة

def egress_cap(used_bytes: int, incoming: int, cap_bytes: int) -> dict:
    """سقف نقل شهري: التنزيلات الاختيارية بتقف عند السقف (البند ١٠٤١)."""
    total = int(used_bytes) + int(incoming)
    if total > int(cap_bytes):
        return {"ok": False, "used": int(used_bytes), "cap": int(cap_bytes),
                "verdict": "سقف البيانات الشهري اتعدى — التنزيلات الاختيارية متوقفة"}
    return {"ok": True, "used": total, "cap": int(cap_bytes),
            "verdict": f"استهلك {total} من {cap_bytes} بايت"}


def op_weight(operation: str, filters: int = 0) -> dict:
    """وزن العملية بيتحسب قبل التنفيذ؛ المرشحات الكتير أغلى (البند ١٠٤٢)."""
    base = {"list": 1, "get": 1, "search": 5, "export": 20, "download": 20}.get(
        str(operation or "").lower(), 3)
    extra = max(0, int(filters) - 2) * 2
    return {"ok": True, "weight": base + extra, "base": base, "filters": int(filters),
            "verdict": f"وزن {base + extra} للعملية {operation} بـ{filters} مرشح"}


def prefer_single_query(plan) -> dict:
    """استعلام واحد محدود أحسن من سلسلة استعلامات واسعة (البند ١٠٤٢)."""
    steps = list(plan or [])
    wide = [s for s in steps if s.get("filters", 0) <= 2 and s.get("limit", 0) > 100]
    if len(steps) > 1 and wide:
        return {"ok": False, "wide": len(wide),
                "verdict": f"{len(steps)} استعلام وفيهم {len(wide)} واسع — نجمعهم في استعلام واحد بحد"}
    return {"ok": True, "verdict": f"خطة بـ{len(steps)} استعلام مقبول"}


# --------------------------------------------------------------- ١٠٤٣ فحوص الصحة

HEALTH_ENDPOINTS = {
    "slack": ("auth.test", 1), "github": ("/rate_limit", 1), "google": ("/userinfo", 1),
    "notion": ("/v1/users/me", 1), "dropbox": ("/2/users/get_current_account", 1),
    "supabase": ("/rest/v1/?select=1", 1),
}


def health_endpoint(service: str) -> dict:
    """فحص اتصال خفيف من غير كتابة أو بحث ثقيل، باستهلاك مسجّل لوحده (البند ١٠٤٣)."""
    found = HEALTH_ENDPOINTS.get(str(service or "").lower())
    if not found:
        return {"ok": False, "verdict": f"مفيش فحص خفيف معروف لـ{service} — منستعملش كتابة كفحص"}
    endpoint, cost = found
    return {"ok": True, "endpoint": endpoint, "cost": cost, "bucket": "health",
            "verdict": f"فحص {service} على {endpoint} باستهلاك {cost} في بند الفحص بس"}


def health_cost_breakdown(health: int, student: int) -> dict:
    """استهلاك الفحص منفصل عن استهلاك الطالب (البند ١٠٤٣)."""
    return {"ok": True, "health": int(health), "student": int(student),
            "verdict": f"الفحص {health} والطالب {student} — منفصلين"}


# --------------------------------------------------------------- ١٠٤٤–١٠٤٥ الأعطال

SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


def retry_decision(method: str, idempotent: bool, state_readable: bool = False) -> dict:
    """انقطاع بعد الإرسال مش دليل إن الخدمة مانفذتش (البند ١٠٤٤)."""
    verb = str(method or "GET").upper()
    if verb in SAFE_METHODS:
        return {"ok": True, "retry": True, "verdict": f"{verb} آمن لإعادة الإرسال"}
    if idempotent:
        return {"ok": True, "retry": True,
                "verdict": f"{verb} بمعرّف idempotency — إعادة الإرسال آمنة"}
    if state_readable:
        return {"ok": True, "retry": False, "verify_first": True,
                "verdict": f"{verb} مش آمن — نقرا الحالة الأول وبعدين نقرر"}
    return {"ok": False, "retry": False, "unknown": True,
            "verdict": "النتيجة مش معروفة — منعيدش الكتابة ومنقول للطالب إنها غير مؤكدة"}


TIMEOUT_KINDS = {
    "connect": "الخدمة مش بتفتح اتصال — غالبًا مشكلة شبكة أو الخدمة واقفة",
    "read": "الاتصال اتفتح والخدمة بطيئة في الرد",
    "write": "الاتصال اتفتح والبيانات مش بتتبعت كاملة",
    "pool": "مفيش اتصال متاح في البركة — كل الاتصالات مشغولة",
}


def classify_timeout(kind: str, switch_provider: bool = False) -> dict:
    """أنواع المهلة منفصلة، ومش كل مهلة سببها المزود (البند ١٠٤٥)."""
    message = TIMEOUT_KINDS.get(str(kind or "").lower())
    if not message:
        return {"ok": False, "verdict": f"نوع مهلة غير معروف: {kind}"}
    return {"ok": False, "kind": kind, "message": message,
            "switch_provider": bool(switch_provider and kind == "connect"),
            "verdict": message + ("" if kind == "connect" else " — منبدلش المزود تلقائيًا")}


# --------------------------------------------------------------- ١٠٤٦–١٠٤٧ اختبارات النقل

class TruncatedBody(Exception):
    """الاتصال اتقطع بعد جزء من الجسم."""


def read_stream(chunks, declared_length: int | None = None) -> dict:
    """جسم مقطوع مبيتمررش للنموذج، والاتصال بيترجع (البند ١٠٤٦)."""
    body = b""
    truncated = False
    try:
        for chunk in chunks:
            body += chunk
    except TruncatedBody:
        truncated = True
    except Exception:
        truncated = True
    if truncated:
        return {"ok": False, "body": None, "got": len(body),
                "verdict": "الاتصال اتقطع في نص الجسم — الجسم المقطوع مرفوض"}
    if declared_length is not None and len(body) != int(declared_length):
        return {"ok": False, "body": None, "got": len(body), "declared": int(declared_length),
                "verdict": f"الجسم ناقص ({len(body)} من {declared_length}) — مرفوض"}
    if not body:
        return {"ok": False, "body": None, "verdict": "جسم فاضي — مرفوض"}
    return {"ok": True, "body": body, "verdict": f"جسم كامل ({len(body)} بايت)"}


def check_headers(headers: dict, actual_length: int) -> dict:
    """ترويسات مفقودة أو متناقضة بترجع خطأ محدد مش انهيار (البند ١٠٤٧)."""
    low = {str(k).lower(): str(v) for k, v in (headers or {}).items()}
    ctype = low.get("content-type", "")
    declared = low.get("content-length")
    if not ctype:
        return {"ok": False, "error": "content-type_missing",
                "verdict": "مفيش Content-Type — الرد مرفوض"}
    if "json" not in ctype and "text" not in ctype:
        return {"ok": False, "error": "content-type_unsupported", "type": ctype,
                "verdict": f"نوع محتوى مش مدعوم: {ctype}"}
    if declared is not None:
        try:
            if int(declared) != int(actual_length):
                return {"ok": False, "error": "length_mismatch",
                        "declared": int(declared), "actual": int(actual_length),
                        "verdict": f"الحجم المعلن {declared} مش الحقيقي {actual_length} — منثقش فيه"}
        except ValueError:
            return {"ok": False, "error": "length_unparsable",
                    "verdict": f"حجم معلن مش رقم: {declared}"}
    return {"ok": True, "verdict": "ترويسات متوافقة"}


# --------------------------------------------------------------- ١٠٤٨–١٠٤٩ الهوية والحقول

def resource_key(provider: str, account: str, resource_id: str) -> dict:
    """نفس المعرف في خدمتين مختلفتين مش نفس المورد (البند ١٠٤٨)."""
    if not all(str(p or "").strip() for p in (provider, account, resource_id)):
        return {"ok": False, "verdict": "مفتاح المورد ناقص — منربطش سجل بمورد مش معروف"}
    return {"ok": True, "key": f"{provider}:{account}:{resource_id}",
            "verdict": f"مفتاح مركب {provider}/{account}/{resource_id}"}


def parse_payload(payload: dict, required, schema_version_field: str = "schema") -> dict:
    """الحقول الزيادة بتتجاهل، والرفض بس لو تغيّر معنى العقد (البند ١٠٤٩)."""
    data = dict(payload or {})
    known = set(required or [])
    extra = sorted(k for k in data if k not in known and k != schema_version_field)
    missing = [k for k in known if k not in data]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "حقول مطلوبة ناقصة: " + "، ".join(missing)}
    if schema_version_field in data and data[schema_version_field] not in ("v1", 1, None):
        return {"ok": False, "schema": data[schema_version_field],
                "verdict": f"عقد الاستجابة اتغير ({data[schema_version_field]}) — محتاج تحديث"}
    return {"ok": True, "data": {k: data[k] for k in known}, "ignored": extra,
            "verdict": (f"اتجاهل {len(extra)} حقل زيادة" if extra else "كل الحقول معروفة")}


# --------------------------------------------------------------- ١٠٥٠ مصفوفة الأعطال

MATRIX_CASES = (
    ("نجاح", True), ("فشل", False), ("صفر نتائج", False),
    ("بيانات ناقصة", False), ("نوع خاطئ", False), ("مهلة", False),
)


def failure_matrix(tools) -> dict:
    """مصفوفة حالات لكل أداة من تعريفها، من غير اتصال بأي خدمة حقيقية (البند ١٠٥٠)."""
    cases = []
    for tool in tools or []:
        name = tool.get("name") or tool.get("tool") or "?"
        for kind, expect_ok in MATRIX_CASES:
            cases.append({
                "tool": name, "kind": kind, "expect_ok": expect_ok,
                "expect": "نتيجة" if expect_ok else "رسالة خطأ آمنة بالعربي",
            })
    return {"cases": cases, "count": len(cases),
            "tools": len(list(tools or [])),
            "verdict": f"{len(list(tools or []))} أداة × {len(MATRIX_CASES)} حالة = {len(cases)} حالة"}


def run_case(handler, case: dict) -> dict:
    """تنفيذ حالة على mock: نجاح لازم يرجّع نتيجة، وفشل لازم يرجّع رسالة مش استثناء."""
    try:
        out = handler(case)
    except Exception as exc:  # noqa: BLE001 - الحالة نفسها بتختبر الاستثناءات
        return {"ok": False, "case": case, "raised": type(exc).__name__,
                "verdict": f"{case['tool']}/{case['kind']}: استثناء مش متوقع {type(exc).__name__}"}
    if case["expect_ok"] and not out:
        return {"ok": False, "case": case,
                "verdict": f"{case['tool']}/{case['kind']}: متوقع نتيجة وجا فاضي"}
    if not case["expect_ok"]:
        message = str(out or "")
        if not message:
            return {"ok": False, "case": case,
                    "verdict": f"{case['tool']}/{case['kind']}: مفيش رسالة خطأ"}
        if not any("\u0600" <= ch <= "\u06ff" for ch in message):
            return {"ok": False, "case": case,
                    "verdict": f"{case['tool']}/{case['kind']}: رسالة الخطأ مش بالعربي"}
    return {"ok": True, "case": case, "verdict": f"{case['tool']}/{case['kind']}: سليم"}

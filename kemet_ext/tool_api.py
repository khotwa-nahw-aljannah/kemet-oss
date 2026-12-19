"""التعامل مع واجهات الخدمات: بيئة الاختبار، القراءة ذات الأثر، نطاق OAuth وعمره
وتجديده، صحة الاعتماد، نقطة النهاية والإصدار، تغيّر المخطط، والترقيم.

بنود دفعة ٨: ٩٥٥–٩٦٨.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

# ---------------------------------------------------------------- ٩٥٥ البيئة

def environment(env: str, key_prefix: str = "") -> dict:
    """بيئة كل اتصال صريحة، وممنوع خلط مفاتيح اختبار وإنتاج (البند ٩٥٥)."""
    name = str(env or "").strip().lower()
    if name not in ("test", "production"):
        return {"ok": False, "env": name, "verdict": "البيئة مش محددة — مفيش اتصال"}
    prefix = str(key_prefix or "").lower()
    looks_test = prefix.startswith(("sk_test", "test_", "pk_test", "rk_test"))
    looks_live = prefix.startswith(("sk_live", "live_", "pk_live", "rk_live"))
    if name == "test" and looks_live:
        return {"ok": False, "env": name, "verdict": "مفتاح إنتاج في بيئة اختبار — مرفوض"}
    if name == "production" and looks_test:
        return {"ok": False, "env": name, "verdict": "مفتاح اختبار في بيئة إنتاج — مرفوض"}
    return {"ok": True, "env": name, "badge": "اختبار" if name == "test" else "",
            "verdict": ("بيئة اختبار — هيظهر عليها علامة اختبار" if name == "test"
                        else "بيئة إنتاج")}


# ---------------------------------------------------------------- ٩٥٦ القراءة الآمنة

READ_WITH_SIDE_EFFECTS = ("mark_read", "open", "view", "track", "download", "increment",
                          "touch", "visit", "heartbeat", "register_view")


def read_is_safe(action: str, documented_side_effect: bool = False) -> dict:
    """GET مش دليل إن العملية بلا أثر (البند ٩٥٦)."""
    name = str(action or "").lower()
    hidden = documented_side_effect or any(mark in name for mark in READ_WITH_SIDE_EFFECTS)
    if hidden:
        return {"safe": False, "needs_write_controls": True,
                "verdict": "العملية بتسيب أثر في الخدمة — بتتعامل ككتابة مش قراءة"}
    return {"safe": True, "needs_write_controls": False, "verdict": "قراءة بلا أثر"}


# ---------------------------------------------------------------- ٩٥٧–٩٥٩ OAuth

def scope_check(granted, needed, policy) -> dict:
    """الصلاحيات الممنوحة بتتقارن بالمطلوب وبالسياسة (البند ٩٥٧)."""
    have = {str(s) for s in granted or []}
    want = {str(s) for s in needed or []}
    allowed = {str(s) for s in policy or []}
    missing = sorted(want - have)
    extra = sorted(have - want)
    over = sorted(set(extra) - allowed)
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "صلاحيات ناقصة للعملية: " + "، ".join(missing)}
    if over:
        return {"ok": False, "over": over,
                "verdict": "صلاحيات أكبر من المطلوب ومش في السياسة: " + "، ".join(over)}
    return {"ok": True, "missing": [], "over": [],
            "verdict": f"الصلاحيات مناسبة ({len(want)} مطلوبة)"}


def token_life(token: dict, now: str, min_minutes: int = 5) -> dict:
    """الرمز المنتهي بيتجدد من مسار OAuth الرسمي من غير ما يظهر (البند ٩٥٨)."""
    try:
        expires = datetime.fromisoformat(str(token.get("expires_at")))
        current = datetime.fromisoformat(str(now))
    except (ValueError, TypeError):
        return {"ok": False, "state": "مجهول",
                "verdict": "عمر الرمز غير معروف — مفيش تنفيذ"}
    left = (expires - current).total_seconds() / 60
    if left <= 0:
        return {"ok": False, "state": "منتهي", "refresh": True,
                "verdict": "رمز الوصول انتهى — محتاج تجديد من مسار OAuth الرسمي"}
    if left < int(min_minutes):
        return {"ok": True, "state": "قريب ينتهي", "refresh": True,
                "verdict": f"باقي {left:.0f} دقيقة على انتهاء الرمز — يتجدد قبل الاستدعاء"}
    return {"ok": True, "state": "صالح", "refresh": False,
            "verdict": f"الرمز صالح {left:.0f} دقيقة"}


def refresh_lock(locks: dict, account: str, now: float) -> dict:
    """تجديد متزامن لنفس الحساب: قفل قصير وقراءة تانية بعده (البند ٩٥٩)."""
    key = str(account)
    held = locks.get(key)
    if held and float(held) > float(now):
        return {"acquire": False, "wait_until": held,
                "verdict": "فيه تجديد شغال لنفس الحساب — نستنى ونقرأ الرمز الجديد"}
    locks[key] = float(now) + 30
    return {"acquire": True, "release_at": locks[key],
            "verdict": "القفل اتاخد — التجديد مرة واحدة بس"}


# ---------------------------------------------------------------- ٩٦٠–٩٦١ الاعتماد

def credential_health(probe_ok: bool | None, at: str) -> dict:
    """صحة الاعتماد بتتفحص بنداء خفيف من غير طباعة المفتاح (البند ٩٦٠)."""
    state = "unknown" if probe_ok is None else ("valid" if probe_ok else "invalid")
    return {"state": state, "checked_at": at,
            "verdict": {"valid": "الاعتماد شغال", "invalid": "الاعتماد مش صالح",
                        "unknown": "حالة الاعتماد مش معروفة"}[state]}


ACCOUNT_HINTS = ("account_disabled", "not_activated", "subscription", "quota",
                 "billing", "plan_required", "project_disabled")


def key_or_account_error(code: int, detail: str = "") -> dict:
    """مشكلة الحساب مش مشكلة المفتاح (البند ٩٦١)."""
    low = str(detail or "").lower()
    if any(hint in low for hint in ACCOUNT_HINTS):
        return {"kind": "حساب", "fix_by_key_change": False,
                "verdict": "المشكلة في الحساب أو الاشتراك مش في المفتاح — تغيير المفتاح مش هيحلها"}
    if int(code) in (401, 403):
        return {"kind": "اعتماد", "fix_by_key_change": True,
                "verdict": "الاعتماد نفسه مش صالح — محتاج تجديد من صاحبه"}
    return {"kind": "غير معروف", "fix_by_key_change": False,
            "verdict": "سبب الرفض مش واضح — محتاج مراجعة"}


# ---------------------------------------------------------------- ٩٦٢–٩٦٥ الإصدار

ENDPOINTS = {"gmail": ("https://gmail.googleapis.com/gmail/v1", "v1"),
             "calendar": ("https://www.googleapis.com/calendar/v3", "v3"),
             "drive": ("https://www.googleapis.com/drive/v3", "v3"),
             "slack": ("https://slack.com/api", "web-api"),
             "notion": ("https://api.notion.com/v1", "2022-06-28")}


def endpoint_of(service: str, version: str | None = None) -> dict:
    """نقطة النهاية الرسمية مثبّتة، وممنوع تتكوّن من نص حر (البند ٩٦٢)."""
    entry = ENDPOINTS.get(str(service).lower())
    if entry is None:
        return {"ok": False, "verdict": f"مفيش نقطة نهاية رسمية مسجلة لـ{service}"}
    base, pinned = entry
    if version and str(version) != pinned:
        return {"ok": False, "base": base, "version": pinned,
                "verdict": f"الإصدار {version} مش المثبّت ({pinned}) لـ{service}"}
    return {"ok": True, "base": base, "version": pinned,
            "verdict": f"{service}: {base} (إصدار {pinned})"}


def safe_endpoint_url(base: str, action: str) -> dict:
    """المسار بيتضاف على نقطة النهاية المثبّتة، ومش من مدخلات النموذج (البند ٩٦٢)."""
    path = str(action or "").strip()
    if re.search(r"^[a-z]+://|\.\.|%2e%2e|//", path, re.I):
        return {"ok": False, "verdict": "مسار غريب أو عنوان كامل — مرفوض"}
    return {"ok": True, "url": f"{base.rstrip('/')}/{path.lstrip('/')}",
            "verdict": "المسار مبني على نقطة النهاية المثبّتة"}


def api_version(operation: str, designed: str, requested: str | None = None) -> dict:
    """كل عملية مربوطة بالإصدار اللي اتصممت له (البند ٩٦٣)."""
    if requested and str(requested) != str(designed):
        return {"ok": False, "designed": designed, "requested": requested,
                "verdict": f"{operation} اتصممت على {designed} وطلب {requested} — مرفوض"}
    return {"ok": True, "version": designed, "verdict": f"{operation} على إصدار {designed}"}


def schema_drift(baseline, current) -> dict:
    """اختفاء حقل جوهري من الاستجابة بيوقف العملية (البند ٩٦٤)."""
    base = set(baseline or [])
    now = set(current or [])
    missing = sorted(base - now)
    added = sorted(now - base)
    if missing:
        return {"ok": False, "missing": missing, "added": added,
                "verdict": "حقول اختفت من الاستجابة: " + "، ".join(missing) + " — العملية متوقفة"}
    if added:
        return {"ok": True, "missing": [], "added": added,
                "verdict": "حقول جديدة ظهرت — مقبولة للمراجعة"}
    return {"ok": True, "missing": [], "added": [], "verdict": "المخطط زي ما هو"}


def account_version(connection: dict, wanted: str) -> dict:
    """إصدار API على مستوى الاتصال مش الخدمة (البند ٩٦٥)."""
    own = connection.get("version")
    if not own:
        return {"ok": False, "verdict": "الاتصال من غير إصدار مسجل"}
    if str(own) != str(wanted):
        return {"ok": False, "own": own,
                "verdict": f"الاتصال ده على {own} مش {wanted} — ممنوع نستخدم إعدادات حساب تاني"}
    return {"ok": True, "version": own, "verdict": f"إصدار الاتصال {own}"}


# ---------------------------------------------------------------- ٩٦٦–٩٦٨ الترقيم

def page_param(mode: str, internal_page: int) -> dict:
    """بعض الواجهات بتبدأ صفحاتها من صفر وبعضها من واحد (البند ٩٦٦)."""
    if mode not in ("zero", "one"):
        return {"ok": False, "verdict": "نمط ترقيم غير معروف للعملية"}
    page = int(internal_page)
    out = page - 1 if mode == "zero" else page
    return {"ok": True, "mode": mode, "param": max(0, out),
            "verdict": f"الصفحة الداخلية {page} بتبقى {max(0, out)} عند المزود"}


def more_pages(response: dict) -> dict:
    """لو فيه صفحات تانية لازم تظهر للمستخدم إن النتائج جزئية (البند ٩٦٧)."""
    cursor = response.get("next_cursor") or response.get("next_page") or response.get("next")
    has_more = bool(response.get("has_more")) or bool(cursor)
    return {"has_more": has_more, "cursor": cursor,
            "verdict": ("فيه صفحات تانية — المعروض جزء من النتائج" if has_more
                        else "دي كل النتائج")}


def cursor_guard(used, cursor: str) -> dict:
    """مؤشر اتعاد استخدامه = الترقيم مش مستقر (البند ٩٦٨)."""
    seen = list(used or [])
    if not cursor:
        return {"ok": True, "stop": True, "verdict": "مفيش مؤشر تالي — التصفح خلص"}
    if str(cursor) in {str(s) for s in seen}:
        return {"ok": False, "stop": True, "repeated": cursor,
                "verdict": "المؤشر اتكرر — صفحات النتائج مش مستقرة، بنوقف"}
    return {"ok": True, "stop": False, "verdict": "مؤشر جديد — نكمل"}

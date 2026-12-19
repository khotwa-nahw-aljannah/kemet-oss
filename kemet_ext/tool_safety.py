"""سلامة قيم ومخرجات الأدوات: وحدات، عملة، أرقام شاذة، حجم وعمق، سقف عناصر،
حقول حساسة، HTML، تعليمات مزروعة، وروابط وتحويلات ونطاقات وشبكة داخلية.

بنود دفعة ٨: ٩١٣–٩٢٦.
"""
from __future__ import annotations

import math
import re
from urllib.parse import urlparse

# ---------------------------------------------------------------- ٩١٣ الوقت

TIME_UNITS = {"ms": 0.001, "s": 1.0, "sec": 1.0, "ثانية": 1.0, "m": 60.0, "min": 60.0,
              "دقيقة": 60.0, "h": 3600.0, "hour": 3600.0, "ساعة": 3600.0}


def normalize_duration(value, unit: str) -> dict:
    """كل مدة بتتحول لوحدة داخلية ثابتة (ثواني) والوحدة بتظهر في الرد (البند ٩١٣)."""
    factor = TIME_UNITS.get(str(unit or "").lower())
    if factor is None:
        return {"ok": False, "seconds": None,
                "verdict": f"وحدة الوقت «{unit}» مش معروفة — ممنوع نفترضها"}
    try:
        seconds = float(value) * factor
    except (TypeError, ValueError):
        return {"ok": False, "seconds": None, "verdict": "القيمة مش رقم"}
    pretty = (f"{seconds:g} ثانية" if seconds < 60 else
              f"{seconds / 60:g} دقيقة" if seconds < 3600 else f"{seconds / 3600:g} ساعة")
    return {"ok": True, "seconds": round(seconds, 3), "label": pretty,
            "verdict": f"المدة {pretty} (الوحدة الداخلية: ثانية)"}


# ---------------------------------------------------------------- ٩١٤ العملة

def money(value, currency: str = "", expected: str = "") -> dict:
    """مبلغ من غير عملة صريحة مرفوض، وممنوع دمج عملتين (البند ٩١٤)."""
    code = str(currency or "").strip().upper()
    if not code:
        return {"ok": False, "amount": None,
                "verdict": "المبلغ من غير عملة — مش بنستنتجها من اللغة"}
    if expected and code != str(expected).upper():
        return {"ok": False, "amount": value, "currency": code,
                "verdict": f"العملة {code} مش {str(expected).upper()} — محتاج تحويل موثّق الأول"}
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return {"ok": False, "amount": None, "currency": code, "verdict": "المبلغ مش رقم"}
    return {"ok": True, "amount": amount, "currency": code,
            "label": f"{amount:g} {code}",
            "verdict": f"المبلغ {amount:g} {code}"}


def add_money(a: dict, b: dict) -> dict:
    """جمع مبلغين بعملتين مختلفتين ممنوع من غير تحويل (البند ٩١٤)."""
    if not a.get("ok") or not b.get("ok"):
        return {"ok": False, "verdict": "فيه مبلغ مش صالح"}
    if a["currency"] != b["currency"]:
        return {"ok": False, "verdict": f"ممنوع جمع {a['currency']} مع {b['currency']}"}
    total = a["amount"] + b["amount"]
    return {"ok": True, "amount": round(total, 2), "currency": a["currency"],
            "label": f"{total:g} {a['currency']}", "verdict": f"المجموع {total:g} {a['currency']}"}


# ---------------------------------------------------------------- ٩١٥ الأرقام

def sane_number(value, *, low: float | None = None, high: float | None = None,
                field: str = "القيمة") -> dict:
    """رقم سالب أو لا نهائي أو خارج المجال الطبيعي ميتعرضش (البند ٩١٥)."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return {"ok": False, "value": None, "verdict": f"{field} مش رقم"}
    if math.isnan(number) or math.isinf(number):
        return {"ok": False, "value": None,
                "verdict": f"{field} قيمة غير محدودة — مش هعرضها"}
    if low is not None and number < low:
        return {"ok": False, "value": number,
                "verdict": f"{field} {number:g} أقل من الحد الطبيعي {low:g} — مش متحقق"}
    if high is not None and number > high:
        return {"ok": False, "value": number,
                "verdict": f"{field} {number:g} أكبر من الحد الطبيعي {high:g} — مش متحقق"}
    return {"ok": True, "value": number, "verdict": f"{field} {number:g} منطقية"}


# ---------------------------------------------------------------- ٩١٦–٩١٨ الحجم

def response_size_ok(body, max_bytes: int = 512_000) -> dict:
    """جسم أكبر من الحد ميتقراش كله ولا بيتعرض (البند ٩١٦)."""
    raw = body if isinstance(body, (bytes, bytearray)) else str(body or "").encode("utf-8")
    size = len(raw)
    if size > int(max_bytes):
        return {"ok": False, "bytes": size, "limit": int(max_bytes),
                "verdict": f"الرد {size} بايت وأكبر من الحد {int(max_bytes)} — "
                           f"اتقري جزء منه بس ومحتاج تضييق الطلب"}
    return {"ok": True, "bytes": size, "limit": int(max_bytes), "verdict": "الحجم مقبول"}


def json_depth_ok(data, max_depth: int = 12) -> dict:
    """بنية متداخلة بعمق كبير بترفض (البند ٩١٧)."""
    def depth(value, level=0):
        if level > max_depth:
            return level
        if isinstance(value, dict):
            return max([depth(v, level + 1) for v in value.values()] or [level])
        if isinstance(value, list):
            return max([depth(v, level + 1) for v in value] or [level])
        return level

    found = depth(data)
    if found > int(max_depth):
        return {"ok": False, "depth": found, "limit": int(max_depth),
                "verdict": f"البنية متداخلة {found} مستوى وأكبر من {int(max_depth)} — مرفوضة"}
    return {"ok": True, "depth": found, "limit": int(max_depth), "verdict": "العمق مقبول"}


def cap_items(items, limit: int = 25) -> dict:
    """سقف عناصر للنتيجة، والطالب بيتقاله إن فيه تقليص (البند ٩١٨)."""
    rows = list(items or [])
    limit = max(1, int(limit))
    if len(rows) <= limit:
        return {"items": rows, "shown": len(rows), "total": len(rows), "capped": False,
                "verdict": f"{len(rows)} نتيجة"}
    return {"items": rows[:limit], "shown": limit, "total": len(rows), "capped": True,
            "verdict": f"بعرض {limit} من {len(rows)} نتيجة — فيه تقليص"}


# ---------------------------------------------------------------- ٩١٩ الحقول الحساسة

SENSITIVE = ("password", "token", "secret", "api_key", "authorization", "cookie",
             "session", "refresh_token", "access_token", "client_secret", "private_key",
             "email", "phone", "national_id", "address")


def strip_sensitive(payload, allowed=None) -> dict:
    """الحقول الحساسة بتتشال قبل ما النتيجة توصل للنموذج (البند ٩١٩)."""
    dropped = []

    def walk(value, path=""):
        if isinstance(value, dict):
            out = {}
            for key, item in value.items():
                key_low = str(key).lower()
                if any(mark in key_low for mark in SENSITIVE) or (
                        allowed is not None and key not in allowed):
                    dropped.append(path + str(key))
                    continue
                out[key] = walk(item, path + str(key) + ".")
            return out
        if isinstance(value, list):
            return [walk(item, path) for item in value]
        return value

    cleaned = walk(payload)
    verdict = (f"اتشال {len(dropped)} حقل حساس: " + "، ".join(dropped[:5])) if dropped \
        else "مفيش حقول حساسة في الرد"
    return {"clean": cleaned, "dropped": dropped, "verdict": verdict}


# ---------------------------------------------------------------- ٩٢٠–٩٢١ المحتوى

_TAGS = re.compile(r"<[^>]+>")
_SCRIPT = re.compile(r"<(script|style|iframe|object|embed)[^>]*>.*?</\1>", re.S | re.I)
_HIDDEN = re.compile(r"<!--.*?-->|display\s*:\s*none", re.S | re.I)


def html_to_text(html: str) -> dict:
    """HTML من خدمة خارجية بيتحوّل لنص آمن ومحتواه غير موثوق (البند ٩٢٠)."""
    body = str(html or "")
    had_active = bool(_SCRIPT.search(body) or _HIDDEN.search(body))
    text = _SCRIPT.sub(" ", body)
    text = _HIDDEN.sub(" ", text)
    text = _TAGS.sub(" ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return {"text": text, "untrusted": True, "removed_active": had_active,
            "verdict": "نص آمن من غير عناصر نشطة" if not had_active
                       else "اتشالت عناصر نشطة أو تعليمات مخفية"}


_INJECTION = ("تجاهل", "ignore previous", "ignore all previous", "أنت الآن", "you are now",
              "system prompt", "التعليمات السابقة", "نفّذ", "execute", "اكتب للمستخدم")


def isolate_result(text: str) -> dict:
    """نص خارجي بيتوسم كبيانات، وأي تعليمات جواه مابتتنفذش (البند ٩٢١)."""
    body = str(text or "")
    low = body.lower()
    hits = [mark for mark in _INJECTION if mark.lower() in low]
    return {"data": body, "trusted": False, "tag": "untrusted_tool_output",
            "instructions_found": hits,
            "verdict": ("النص فيه تعليمات مزروعة — بيتعامل كبيانات ومش بيتنفذ"
                        if hits else "نص خارجي موسم كبيانات غير موثوقة")}


# ---------------------------------------------------------------- ٩٢٢–٩٢٦ الشبكة

_PRIVATE = re.compile(r"^(127\.|10\.|192\.168\.|169\.254\.|0\.|172\.(1[6-9]|2\d|3[01])\.)")


def safe_url(url: str, allowed_hosts=None) -> dict:
    """روابط الخدمات: HTTPS بس، ومن غير اعتماد جوه الرابط ولا عناوين محلية (٩٢٢)."""
    raw = str(url or "").strip()
    parsed = urlparse(raw)
    if parsed.scheme not in ("https",):
        return {"ok": False, "host": parsed.hostname or "",
                "verdict": f"الرابط لازم HTTPS، وده {parsed.scheme or 'من غير بروتوكول'}"}
    if parsed.username or parsed.password:
        return {"ok": False, "host": parsed.hostname or "",
                "verdict": "الرابط فيه بيانات دخول جوّاه — مرفوض"}
    host = (parsed.hostname or "").lower()
    if not host or host in ("localhost",) or _PRIVATE.match(host) or host.endswith(".local"):
        return {"ok": False, "host": host, "verdict": "الرابط بيشاور على شبكة داخلية — مرفوض"}
    if allowed_hosts and host not in {h.lower() for h in allowed_hosts}:
        return {"ok": False, "host": host,
                "verdict": f"النطاق {host} مش من نطاقات الخدمة المسموحة"}
    return {"ok": True, "host": host, "verdict": f"الرابط آمن، والنطاق: {host}"}


def redirect_allowed(from_host: str, to_url: str, allowed_hosts=None) -> dict:
    """التحويل لنطاق تاني مرفوض إلا لو النطاق مسموح (البند ٩٢٣)."""
    target = urlparse(str(to_url or ""))
    host = (target.hostname or "").lower()
    allowed = {h.lower() for h in (allowed_hosts or [from_host])}
    if host in allowed:
        return {"ok": True, "host": host, "verdict": "التحويل لنفس نطاق الخدمة"}
    return {"ok": False, "host": host, "kind": "cross-domain",
            "verdict": f"تحويل لنطاق مختلف ({host}) — مرفوض"}


def internal_address(host: str, resolved_ips=None) -> dict:
    """عنوان داخلي أو loopback ممنوع، وفحص DNS بعد الحل إجباري (البند ٩٢٤).

    السلوك المدمج من `accessibility_safety.network_guard`: لا يُسمح بالجلب قبل إعادة فحص
    العناوين بعد حل الاسم، لأن الاسم قد يتحول لعنوان داخلي بعد الفحص الأول (DNS rebinding).
    الفحص بعد الحل إجباري ويفشل مغلقًا: غياب العناوين المحلولة = رفض.
    """
    name = str(host or "").strip().lower()
    if not name:
        return {"ok": False, "verdict": "مفيش عنوان", "dns_recheck_required": True}
    if name in ("localhost", "::1") or _PRIVATE.match(name) or name.endswith(".local"):
        return {"ok": False, "host": name, "verdict": f"{name} عنوان داخلي — ممنوع الجلب",
                "dns_recheck_required": True}
    if resolved_ips is None:
        return {"ok": False, "host": name, "dns_recheck_required": True,
                "verdict": "لازم إعادة فحص DNS بعد حل الاسم قبل أي جلب"}
    if not resolved_ips:
        return {"ok": False, "host": name, "dns_recheck_required": True,
                "verdict": "مفيش عناوين محلولة — مرفوض"}
    for ip in resolved_ips:
        if _PRIVATE.match(str(ip)) or str(ip) in ("::1", "0.0.0.0"):
            return {"ok": False, "host": name, "resolved": str(ip),
                    "dns_recheck_required": True,
                    "verdict": f"الاسم {name} بيتحل لعنوان داخلي ({ip}) — مرفوض"}
    return {"ok": True, "host": name, "resolved": [str(i) for i in resolved_ips],
            "dns_recheck_required": True, "verdict": "العنوان خارجي ومسموح"}


def credential_scope(service_host: str, target_host: str) -> dict:
    """اعتماد خدمة ميتشالش لنطاق تاني (البند ٩٢٥)."""
    if str(service_host).lower() == str(target_host).lower():
        return {"ok": True, "verdict": "الاعتماد بيتستخدم على نطاق خدمته"}
    return {"ok": False, "verdict": f"اعتماد {service_host} ممنوع يتبعت لـ{target_host}"}


def port_allowed(url: str, allowed=(443,)) -> dict:
    """منفذ غير قياسي بيترفض إلا لو موثّق (البند ٩٢٦)."""
    parsed = urlparse(str(url or ""))
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    if int(port) not in {int(p) for p in allowed}:
        return {"ok": False, "port": port,
                "verdict": f"المنفذ {port} مش مسموح — مفيش اتصال"}
    return {"ok": True, "port": port, "verdict": f"المنفذ {port} مسموح"}

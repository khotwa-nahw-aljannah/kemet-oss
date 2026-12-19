"""حراسة استدعاء الأدوات: TLS، عزل الاعتماد، تنقيح السجلات، أسماء الملفات،
مستويات الصلاحية والقوائم والأدوار، الموافقة والمعاينة، مفتاح إيقاف الكتابة،
تصنيف الأثر، منع التكرار، الإرسال بعد التراجع، وحارس الحذف.

بنود دفعة ٨ (high): ٩٢٧–٩٤٠.
"""
from __future__ import annotations

import hashlib
import re

SECRET_PATTERNS = (
    (r"(?i)(bearer\s+)([A-Za-z0-9._\-]{8,})", r"\1[محجوب]"),
    (r"(?i)(authorization\s*[:=]\s*)([^\r\n]+)", r"\1[محجوب]"),
    (r"(?i)((?:api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|"
     r"password|token|secret)\s*[:=]\s*)['\"]?([^\s'\"،,}]{4,})", r"\1[محجوب]"),
    (r"(?i)(cookie\s*[:=]\s*)(\S+)", r"\1[محجوب]"),
    (r"\b(sk-[A-Za-z0-9]{10,})\b", "[محجوب]"),
    (r"\b(\d{8,10}:[A-Za-z0-9_\-]{20,})\b", "[محجوب]"),
)


def _sha(text: str) -> str:
    return hashlib.sha256(str(text or "").encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------- ٩٢٧ TLS

def tls_settings(config: dict) -> dict:
    """التحقق من الشهادة لازم يفضل شغال — مفيش اتصال غير آمن (البند ٩٢٧)."""
    verify = config.get("verify", True)
    if verify is False or str(verify).lower() in ("false", "0", "none"):
        return {"ok": False, "verify": verify,
                "verdict": "إعداد بيعطّل التحقق من الشهادة — الاتصال مرفوض"}
    return {"ok": True, "verify": verify, "verdict": "التحقق من الشهادة مفعّل"}


# ---------------------------------------------------------------- ٩٢٨–٩٣٠

def build_headers(base: dict, credentials: dict) -> dict:
    """رؤوس المصادقة بتتبني للطلب ده بس، مش بتتعدل في قاموس مشترك (البند ٩٢٨)."""
    headers = dict(base or {})
    for key, value in (credentials or {}).items():
        headers[key] = value
    return headers


def header_isolation(first: dict, second: dict) -> dict:
    """خدمتين مختلفتين ممنوع يتشاركوا Authorization (البند ٩٢٨)."""
    leaked = []
    for header in ("Authorization", "Cookie", "X-Api-Key"):
        if header in first and header in second and first[header] == second[header] \
                and first.get("_service") != second.get("_service"):
            leaked.append(header)
    if leaked:
        return {"ok": False, "leaked": leaked,
                "verdict": "رؤوس مصادقة متشاركة بين خدمتين: " + "، ".join(leaked)}
    return {"ok": True, "leaked": [], "verdict": "كل خدمة ليها رؤوسها"}


def redact(text: str) -> dict:
    """أي مفتاح أو توكن جوه رسالة فشل بيتحجب قبل التسجيل (البند ٩٢٩)."""
    body = str(text or "")
    out = body
    hits = 0
    for pattern, replacement in SECRET_PATTERNS:
        out, count = re.subn(pattern, replacement, out)
        hits += count
    return {"text": out, "redacted": hits,
            "verdict": f"اتحجب {hits} سر من نص الخطأ" if hits else "مفيش أسرار في النص"}


_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def safe_filename(name: str) -> dict:
    """اسم ملف من خدمة خارجية: معرف داخلي للتخزين واسم عرض منظّف (البند ٩٣٠)."""
    original = str(name or "")
    display = original.replace("\\", "/").split("/")[-1]
    display = _CONTROL.sub("", display).strip().lstrip(".")
    if not display:
        display = "ملف"
    internal = "file-" + _sha(original)
    return {"internal_id": internal, "display": display[:120], "original": original,
            "verdict": f"بيتخزن بالمعرف {internal} وبيتعرض باسم {display[:40]}"}


# ---------------------------------------------------------------- ٩٣١–٩٣٣ الصلاحيات

LEVELS = ("read", "write", "admin")
ACTION_LEVEL = {"read": "read", "write": "write", "admin": "admin"}


def permission_level(action_level: str, granted: str) -> dict:
    """مستوى العملية لازم يكون مسموح في المستوى الممنوح (البند ٩٣١)."""
    order = {name: index for index, name in enumerate(LEVELS)}
    if action_level not in order or granted not in order:
        return {"ok": False, "verdict": "مستوى صلاحية غير معروف"}
    if order[action_level] > order[granted]:
        return {"ok": False, "action_level": action_level, "granted": granted,
                "verdict": f"العملية محتاجة صلاحية {action_level} والممنوح {granted}"}
    return {"ok": True, "verdict": f"العملية {action_level} مسموحة في {granted}"}


def allowlisted(action: str, allowlist) -> dict:
    """أي عملية مش في قائمة السماح مش بتتنفذ حتى لو كودها موجود (البند ٩٣٢)."""
    allowed = {str(a) for a in allowlist or []}
    if str(action) in allowed:
        return {"ok": True, "verdict": f"{action} في قائمة السماح"}
    return {"ok": False, "verdict": f"{action} مش في قائمة السماح — ممنوع التنفيذ"}


def role_gate(role: str, required_role: str) -> dict:
    """عملية إدارية مش بتتنفذ لصاحب المحادثة العادي (البند ٩٣٣)."""
    rank = {"user": 0, "owner": 1, "admin": 1, "system": 2}
    if role not in rank or required_role not in rank:
        return {"ok": False, "verdict": "دور غير معروف"}
    if rank[role] < rank[required_role]:
        return {"ok": False, "verdict": "العملية دي مش متاحة لدورك — ومفيش تفاصيل إضافية"}
    return {"ok": True, "verdict": "الدور مسموح للعملية"}


# ---------------------------------------------------------------- ٩٣٤–٩٣٥ الموافقة

def approval_record(service: str, action: str, recipient: str, payload: dict) -> dict:
    """الموافقة بتتربط بتفاصيل العملية وبصمتها (البند ٩٣٤)."""
    fingerprint = _sha(f"{service}|{action}|{recipient}|"
                       f"{sorted((payload or {}).items(), key=lambda kv: str(kv[0]))}")
    return {"service": service, "action": action, "recipient": recipient,
            "payload": dict(payload or {}), "fingerprint": fingerprint,
            "verdict": f"موافقة مربوطة ببصمة الطلب {fingerprint}"}


def approval_valid(record: dict, payload: dict) -> dict:
    """أي تغيّر في حقل جوهري بيبطّل الموافقة (البند ٩٣٤)."""
    if not record:
        return {"ok": False, "verdict": "مفيش موافقة مسجلة"}
    current = _sha(f"{record.get('service')}|{record.get('action')}|"
                   f"{record.get('recipient')}|"
                   f"{sorted((payload or {}).items(), key=lambda kv: str(kv[0]))}")
    if current != record.get("fingerprint"):
        return {"ok": False, "verdict": "الطلب اتغير بعد الموافقة — الموافقة باطلة"}
    return {"ok": True, "verdict": "الموافقة مطابقة للطلب"}


def preview(service: str, action: str, fields: dict) -> dict:
    """معاينة قبل التنفيذ: المستلم والعنوان والمحتوى والحقول المتأثرة (البند ٩٣٥)."""
    keys = ("to", "recipient", "subject", "title", "body", "content", "when", "date")
    shown = {key: fields[key] for key in keys if key in (fields or {})}
    affected = sorted(k for k in (fields or {}) if k not in keys)
    lines = [f"الخدمة: {service}", f"العملية: {action}"]
    for key, value in shown.items():
        lines.append(f"{key}: {value}")
    if affected:
        lines.append("حقول هتتأثر: " + "، ".join(affected))
    return {"preview": lines, "needs_approval": True, "shown": shown,
            "affected": affected,
            "verdict": "دي معاينة — مفيش تنفيذ قبل موافقة صريحة عليها"}


# ---------------------------------------------------------------- ٩٣٦–٩٣٧ الأثر

def write_enabled(env: dict) -> dict:
    """مفتاح إيقاف الكتابة مستقل عن القراءة (البند ٩٣٦)."""
    flag = str(env.get("WRITE_TOOLS_ENABLED", "0")).lower() in ("1", "true", "yes", "on")
    if flag:
        return {"write": True, "read": True, "verdict": "الكتابة مفعّلة"}
    return {"write": False, "read": True,
            "verdict": "الكتابة متوقفة — القراءة شغالة عادي"}


IMPACT_RULES = (
    ("أثر مالي", ("pay", "charge", "purchase", "refund", "transfer", "buy", "subscribe")),
    ("كتابة خارجية", ("send", "create", "update", "post", "delete", "upload", "reply",
                      "insert", "append", "share", "invite")),
    ("عمل محلي", ("format", "convert", "render", "compute", "design", "resize")),
)


def impact_of(action: str) -> dict:
    """اسم update مش معناه خطورة واحدة — التصنيف بيحدد التأكيد المطلوب (البند ٩٣٧)."""
    name = str(action or "").lower()
    for label, marks in IMPACT_RULES:
        if any(name.startswith(mark) or f"_{mark}" in name for mark in marks):
            confirm = {"أثر مالي": "موافقة صريحة على المبلغ والجهة",
                       "كتابة خارجية": "معاينة + موافقة",
                       "عمل محلي": "مفيش تأكيد إضافي"}[label]
            return {"impact": label, "confirm": confirm,
                    "verdict": f"الأثر: {label} — المطلوب: {confirm}"}
    return {"impact": "قراءة", "confirm": "مفيش تأكيد",
            "verdict": "الأثر: قراءة — مفيش تأكيد مطلوب"}


# ---------------------------------------------------------------- ٩٣٨–٩٤٠

def idempotent(store: dict, key: str, run) -> dict:
    """نفس العملية بنفس المفتاح بترجع النتيجة الأولى مش نسخة جديدة (البند ٩٣٨)."""
    if key in store:
        return {"reused": True, "result": store[key],
                "verdict": "الطلب ده اتنفذ قبل كده — رجّعت نفس النتيجة"}
    result = run()
    store[key] = result
    return {"reused": False, "result": result, "verdict": "اتنفذت مرة واحدة واتحفظت"}


def stale_send(task: dict, current_version: int) -> dict:
    """لو الطلب اتغير أو اتلغى بعد الجدولة، الإرسال بيتلغي (البند ٩٣٩)."""
    if task.get("cancelled"):
        return {"send": False, "verdict": "الطلب اتلغى — مفيش إرسال"}
    if int(task.get("version") or 0) != int(current_version):
        return {"send": False, "verdict": "نسخة الطلب اتغيرت — الإرسال بيتلغي"}
    return {"send": True, "verdict": "الطلب زي ما هو — الإرسال ماشي"}


def delete_guard(item: dict, permanent: bool = True, archived: bool = False,
                 confirmed: bool = False) -> dict:
    """الحذف النهائي ممنوع افتراضيًا، ومحتاج تأكيد مستقل (البند ٩٤٠)."""
    name = item.get("title") or item.get("name") or item.get("id") or "العنصر"
    if permanent and not archived:
        return {"ok": False, "action": "archive",
                "verdict": f"«{name}» بيتنقل لأرشيف بدل الحذف النهائي — مش مضمون الرجوع بعده"}
    if permanent and not confirmed:
        return {"ok": False, "action": "confirm",
                "verdict": f"حذف «{name}» نهائي ومش مضمون رجوعه — محتاج تأكيد مستقل"}
    return {"ok": True, "action": "delete" if permanent else "trash",
            "verdict": f"«{name}» اتشال" + (" نهائي" if permanent else " للسلة")}

"""تنفيذ الكتابة بأمان: سجل أثر، مقارنة قبل/بعد، تعديل متزامن، نطاق الحقول،
حظر المدفوعات الحية، الإرسال الجماعي، هوية المرسل والمستلم، حارس المحتوى،
صلاحية الموافقة، حالات العملية، فصل الكتابة عن التحقق، الإلغاء، وقابلية التراجع.

بنود دفعة ٨ (high): ٩٤١–٩٥٤.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

SECRET_IN_TEXT = (
    r"\bsk-[A-Za-z0-9]{10,}", r"\b\d{8,10}:[A-Za-z0-9_\-]{20,}",
    r"(?i)\b(password|passcode|كلمة\s*السر|رمز\s*الدخول)\b",
    r"\b\d{16}\b", r"(?i)\bcvv\b",
)


# ---------------------------------------------------------------- ٩٤١ سجل الأثر

def audit_write(operation: str, resource_id: str, fields, at: str,
                result: str) -> dict:
    """كل كتابة خارجية بتتسجل: العملية والمورد والوقت والحقول المتغيرة (البند ٩٤١)."""
    safe_fields = [f for f in fields or [] if not re.search(
        r"(?i)token|secret|password|cookie|key", str(f))]
    entry = {"operation": operation, "resource": resource_id, "at": at,
             "result": result, "fields": safe_fields}
    return {"entry": entry,
            "verdict": f"اتسجل {operation} على {resource_id} ({result}) بـ{len(safe_fields)} حقل"}


def last_writes(log, limit: int = 5) -> dict:
    """آخر آثار الكتابة للاستعلام الداخلي (البند ٩٤١)."""
    rows = sorted(log or [], key=lambda e: str(e.get("at") or ""), reverse=True)
    return {"rows": rows[:limit], "count": len(rows),
            "verdict": f"آخر {min(limit, len(rows))} عملية كتابة"}


# ---------------------------------------------------------------- ٩٤٢ قبل/بعد

def compare_before_after(before: dict, after: dict, intended) -> dict:
    """نجاح update مش دليل إن اللي اتغير هو المطلوب بس (البند ٩٤٢)."""
    want = list(intended or [])
    changed = [k for k in set(before or {}) | set(after or {})
               if (before or {}).get(k) != (after or {}).get(k)]
    missing = [k for k in want if k not in changed]
    extra = [k for k in changed if k not in want]
    if missing:
        return {"ok": False, "changed": changed, "missing": missing, "extra": extra,
                "verdict": "الحقول المطلوبة ما اتغيرتش: " + "، ".join(missing)}
    if extra:
        return {"ok": False, "changed": changed, "missing": [], "extra": extra,
                "verdict": "حقول اتغيرت من غير طلب: " + "، ".join(extra)}
    return {"ok": True, "changed": changed, "missing": [], "extra": [],
            "verdict": "التعديل طابق المطلوب بالظبط"}


# ---------------------------------------------------------------- ٩٤٣ التزامن

def concurrent_edit(read_version: str, current_version: str) -> dict:
    """لو حد تاني عدّل المورد، بنسأل بدل ما نكتب فوقه (البند ٩٤٣)."""
    if str(read_version) != str(current_version):
        return {"ok": False, "conflict": True,
                "verdict": "المورد اتغيّر بعد ما قرأناه — محتاج مراجعة قبل الكتابة"}
    return {"ok": True, "conflict": False, "verdict": "النسخة زي ما قرأناها"}


# ---------------------------------------------------------------- ٩٤٤ نطاق التعديل

def scoped_update(payload: dict, allowed) -> dict:
    """بنبعت الحقول المطلوبة بس، والباقي مايتلمسش (البند ٩٤٤)."""
    allowed_set = {str(f) for f in allowed or []}
    blocked = [k for k in (payload or {}) if k not in allowed_set]
    if blocked:
        return {"ok": False, "blocked": blocked,
                "verdict": "حقول بره نطاق التعديل: " + "، ".join(blocked)}
    return {"ok": True, "payload": dict(payload or {}),
            "verdict": f"هيتعدل {len(payload or {})} حقل بس"}


# ---------------------------------------------------------------- ٩٤٥–٩٤٦ المال والجماعي

MONEY_MARKS = ("pay", "charge", "invoice", "transfer", "purchase", "refund",
               "checkout", "subscribe", "buy")


def payment_blocked(action: str, live: bool = True) -> dict:
    """كيميت مابينفذش دفع حي للطالب افتراضيًا (البند ٩٤٥)."""
    name = str(action or "").lower()
    if name.startswith(("list_", "get_", "read_", "search", "query_", "fetch")):
        return {"blocked": False, "verdict": "عملية قراءة — مش حركة فلوس"}
    if not any(mark in name for mark in MONEY_MARKS):
        return {"blocked": False, "verdict": "العملية مش مالية"}
    if not live:
        return {"blocked": False, "verdict": "بيانات اختبار — القراءة والعرض مسموحين"}
    return {"blocked": True,
            "verdict": "كيميت مابينفذش دفع أو تحويل مالي حي — يقدر يعرض ويساعد بس"}


def bulk_send(recipients, max_recipients: int = 5) -> dict:
    """الإرسال الجماعي محدود ومحتاج تأكيد منفصل (البند ٩٤٦)."""
    rows = list(recipients or [])
    if not rows:
        return {"ok": False, "recipients": [], "verdict": "مفيش مستلمين"}
    if len(rows) > int(max_recipients):
        return {"ok": False, "recipients": rows[: int(max_recipients)], "count": len(rows),
                "verdict": f"{len(rows)} مستلم أكبر من الحد {int(max_recipients)} — "
                           f"محتاج تقسيم أو قايمة أوضح"}
    return {"ok": True, "recipients": rows, "count": len(rows),
            "needs_separate_confirm": True,
            "verdict": f"إرسال لـ{len(rows)} مستلم — محتاج تأكيد منفصل"}


# ---------------------------------------------------------------- ٩٤٧–٩٤٩ الهوية والمحتوى

def sender_identity(accounts, chosen: str) -> dict:
    """هوية المرسل بتتحدد صريح، مفيش افتراض إن الحساب المتصل هو المقصود (البند ٩٤٧)."""
    rows = list(accounts or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش حساب متصل — مفيش إرسال"}
    if not chosen:
        if len(rows) == 1:
            return {"ok": True, "identity": rows[0],
                    "verdict": f"الحساب الوحيد المتاح: {rows[0]} — يتعرض قبل الإرسال"}
        return {"ok": False, "verdict": "أكتر من حساب متصل — محتاج تحديد هوية المرسل"}
    if chosen not in rows:
        return {"ok": False, "verdict": f"الحساب {chosen} مش من الحسابات المتصلة"}
    return {"ok": True, "identity": chosen, "verdict": f"المرسل: {chosen}"}


def resolve_recipient(name: str, candidates) -> dict:
    """الاسم لوحده مش كفاية — لازم بريد أو معرف، والغموض بيتسأل (البند ٩٤٨)."""
    rows = list(candidates or [])
    if not rows:
        return {"ok": False, "verdict": f"مفيش حد بالاسم «{name}» — محتاج بريد أو معرف"}
    if len(rows) > 1:
        return {"ok": False, "ambiguous": rows,
                "verdict": f"فيه {len(rows)} بنفس الاسم — حدد الشخص بالبريد أو المعرف"}
    target = rows[0]
    handle = target.get("email") or target.get("id") or target.get("handle")
    if not handle:
        return {"ok": False, "verdict": "المستلم من غير بريد أو معرف — مفيش إرسال"}
    return {"ok": True, "recipient": target, "handle": handle,
            "verdict": f"المستلم: {target.get('name') or name} ({handle})"}


def content_guard(text: str, approved_text: str | None = None) -> dict:
    """النص النهائي بعد التنسيق هو اللي بيتوافق عليه، وممنوع أسرار جوّاه (البند ٩٤٩)."""
    body = str(text or "")
    found = [p for p in SECRET_IN_TEXT if re.search(p, body)]
    if found:
        return {"ok": False, "secrets": len(found),
                "verdict": "النص فيه بيانات حساسة — ممنوع يتبعت زي ما هو"}
    if approved_text is not None and str(approved_text) != body:
        return {"ok": False, "verdict": "النص اتغير بعد الموافقة — محتاج موافقة على النص النهائي"}
    return {"ok": True, "text": body, "verdict": "النص النهائي جاهز للموافقة عليه"}


# ---------------------------------------------------------------- ٩٥٠–٩٥١ الموافقة والحالات

def approval_expiry(record: dict, now: str, ttl_minutes: int = 30) -> dict:
    """الموافقة ليها مدة صلاحية (البند ٩٥٠)."""
    try:
        granted = datetime.fromisoformat(str(record.get("granted_at")))
        current = datetime.fromisoformat(str(now))
    except (ValueError, TypeError):
        return {"ok": False, "verdict": "وقت الموافقة غير معروف — مفيش تنفيذ"}
    if current - granted > timedelta(minutes=int(ttl_minutes)):
        return {"ok": False, "verdict": f"الموافقة أقدم من {ttl_minutes} دقيقة — محتاجة تجديد"}
    return {"ok": True, "verdict": "الموافقة لسه صالحة"}


STATES = ("proposed", "approved", "executing", "completed", "rejected", "failed")
STATE_TEXT = {"proposed": "جاهزة للموافقة", "approved": "موافق عليها ولسه ما اتنفذتش",
              "executing": "بتتنفذ دلوقتي", "completed": "تمت",
              "rejected": "مرفوضة", "failed": "فشلت"}


def state_of(state: str) -> dict:
    """الرد بيقول الحالة الحقيقية، وممنوع «تم» قبل النجاح (البند ٩٥١)."""
    if state not in STATES:
        return {"ok": False, "text": "حالة غير معروفة",
                "verdict": f"حالة «{state}» مش معروفة"}
    text = STATE_TEXT[state]
    says_done = text == "تمت"
    return {"ok": True, "state": state, "text": text, "says_done": says_done,
            "verdict": text}


def state_log(states) -> dict:
    """كل حالة مربوطة بمعرف العملية نفسه (البند ٩٥١)."""
    rows = list(states or [])
    unknown = [r.get("state") for r in rows if r.get("state") not in STATES]
    if unknown:
        return {"ok": False, "unknown": unknown,
                "verdict": "حالات غير معروفة: " + "، ".join(str(u) for u in unknown)}
    return {"ok": True, "count": len(rows), "last": rows[-1] if rows else None,
            "verdict": f"{len(rows)} حالة مسجلة للعملية"}


# ---------------------------------------------------------------- ٩٥٢–٩٥٤ الفشل والإلغاء

def write_vs_verify(write_result: str, verify_result: str) -> dict:
    """نجاح الكتابة وفشل التحقق حاجتين منفصلتين، ومفيش إعادة كتابة (البند ٩٥٢)."""
    wrote = str(write_result) == "success"
    verified = str(verify_result) == "success"
    if wrote and not verified:
        return {"rewrite": False, "state": "مكتوب وغير متحقق",
                "verdict": "التنفيذ تم لكن تعذّر التأكد من الحالة النهائية — مش هنعيد الكتابة"}
    if not wrote:
        return {"rewrite": True, "state": "فشل التنفيذ",
                "verdict": "الكتابة نفسها فشلت — إعادة المحاولة مسموحة بعد المراجعة"}
    return {"rewrite": False, "state": "تم ومتحقق",
            "verdict": "الكتابة تمت والتحقق أكدها"}


def cancel_semantics(local_cancelled: bool, remote_supported: bool,
                     remote_cancelled: bool = False) -> dict:
    """إلغاء محلي مش معناه إن الخدمة لغت الأثر (البند ٩٥٣)."""
    if not remote_supported:
        return {"state": "إلغاء محلي فقط", "remote": False,
                "verdict": "الخدمة مابتسمحش بإلغاء بعد التنفيذ — الأثر لسه موجود هناك"}
    if remote_cancelled:
        return {"state": "اتلغى في الخدمة", "remote": True,
                "verdict": "الإلغاء اتنفذ في الخدمة كمان"}
    return {"state": "لسه في الخدمة", "remote": True,
            "verdict": "الإلغاء المحلي تم بس محتاج تأكيد إلغاء من الخدمة"}


ROLLBACK = {"send": False, "post": False, "delete": False,
            "create": True, "update": True, "move": True}


def rollback_capability(action: str, previous_values=None) -> dict:
    """قابلية التراجع بتتعرض قبل الموافقة، ومش كل عملية بترجع (البند ٩٥٤)."""
    name = str(action or "").lower()
    key = next((k for k in ROLLBACK if name.startswith(k) or f"_{k}" in name), None)
    supported = bool(ROLLBACK.get(key)) if key else False
    if supported and not previous_values:
        return {"supported": True, "ready": False,
                "verdict": "العملية قابلة للتراجع بس القيم السابقة مش محفوظة — هتتحفظ قبل التنفيذ"}
    if supported:
        return {"supported": True, "ready": True, "previous": previous_values,
                "verdict": "قابلة للتراجع والقيم السابقة محفوظة"}
    return {"supported": False, "ready": False,
            "verdict": "العملية دي مش قابلة للتراجع — لازم تتعرض قبل الموافقة"}

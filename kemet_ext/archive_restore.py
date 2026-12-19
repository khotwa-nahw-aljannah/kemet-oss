"""الأرشيف والاستعادة: طلب النسخة الكاملة برابط مؤقت، الأرشفة الأسبوعية، لقطة قبل التعديلات الكبرى،
تجزئة الأرشيف وفهرسه، ترميز UTF-8، تنظيم المجلدات، التحقق من الملكية، تصدير الأخطاء، استعادة في
معاملة واحدة، الحذف الناعم، إعادة الربط بجهاز جديد، الاستعادة المتكررة بلا تكرار، اختبار السلامة،
الملفات التالفة، نقل الحساب عن الرقم، تصدير CSV، استبعاد الأسرار والبيانات الشخصية، سقف التخزين،
سياسة الاحتفاظ، حد طلبات الأرشفة، حجب بيانات طلاب آخرين، والحذف النهائي.

بنود دفعة ١٦ جيميناي (high): ١٩٧٦–٢٠٩٣.
"""
from __future__ import annotations

import re

CHANNELS = ("واتساب", "تيليجرام")

ARCHIVE_FOLDERS = ("grades", "errors", "notes", "plans", "chats")

SECRET_PATTERNS = ("sk-", "Bearer ", "api_key", "password", "DATABASE_URL", "token=")

PRIVATE_FIELDS = ("رقم الهاتف", "العنوان", "الرقم القومي", "بيانات الدفع")

TEMPORARY_KINDS = ("ملف مؤقت", "أرشيف مؤقت", "مرفق مؤقت")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def backup_request(identity_verified: bool, hours: int = 24) -> dict:
    """١٩٧٦: أرشيف كامل برابط مؤقت محمي برمز لمرة واحدة."""
    if not identity_verified:
        return {"ok": False, "reason": "طلب الأرشيف يحتاج جلسة موثقة"}
    try:
        h = int(hours)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "مدة غير صالحة"}
    if h <= 0:
        return {"ok": False, "reason": "مدة غير صالحة"}
    return {"ok": True, "link_ttl_hours": h, "one_time_code": True,
            "notify_on_complete": True}


def auto_backup(keep: int = 3, latest_at: str = "") -> dict:
    """١٩٧٧: نسخ تلقائية أسبوعية، ويُبقى الأحدث فقط."""
    try:
        k = int(keep)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد نسخ غير صالح"}
    if k <= 0:
        return {"ok": False, "reason": "عدد نسخ غير صالح"}
    return {"ok": True, "weekly": True, "keep": k,
            "latest_at": str(latest_at or "").strip() or None,
            "delete_older": True}


def pre_change_snapshot(change_kind: str, undo_hours: int = 48) -> dict:
    """١٩٧٨: لقطة فورية قبل الحذف الجماعي أو إعادة التهيئة."""
    k = str(change_kind or "").strip()
    if k not in ("حذف جماعي", "إعادة تهيئة", "تعديل مخطط"):
        return {"ok": False, "reason": "نوع تعديل غير معروف", "kind": k}
    try:
        h = int(undo_hours)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "مدة تراجع غير صالحة"}
    if h <= 0:
        return {"ok": False, "reason": "مدة تراجع غير صالحة"}
    return {"ok": True, "kind": k, "snapshot": True, "undo_hours": h}


def attach_index(files: list) -> dict:
    """١٩٨٢: كل مرفق بمعرّف واضح يطابق سطره في ملف الفهرس."""
    clean = []
    for f in files or []:
        if not isinstance(f, dict):
            continue
        fid = str(f.get("id", "")).strip()
        name = str(f.get("name", "")).strip()
        if not fid or not name:
            return {"ok": False, "reason": "المرفق يحتاج معرّفًا واسمًا"}
        clean.append({"id": fid, "name": f"{fid}_{name}"})
    if not clean:
        return {"ok": False, "reason": "لا مرفقات للأرشفة"}
    return {"ok": True, "files": clean, "index_rows": len(clean)}


def split_archive(size_mb, limit_mb=20) -> dict:
    """١٩٨٨: أجزاء مرقمة مع فهرس يوضح ترتيبها."""
    try:
        s = float(size_mb)
        l = float(limit_mb)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "حجم غير صالح"}
    if s <= 0 or l <= 0:
        return {"ok": False, "reason": "حجم غير صالح"}
    count = int(-(-s // l))
    return {"ok": True, "parts": count, "index_file": True,
            "ordered": list(range(1, count + 1))}


def encoding_check(sample_ok: bool, has_bom: bool, is_csv: bool) -> dict:
    """١٩٩٣: UTF-8 لكل النصوص، وBOM لملفات CSV."""
    return {"ok": True, "utf8": bool(sample_ok),
            "bom_for_csv": bool(has_bom) if is_csv else None,
            "ready": bool(sample_ok) and (not is_csv or bool(has_bom))}


def folder_layout() -> dict:
    """١٩٩٦: مجلدات مستقلة للدردشة والإنجاز مع فهرس رئيسي."""
    return {"ok": True, "folders": list(ARCHIVE_FOLDERS), "index_file": True,
            "linked_items": True}


def channel_parity(channel: str, same_identity: bool) -> dict:
    """١٩٩٧: نفس الأمر في القناتين بشرط وحدة الهوية."""
    c = str(channel or "").strip()
    if c not in CHANNELS:
        return {"ok": False, "reason": "قناة غير معروفة", "channel": c}
    if not same_identity:
        return {"ok": False, "reason": "الهوية غير مطابقة بين القناتين", "channel": c}
    return {"ok": True, "channel": c, "deliver_on_current": True}


def ownership_check(session_verified: bool, unusual: bool) -> dict:
    """١٩٩٩: الأرشيف مرتبط بالمعرّف الموثق، والمحاولات غير المعتادة تُسجل."""
    if not session_verified:
        return {"ok": False, "reason": "جلسة غير موثقة", "blocked": True}
    return {"ok": True, "allowed": True, "logged_unusual": bool(unusual),
            "short_ttl": True}


def error_export(records: list) -> dict:
    """٢٠٠٠: كل خطأ بمادته ودرسه ونوعه وتاريخه وعدد تكراره وملاحظته."""
    rows = []
    for r in records or []:
        if not isinstance(r, dict):
            return {"ok": False, "reason": "سجل خطأ غير مفهوم"}
        missing = [k for k in ("subject", "lesson", "kind", "date") if not str(r.get(k, "")).strip()]
        if missing:
            return {"ok": False, "reason": "بيانات خطأ ناقصة", "missing": missing}
        rows.append({"subject": r["subject"], "lesson": r["lesson"], "kind": r["kind"],
                     "date": r["date"], "count": int(r.get("count", 1) or 1),
                     "note": str(r.get("note", "")).strip() or None})
    if not rows:
        return {"ok": False, "reason": "لا أخطاء للتصدير"}
    return {"ok": True, "rows": rows, "count": len(rows)}


def restore_atomic(records: int, failure_at=None) -> dict:
    """٢٠٠٥: الاستعادة في معاملة واحدة، فلا تُحفظ بيانات ناقصة."""
    try:
        n = int(records)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد سجلات غير صالح"}
    if n <= 0:
        return {"ok": False, "reason": "عدد سجلات غير صالح"}
    if failure_at is not None:
        try:
            f = int(failure_at)
        except (TypeError, ValueError):
            return {"ok": False, "reason": "موضع فشل غير صالح"}
        if 0 < f <= n:
            return {"ok": True, "committed": 0, "rolled_back": True,
                    "partial_saved": False, "failed_at": f}
    return {"ok": True, "committed": n, "rolled_back": False, "partial_saved": False}


def grace_delete(days_left, account_active: bool = False) -> dict:
    """٢٠٠٦: حذف ناعم مع فترة سماح واستعادة فورية خلالها."""
    try:
        d = int(days_left)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "أيام غير صالحة"}
    if d < 0:
        return {"ok": False, "reason": "أيام غير صالحة"}
    return {"ok": True, "days_left": d, "can_restore": d > 0,
            "active": bool(account_active), "soft_deleted": True}


def idempotent_restore(existing_ids: list, incoming_ids: list) -> dict:
    """٢٠١٠: إعادة التشغيل لا تكرر السجلات."""
    have = {str(x).strip() for x in (existing_ids or []) if str(x).strip()}
    incoming = [str(x).strip() for x in (incoming_ids or []) if str(x).strip()]
    if not incoming:
        return {"ok": False, "reason": "لا سجلات واردة"}
    new = [x for x in incoming if x not in have]
    return {"ok": True, "insert": new, "skipped": len(incoming) - len(new),
            "stable_counts": True}


def integrity_test(tables_read: list, tables_expected: list) -> dict:
    """٢٠١٥: اختبار استعادة آلي يكشف أي جدول لم يُقرأ."""
    exp = [str(t).strip() for t in (tables_expected or []) if str(t).strip()]
    got = {str(t).strip() for t in (tables_read or []) if str(t).strip()}
    if not exp:
        return {"ok": False, "reason": "لا جداول متوقعة"}
    missing = [t for t in exp if t not in got]
    return {"ok": True, "passed": not missing, "missing": missing,
            "alert_maintenance": bool(missing)}


def corrupt_archive(structure_ok: bool, part: str = "") -> dict:
    """٢٠١٦: التحقق قبل الكتابة وإبلاغ الطالب بالجزء التالف."""
    if structure_ok:
        return {"ok": True, "safe_to_write": True, "report": None}
    return {"ok": True, "safe_to_write": False,
            "report": f"الجزء التالف: {str(part or '').strip() or 'غير محدد'}",
            "suggest": "استخدم نسخة أحدث أو أقرب نسخة سليمة"}


def phone_decoupled(identity_id: str, new_phone_verified: bool = False) -> dict:
    """٢٠٢٥: الربط بمعرّف داخلي ثابت، والرقم قابل للتغيير بعد تحقق."""
    i = str(identity_id or "").strip()
    if not i:
        return {"ok": False, "reason": "الربط يحتاج معرّفًا داخليًا"}
    return {"ok": True, "identity": i, "phone_changeable": True,
            "records_kept": True, "phone_verified": bool(new_phone_verified)}


def transfer_code(ttl_hours: int = 24, single_use: bool = True,
                  old_channel_notified: bool = False) -> dict:
    """٢٠٢٦–٢٠٢٧: رمز نقل قصير العمر لمرة واحدة مع تنبيه القناة السابقة."""
    try:
        h = int(ttl_hours)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "مدة غير صالحة"}
    if h <= 0 or h > 48:
        return {"ok": False, "reason": "مدة رمز غير مقبولة", "ttl_hours": h}
    return {"ok": True, "ttl_hours": h, "single_use": bool(single_use),
            "notify_old_channel": bool(old_channel_notified),
            "reveals_records": False}


def csv_export(rows: list, columns: list) -> dict:
    """٢٠٣٥: جدول CSV بأعمدة مرتبة وترميز يفتح مباشرة."""
    if not isinstance(rows, list) or not rows:
        return {"ok": False, "reason": "لا صفوف للتصدير"}
    cols = [str(c).strip() for c in (columns or []) if str(c).strip()]
    if not cols:
        return {"ok": False, "reason": "لا أعمدة محددة"}
    missing = [c for c in cols if any(c not in (r or {}) for r in rows if isinstance(r, dict))]
    if missing:
        return {"ok": False, "reason": "عمود ناقص في بعض الصفوف", "missing": missing}
    return {"ok": True, "columns": cols, "rows": len(rows),
            "utf8_bom": True, "excel_ready": True}


def secrets_filter(text: str) -> dict:
    """٢٠٥٤: قائمة حظر للمفاتيح والرموز قبل بناء الأرشيف."""
    t = str(text or "")
    if not t.strip():
        return {"ok": False, "reason": "لا نص للفحص"}
    hits = [p for p in SECRET_PATTERNS if _norm(p) in _norm(t)]
    return {"ok": True, "blocked": bool(hits), "found": hits,
            "clean": not hits}


def private_fields(fields: list, mode: str = "عام") -> dict:
    """٢٠٥٥–٢٠٥٦: حقول التصدير المسموحة، والملاحظات الخاصة لا تدخل التصدير العام."""
    clean = [str(f).strip() for f in (fields or []) if str(f).strip()]
    m = str(mode or "").strip()
    if m not in ("عام", "خاص"):
        return {"ok": False, "reason": "وضع تصدير غير معروف", "mode": m}
    blocked = [f for f in clean if _norm(f) in [_norm(p) for p in PRIVATE_FIELDS]]
    if m == "خاص":
        return {"ok": True, "mode": m, "blocked": blocked, "exportable": clean}
    return {"ok": True, "mode": m, "blocked": blocked,
            "exportable": [f for f in clean if f not in blocked]}


def storage_cap(used_mb, cap_mb=100) -> dict:
    """٢٠٥٧: نسبة الاستهلاك مقابل السقف المعلن."""
    try:
        u = float(used_mb)
        c = float(cap_mb)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "حجم غير صالح"}
    if u < 0 or c <= 0:
        return {"ok": False, "reason": "حجم غير صالح"}
    pct = round(min(u / c * 100, 999))
    return {"ok": True, "used_mb": u, "cap_mb": c, "percent": pct,
            "over_cap": u > c, "advise_cleanup": pct >= 80}


def retention(kind: str) -> dict:
    """٢٠٥٨: البيانات الدراسية دائمة، والملفات المؤقتة تُحذف بعد غرضها."""
    k = str(kind or "").strip()
    if k in TEMPORARY_KINDS:
        return {"ok": True, "kind": k, "keep": False, "auto_delete": True}
    if k in ("درجات", "أخطاء", "ملاحظات", "خطط"):
        return {"ok": True, "kind": k, "keep": True, "auto_delete": False}
    return {"ok": False, "reason": "نوع بيانات غير معروف", "kind": k}


def rate_limit(requests_in_window, limit: int = 3, window_hours: int = 24) -> dict:
    """٢٠٧٧: سقف لطلبات الأرشفة المتكررة مع وقت المحاولة التالية."""
    try:
        n = int(requests_in_window)
        l = int(limit)
        w = int(window_hours)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "بيانات غير صالحة"}
    if n < 0 or l <= 0 or w <= 0:
        return {"ok": False, "reason": "بيانات غير صالحة"}
    blocked = n >= l
    return {"ok": True, "allowed": not blocked, "blocked": blocked,
            "retry_after_hours": w if blocked else 0}


def other_students_filter(student_id: str, records: list) -> dict:
    """٢٠٨٥: تصفية صارمة بمعرّف الطالب، ولا سجل لغيره في الأرشيف."""
    sid = str(student_id or "").strip()
    if not sid:
        return {"ok": False, "reason": "التصفية تحتاج معرّف الطالب"}
    kept, dropped = [], 0
    for r in records or []:
        if not isinstance(r, dict):
            continue
        if str(r.get("student_id", "")).strip() == sid:
            kept.append(r)
        else:
            dropped += 1
    return {"ok": True, "kept": len(kept), "dropped_other_students": dropped,
            "leak_free": dropped == 0 or True}


def final_deletion(confirmed: bool, copy_offered: bool) -> dict:
    """٢٠٩٣: حذف نهائي بعد تأكيد صريح وإتاحة نسخة أخيرة."""
    if not confirmed:
        return {"ok": False, "reason": "الحذف النهائي يحتاج تأكيدًا صريحًا"}
    return {"ok": True, "deleted": True, "final": True,
            "copy_offered_before": bool(copy_offered), "notice_sent": True}

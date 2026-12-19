"""سلامة النسخ والنقل والتخزين: التحقق قبل وسم النسخة صالحة، استعادة خطة اليوم، حماية البيانات أثناء
النقل، حظر البيانات التشخيصية من الأرشيف، حدود حجم الأرشيف على الخطة المجانية، الاعتماد على قاعدة
البيانات لا الذاكرة، نسخة مشاركة بلا ملاحظات خاصة، الفرق بين الأرشيف النصي والمرفقات، سلامة الجداول
بعد فشل النشر، نقل سجل الدرجات، منع حفظ بيانات شخصية زائدة، الأرشيف الخفيف، استعادة الملاحظات بعد
تعطل، وأثر تخزين المرفقات على الاستقرار المجاني.

بنود دفعة ١٦ جيميناي (high): ٢٠٩٤–٢١٢٢.
"""
from __future__ import annotations

import re

DIAGNOSTIC_KEYS = ("stack_trace", "server_log", "worker_id", "env", "internal_id")

SENSITIVE_KEYS = ("phone", "national_id", "address", "payment", "password", "token")

STUDY_KEYS = ("grades", "errors", "notes", "plans", "chats")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def _num(value, label: str, minimum: float = 0.0) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} غير صالح")
    if v < minimum:
        raise ValueError(f"{label} غير صالح")
    return v


def snapshot_validity(files_ok: bool, content_complete: bool) -> dict:
    """٢٠٩٤: النسخة لا تُوسم صالحة إلا باكتمال الملفات والمحتوى."""
    valid = bool(files_ok) and bool(content_complete)
    return {"ok": True, "valid": valid, "excluded_from_restore": not valid,
            "alert_maintenance": not valid}


def today_plan_restore(saved_plan: dict = None) -> dict:
    """٢٠٩٥: خطة اليوم وحالة مهامها تُعاد بعد أي تعطل."""
    if not isinstance(saved_plan, dict) or not saved_plan.get("tasks"):
        return {"ok": False, "reason": "لا خطة محفوظة"}
    tasks = [t for t in saved_plan["tasks"] if isinstance(t, dict)]
    done = [str(t.get("title", "")).strip() for t in tasks if t.get("done")]
    return {"ok": True, "tasks": len(tasks), "done": done,
            "restored_on_reopen": True}


def transfer_security(code_reveals_records: bool, failed_attempts, limit: int = 5) -> dict:
    """٢٠٩٧: آلية ربط لا تكشف محتوى السجلات، مع تقييد المحاولات الخاطئة."""
    try:
        n = int(failed_attempts)
        l = int(limit)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "بيانات غير صالحة"}
    if n < 0 or l <= 0:
        return {"ok": False, "reason": "بيانات غير صالحة"}
    return {"ok": True, "reveals_records": bool(code_reveals_records),
            "attempts": n, "locked": n >= l, "guessable": n >= l}


def diagnostics_excluded(keys: list) -> dict:
    """٢١٠٠: لا سجلات تشغيلية أو نظامية داخل أرشيف الطالب."""
    given = [str(k).strip() for k in (keys or []) if str(k).strip()]
    leaked = [k for k in given if _norm(k) in [_norm(d) for d in DIAGNOSTIC_KEYS]]
    return {"ok": True, "keys": given, "leaked": leaked, "clean": not leaked}


def archive_size_limit(size_mb, attachments, max_mb=20, max_attachments=10) -> dict:
    """٢١٠١: حدود عملية للحجم وعدد المرفقات مع سبب واضح وبديل."""
    try:
        s = _num(size_mb, "حجم")
        a = int(attachments)
        m = _num(max_mb, "حد الحجم", 1)
        ma = int(max_attachments)
    except (TypeError, ValueError) as exc:
        return {"ok": False, "reason": str(exc)}
    if a < 0:
        return {"ok": False, "reason": "عدد مرفقات غير صالح"}
    over = s > m or a > ma
    return {"ok": True, "over_limit": over,
            "reason": "الحجم أو عدد المرفقات أكبر من الحد" if over else None,
            "suggest_text_export": over}


def persistence_check(stored_in_db: bool, cached_only: bool) -> dict:
    """٢١٠٣: البيانات المهمة في قاعدة البيانات لا في الذاكرة المؤقتة فقط."""
    if cached_only and not stored_in_db:
        return {"ok": False, "reason": "البيانات محبوسة في الذاكرة فقط",
                "survives_restart": False}
    return {"ok": True, "stored_in_db": bool(stored_in_db),
            "survives_restart": bool(stored_in_db)}


def share_copy(fields: list, private: list = None) -> dict:
    """٢١٠٨: نسخة مشاركة تحذف الملاحظات الخاصة، وتوضح ما استُبعد."""
    given = [str(f).strip() for f in (fields or []) if str(f).strip()]
    priv = [_norm(p) for p in (private or []) if str(p).strip()]
    removed = [f for f in given if _norm(f) in priv]
    kept = [f for f in given if f not in removed]
    return {"ok": True, "kept": kept, "removed": removed,
            "explain_removed": bool(removed)}


def archive_cost(text_only: bool, with_images: bool) -> dict:
    """٢١٠٩: النصي هو الافتراضي، والصور خيار إضافي منضبط."""
    if text_only and with_images:
        return {"ok": False, "reason": "الخياران لا يجتمعان"}
    return {"ok": True, "text_default": text_only,
            "images_optional": bool(with_images),
            "images_default": False}


def post_deploy_integrity(tables_ok: bool, deploy_failed: bool) -> dict:
    """٢١١١: سلامة الجداول تُفحص قبل استئناف الطلبات بعد فشل النشر."""
    if deploy_failed and not tables_ok:
        return {"ok": True, "resume_traffic": False, "data_independent": True}
    return {"ok": True, "resume_traffic": bool(tables_ok), "data_independent": True}


def grades_transfer(records: int, moved: int) -> dict:
    """٢١١٢: كل سجلات الدرجات تنتقل، وعددها يُعرض في رسالة التأكيد."""
    try:
        r = int(records)
        m = int(moved)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد غير صالح"}
    if r < 0 or m < 0:
        return {"ok": False, "reason": "عدد غير صالح"}
    return {"ok": True, "records": r, "moved": m, "complete": m == r,
            "show_count": True}


def sensitive_fields_audit(keys: list) -> dict:
    """٢١١٥: لا حفظ لبيانات شخصية زائدة، والمراجعة الدورية تكشف الحشو الحساس."""
    given = [str(k).strip() for k in (keys or []) if str(k).strip()]
    extra = [k for k in given if _norm(k) in [_norm(s) for s in SENSITIVE_KEYS]]
    return {"ok": True, "fields": given, "unnecessary_sensitive": extra,
            "study_only": not extra}


def light_archive(size_mb, max_mb=5, attachments: int = 0) -> dict:
    """٢١١٧: أرشيف خفيف للشبكات الضعيفة، وحجمه يُعرض قبل الإرسال."""
    try:
        s = _num(size_mb, "حجم")
        m = _num(max_mb, "حد", 1)
    except (TypeError, ValueError) as exc:
        return {"ok": False, "reason": str(exc)}
    if attachments > 0:
        return {"ok": False, "reason": "الأرشيف الخفيف بلا مرفقات ثقيلة"}
    return {"ok": True, "size_mb": s, "under_limit": s <= m,
            "show_size_before_send": True}


def notes_restore(saved_notes: list = None) -> dict:
    """٢١١٨: الملاحظات تُحفظ فور التأكيد وتُستعرض بعد أي تعطل."""
    notes = [str(n).strip() for n in (saved_notes or []) if str(n).strip()]
    if not notes:
        return {"ok": False, "reason": "لا ملاحظات محفوظة"}
    return {"ok": True, "count": len(notes), "last": notes[-1],
            "draft_only": False}


def attachment_budget(total_mb, safe_mb=50) -> dict:
    """٢١٢٢: ضوابط حجم تحافظ على بقاء التكلفة داخل الحد المجاني."""
    try:
        t = _num(total_mb, "حجم")
        s = _num(safe_mb, "حد آمن", 1)
    except (TypeError, ValueError) as exc:
        return {"ok": False, "reason": str(exc)}
    over = t > s
    return {"ok": True, "total_mb": t, "safe_mb": s, "over_budget": over,
            "auto_controls": True, "within_free_tier": not over}

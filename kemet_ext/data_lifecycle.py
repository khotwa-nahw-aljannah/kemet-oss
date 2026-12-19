"""دورة حياة البيانات: سياسة الاحتفاظ حسب النوع، إثبات اكتمال الحذف، اتساق النسخ
الاحتياطية، فصل بيانات الاختبار عن الإنتاج، اختبار ملكية عشوائي، انتقال نطاق الملكية
بين الخدمات، حدود الخدمات الداخلية، تضارب إعدادات الحساب، مزامنة الإعدادات، التهيئة
المرحلية، تناسق هوية الطالب، إعادة استخدام المعرفات، فصل الملفات المؤقتة، مشاركة
الملفات بين الخدمات، تضارب أسماء الملفات، وسلامة مرفقات الاستعادة.

بنود دفعة ١٠ chatgpt (high): ١٢٦٩–١٢٩٢.
"""
from __future__ import annotations

import re

RETENTION_DAYS = {"answers": 365, "progress": 365, "sessions": 30, "cache": 1,
                  "temp_files": 1, "audit": 730, "uploads": 180}

INTEGRATION_POINTS = ("الخدمة الداخلية", "المصحح", "الملخص", "الإحصاء")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def retention_policy(kind: str) -> dict:
    """مدة الاحتفاظ حسب نوع البيانات (البند ١٢٦٩)."""
    key = str(kind or "").strip()
    days = RETENTION_DAYS.get(key)
    if days is None:
        return {"ok": False, "verdict": f"نوع بيانات غير معروف: {key or 'فاضي'}"}
    return {"ok": True, "kind": key, "days": days,
            "verdict": f"احتفاظ {key}: {days} يوم"}


def retention_sweep(records, now_days: float) -> dict:
    """تطبيق الاحتفاظ على السجلات وترتيبها للحذف (البند ١٢٦٩)."""
    rows = list(records or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش سجلات"}
    unknown = [r for r in rows if str(r.get("kind")) not in RETENTION_DAYS]
    if unknown:
        return {"ok": False, "verdict": "سجلات بنوع غير معروف — السياسة مش مطبقة"}
    expired = []
    for r in rows:
        limit = RETENTION_DAYS[str(r["kind"])]
        age = float(now_days) - float(r.get("created_days", 0))
        if age > limit:
            expired.append({"kind": r["kind"], "age_days": age, "limit": limit})
    return {"ok": True, "expired": expired,
            "verdict": (f"{len(expired)} سجل عدّى مدة الاحتفاظ" if expired
                        else "كل السجلات جوه مدة الاحتفاظ")}


def deletion_proof(attempt: dict) -> dict:
    """إثبات اكتمال الحذف بدل الاعتماد على نجاح الأمر (البند ١٢٧٠)."""
    if not attempt:
        return {"ok": False, "verdict": "مفيش محاولة حذف"}
    if not attempt.get("command_ok"):
        return {"ok": False, "verdict": "أمر الحذف نفسه فشل"}
    if attempt.get("rows_found_after", 1) > 0:
        return {"ok": False, "blocked": True,
                "verdict": f"الأمر نجح بس لسه {attempt['rows_found_after']} سجل موجود — الحذف مش مكتمل"}
    if not attempt.get("checked_surfaces"):
        return {"ok": False, "verdict": "مفيش فحص للكاش والنسخ المؤقتة — الإثبات ناقص"}
    return {"ok": True, "verdict": "الحذف مكتمل ومثبت: مفيش سجلات ولا أثر في الكاش"}


def backup_consistency(backup: dict) -> dict:
    """مراقب اتساق النسخ الاحتياطية (البند ١٢٧٢)."""
    if not backup:
        return {"ok": False, "verdict": "مفيش نسخة احتياطية"}
    expected = int(backup.get("expected_rows", 0))
    actual = int(backup.get("actual_rows", 0))
    if expected <= 0:
        return {"ok": False, "verdict": "مفيش عدد متوقع للمقارنة"}
    if not backup.get("checksum_ok", False):
        return {"ok": False, "verdict": "بصمة النسخة مش مطابقة — النسخة مش سليمة"}
    if actual < expected:
        return {"ok": False, "verdict": f"النسخة ناقصة: {actual} من {expected}"}
    return {"ok": True, "verdict": f"النسخة مكتملة ({actual} سجل) وبصمتها مطابقة"}


def environment_guard(env: str, target: str) -> dict:
    """فاصل بيانات الاختبار والإنتاج (البند ١٢٧٣)."""
    env, target = str(env or "").strip(), str(target or "").strip()
    if env not in ("test", "production") or target not in ("test", "production"):
        return {"ok": False, "verdict": "بيئة غير معروفة"}
    if env != target:
        return {"ok": False, "blocked": True,
                "verdict": f"ممنوع نقل بيانات {env} إلى {target}"}
    return {"ok": True, "verdict": f"البيئة مطابقة ({env})"}


def random_ownership_probe(records, sample: int = 3) -> dict:
    """اختبار ملكية عشوائي لمسارات غير محمية (البند ١٢٧٥)."""
    rows = list(records or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش سجلات للفحص"}
    picked = rows[::max(1, len(rows) // max(1, int(sample)))][:max(1, int(sample))]
    unguarded = [r for r in picked if not r.get("owner_checked")]
    return {"ok": not unguarded, "sampled": len(picked), "unguarded": unguarded,
            "verdict": (f"{len(unguarded)} مسار من {len(picked)} من غير فحص ملكية — ثغرة"
                        if unguarded else f"{len(picked)} مسار عشوائي كلهم بيفحصوا الملكية")}


def transfer_scope(payload: dict, from_service: str, to_service: str) -> dict:
    """مراجع انتقال نطاق الملكية بين الخدمات (البند ١٢٧٦)."""
    if not payload:
        return {"ok": False, "verdict": "مفيش حمولة تتنقل"}
    owner = str(payload.get("owner") or "").strip()
    if not owner:
        return {"ok": False, "blocked": True,
                "verdict": "الحمولة من غير مالك — الملكية بتضيع في النقل"}
    if not str(from_service or "").strip() or not str(to_service or "").strip():
        return {"ok": False, "verdict": "محتاج اسم الخدمتين"}
    return {"ok": True, "owner": owner,
            "verdict": f"الملكية {owner} متنقلة مع الحمولة من {from_service} لـ{to_service}"}


def internal_boundary(call: dict) -> dict:
    """حدود الخدمات الداخلية: ممنوع افتراض الثقة (البند ١٢٧٧)."""
    if not call:
        return {"ok": False, "verdict": "مفيش نداء"}
    point = str(call.get("service") or "").strip()
    if point not in INTEGRATION_POINTS:
        return {"ok": False, "verdict": f"خدمة غير معروفة: {point or 'فاضي'}"}
    if not call.get("student_identity"):
        return {"ok": False, "blocked": True,
                "verdict": f"النداء لـ{point} من غير هوية الطالب — مرفوض"}
    return {"ok": True, "verdict": f"النداء لـ{point} بيحمل هوية الطالب"}


def settings_conflict(copies) -> dict:
    """كاشف تضارب إعدادات الحساب بين القنوات (البند ١٢٧٩)."""
    rows = [c for c in (copies or []) if str(c.get("channel") or "").strip()]
    if len(rows) < 2:
        return {"ok": False, "verdict": "محتاج نسختين على الأقل من الإعدادات"}
    values = {}
    for r in rows:
        for k, v in (r.get("settings") or {}).items():
            values.setdefault(str(k), {})[str(r["channel"])] = v
    conflicts = [k for k, by_ch in values.items() if len({str(v) for v in by_ch.values()}) > 1]
    return {"ok": not conflicts, "conflicts": conflicts,
            "verdict": (f"تضارب في: {len(conflicts)} إعداد" if conflicts
                        else "الإعدادات متسقة على كل القنوات")}


def settings_sync(copies, updated_on: str) -> dict:
    """مزامنة إعدادات الطالب على كل القنوات (البند ١٢٨٠)."""
    rows = [c for c in (copies or []) if str(c.get("channel") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش نسخ إعدادات"}
    source = next((r for r in rows if str(r["channel"]) == str(updated_on)), None)
    if source is None:
        return {"ok": False, "verdict": f"مفيش نسخة على القناة {updated_on}"}
    stale = [r["channel"] for r in rows
             if str(r["channel"]) != str(updated_on)
             and (r.get("settings") or {}) != (source.get("settings") or {})]
    return {"ok": not stale, "source": updated_on, "stale": stale,
            "verdict": (f"اتزامنت الإعدادات على {len(rows)} قناة" if not stale
                        else "قنوات لسه قديمة: " + "، ".join(stale))}


def staged_onboarding(profile: dict) -> dict:
    """التهيئة المرحلية: قيمة أولية قبل طلب تفاصيل كثيرة (البند ١٢٨٤)."""
    if not profile:
        return {"ok": False, "verdict": "مفيش ملف طالب"}
    have = [k for k, v in profile.items() if str(v).strip()]
    asked = len(have)
    if asked == 0:
        return {"ok": False, "verdict": "مفيش أي بيانات — لازم سؤال واحد بسيط الأول"}
    if asked > 3:
        return {"ok": False, "asked": asked,
                "verdict": f"{asked} تفاصيل قبل أي قيمة — كتير، ابدأ بالقيمة وبعدين اسأل"}
    return {"ok": True, "asked": asked, "first_value": True,
            "verdict": f"تهيئة مرحلية: {asked} حقل وبعدها قيمة أولية للطالب"}


def identity_consistency(records) -> dict:
    """تناسق هوية الطالب بين الجداول والخدمات (البند ١٢٨٥)."""
    rows = [r for r in (records or []) if str(r.get("table") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش سجلات"}
    by_owner = {}
    for r in rows:
        by_owner.setdefault(str(r["table"]), set()).add(str(r.get("student_id")))
    inconsistent = [t for t, ids in by_owner.items() if len(ids) > 1]
    return {"ok": not inconsistent, "inconsistent": inconsistent,
            "verdict": ("كل جدول بيستخدم نفس معرف الطالب" if not inconsistent
                        else "جداول فيها أكتر من معرف: " + "، ".join(inconsistent))}


def id_reuse_guard(new_student: dict, retired_ids) -> dict:
    """كاشف إعادة استخدام المعرفات (البند ١٢٨٦)."""
    sid = str((new_student or {}).get("student_id") or "").strip()
    if not sid:
        return {"ok": False, "verdict": "مفيش معرف للطالب الجديد"}
    if sid in {str(r) for r in (retired_ids or [])}:
        return {"ok": False, "blocked": True,
                "verdict": f"المعرف {sid} مستخدم قبل كده واتقفل — لازم معرف جديد"}
    return {"ok": True, "verdict": f"المعرف {sid} جديد ومش مستخدم"}


def temp_files_sweep(files, now: float) -> dict:
    """فاصل الملفات المؤقتة بعد انتهاء الطلب (البند ١٢٨٨)."""
    rows = [f for f in (files or []) if f.get("name") is not None]
    if not rows:
        return {"ok": False, "verdict": "مفيش ملفات مؤقتة"}
    stale = [f for f in rows if float(f.get("expires_at", 0)) <= float(now)]
    return {"ok": not stale, "stale": stale,
            "verdict": (f"{len(stale)} ملف مؤقت لسه موجود بعد انتهاء صلاحيته" if stale
                        else "مفيش ملفات مؤقتة متبقية")}


def file_share_scope(share: dict) -> dict:
    """مراجع مشاركة الملفات بين الخدمات: نطاق الاستخدام لازم يتحدد (البند ١٢٨٩)."""
    if not share:
        return {"ok": False, "verdict": "مفيش مشاركة ملف"}
    if not str(share.get("scope") or "").strip():
        return {"ok": False, "blocked": True,
                "verdict": "ملف متسلّم لخدمة تانية من غير نطاق استخدام — مرفوض"}
    if share.get("scope") not in ("قراءة مرة", "قراءة مؤقتة", "معالجة فقط"):
        return {"ok": False, "verdict": "نطاق استخدام غير معروف"}
    return {"ok": True, "scope": share["scope"],
            "verdict": f"المشاركة بنطاق محدد: {share['scope']}"}


def filename_collision(files) -> dict:
    """كاشف تضارب أسماء الملفات بين طلاب مختلفين (البند ١٢٩١)."""
    rows = [f for f in (files or []) if f.get("name") is not None]
    if not rows:
        return {"ok": False, "verdict": "مفيش ملفات"}
    by_name = {}
    for f in rows:
        by_name.setdefault(_norm(f["name"]), set()).add(str(f.get("owner")))
    clashes = [{"name": n, "owners": sorted(o)} for n, o in by_name.items() if len(o) > 1]
    return {"ok": not clashes, "clashes": clashes,
            "verdict": (f"{len(clashes)} اسم ملف متكرر بين طلاب — يتخزن بمسار المالك"
                        if clashes else "مفيش تضارب أسماء")}


def restore_attachment_check(restored: dict) -> dict:
    """سلامة مرفقات الاستعادة: الملف بمالكه وبياناته الوصفية (البند ١٢٩٢)."""
    if not restored:
        return {"ok": False, "verdict": "مفيش مرفق مستعاد"}
    missing = [k for k in ("owner", "mime_type", "byte_size") if not restored.get(k)]
    if missing:
        return {"ok": False, "verdict": "الاستعادة ناقصة: " + "، ".join(missing)}
    if int(restored.get("byte_size", 0)) <= 0:
        return {"ok": False, "verdict": "حجم الملف صفر — المرفق تالف"}
    return {"ok": True, "verdict": "المرفق رجع بمالكه وبياناته الوصفية"}

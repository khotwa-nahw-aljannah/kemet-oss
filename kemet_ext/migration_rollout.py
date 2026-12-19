"""الترحيل والتوافق: مصدر الحقيقة الواحد، سلامة التهيئة المشتركة، التوافق بين إصدارات
البيانات، ترحيل الحسابات القديمة، مقارنة قبل وبعد الترحيل، ترحيل الذاكرة والملفات
والمهام الخلفية والكاش والسجلات.

بنود دفعة ١٠ chatgpt (high): ١٣١٧–١٣٢٧.
"""
from __future__ import annotations

import re


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def source_of_truth(field: str, copies) -> dict:
    """محدد مصدر الحقيقة: نسخة واحدة معتمدة لكل معلومة (البند ١٣١٧)."""
    rows = [c for c in (copies or []) if c.get("value") is not None]
    if not rows:
        return {"ok": False, "verdict": "مفيش نسخ للمعلومة"}
    values = {_norm(c.get("value")) for c in rows}
    if len(values) > 1:
        return {"ok": False, "conflict": True, "variants": sorted(values),
                "verdict": f"{field}: {len(values)} نسخ متنافسة — لازم مصدر واحد معتمد"}
    winner = [c for c in rows if c.get("authoritative")]
    if not winner:
        return {"ok": False, "verdict": f"{field}: مفيش نسخة معلّمة كمصدر حقيقة"}
    return {"ok": True, "source": winner[0].get("store"), "value": winner[0]["value"],
            "verdict": f"{field}: المصدر المعتمد {winner[0].get('store')}"}


def shared_config_guard(change: dict) -> dict:
    """مراجع سلامة التهيئة المشتركة: تعديل عام ما يضربش الكل (البند ١٣١٨)."""
    if not change:
        return {"ok": False, "verdict": "مفيش تعديل"}
    scope = str(change.get("scope") or "").strip()
    if scope not in ("عام", "فئة", "طالب"):
        return {"ok": False, "verdict": "نطاق تعديل غير معروف"}
    if scope == "عام" and not change.get("reviewed"):
        return {"ok": False, "blocked": True,
                "verdict": "تعديل عام على كل الطلاب من غير مراجعة — مرفوض"}
    if scope == "فئة" and not change.get("rollout_percent"):
        return {"ok": False, "verdict": "تعديل الفئة محتاج نسبة إطلاق محددة"}
    return {"ok": True, "scope": scope,
            "verdict": f"تعديل بنطاق {scope} مقبول"}


def version_compat(record_version: int, code_version: int, supported) -> dict:
    """اختبار التوافق بين إصدارات البيانات (البند ١٣٢٠)."""
    supported = {int(v) for v in (supported or [])}
    if not supported:
        return {"ok": False, "verdict": "مفيش إصدارات مدعومة معلنة"}
    if int(record_version) not in supported:
        return {"ok": False, "blocked": True, "record_version": int(record_version),
                "verdict": f"سجل بإصدار {record_version} غير مدعوم — يحتاج ترحيل قبل القراءة"}
    if int(code_version) < int(record_version):
        return {"ok": False, "verdict": "الكود أقدم من البيانات — ما يقراهاش"}
    return {"ok": True, "verdict": f"الإصدار {record_version} مدعوم للكود {code_version}"}


def legacy_account_map(old: dict, new: dict) -> dict:
    """مراجع ترحيل الحسابات القديمة (البند ١٣٢١)."""
    if not old or not new:
        return {"ok": False, "verdict": "محتاج الحساب القديم والجديد"}
    if str(new.get("student_id") or "").strip() in ("", "default", "0"):
        return {"ok": False, "blocked": True,
                "verdict": "الحساب الجديد بلا هوية حقيقية — الترحيل هيربط الكل بحساب واحد"}
    return {"ok": True, "mapping": {str(old.get("id")): str(new["student_id"])},
            "verdict": f"الحساب القديم {old.get('id')} اترحّل لـ{new['student_id']}"}


def compare_before_after(before, after, ignore=()) -> dict:
    """مقارنة قبل وبعد الترحيل لكشف أي تغيّر غير مقصود (البند ١٣٢٢)."""
    rows_before = {str(r.get("key")): r.get("value") for r in (before or [])}
    rows_after = {str(r.get("key")): r.get("value") for r in (after or [])}
    if not rows_before:
        return {"ok": False, "verdict": "مفيش بيانات قبل الترحيل"}
    ignored = {str(i) for i in ignore}
    changed = [k for k in rows_before
               if k not in ignored and k in rows_after
               and _norm(rows_before[k]) != _norm(rows_after[k])]
    lost = [k for k in rows_before if k not in rows_after and k not in ignored]
    added = [k for k in rows_after if k not in rows_before and k not in ignored]
    return {"ok": not changed and not lost, "changed": changed, "lost": lost, "added": added,
            "verdict": ("مفيش تغيّر غير مقصود" if not changed and not lost
                        else f"{len(changed)} قيمة اتغيرت و{len(lost)} اختفت")}


def memory_migration(memories) -> dict:
    """ترحيل الذاكرة: كل ذكرى مربوطة بصاحبها (البند ١٣٢٣)."""
    rows = list(memories or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش ذكريات"}
    orphan = [m for m in rows if not str(m.get("owner") or "").strip()]
    return {"ok": not orphan, "orphan": len(orphan), "count": len(rows),
            "verdict": (f"{len(orphan)} ذكرى بلا صاحب — الترحيل موقوف" if orphan
                        else f"{len(rows)} ذكرى كلها مربوطة بأصحابها")}


def files_migration(files) -> dict:
    """ترحيل الملفات مع الاحتفاظ بملكية الطالب (البند ١٣٢٤)."""
    rows = list(files or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش ملفات"}
    bad = [f for f in rows if not str(f.get("owner") or "").strip()
           or not str(f.get("path") or "").strip()]
    return {"ok": not bad, "bad": len(bad), "count": len(rows),
            "verdict": (f"{len(bad)} ملف بلا مالك أو مسار — يتوقف الترحيل" if bad
                        else f"{len(rows)} ملف اترحّل بمالكه")}


def background_tasks_migration(tasks, now: float) -> dict:
    """ترحيل المهام الخلفية: ممنوع تنفيذ مهمة مالكها اتحذف (البند ١٣٢٥)."""
    rows = list(tasks or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش مهام"}
    cancelled, keep = [], []
    for t in rows:
        owner_state = str(t.get("owner_state") or "").strip()
        if owner_state in ("deleted", "frozen"):
            cancelled.append(t)
        elif t.get("run_at") is not None and float(t["run_at"]) < float(now):
            cancelled.append(t)
        else:
            keep.append(t)
    return {"ok": True, "cancelled": cancelled, "keep": keep,
            "verdict": f"{len(cancelled)} مهمة تتلغى و{len(keep)} مكملة"}


def cache_migration(entries) -> dict:
    """ترحيل الكاش: ممنوع إعادة استخدام نتائج من البنية القديمة (البند ١٣٢٦)."""
    rows = list(entries or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش مدخلات كاش"}
    legacy = [e for e in rows if e.get("schema") in ("single_user", None)]
    return {"ok": not legacy, "legacy": len(legacy), "count": len(rows),
            "verdict": (f"{len(legacy)} مدخل من البنية القديمة — يتفرّغ الكاش قبل التشغيل"
                        if legacy else f"{len(rows)} مدخل من البنية الجديدة")}


def logs_migration(logs) -> dict:
    """ترحيل السجلات: هوية صاحب الحدث التاريخي محفوظة (البند ١٣٢٧)."""
    rows = list(logs or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش سجلات"}
    lost = [l for l in rows if not str(l.get("owner") or "").strip()]
    return {"ok": not lost, "lost": len(lost), "count": len(rows),
            "verdict": (f"{len(lost)} حدث تاريخي بلا صاحب — ما يترحّلش كده" if lost
                        else f"{len(rows)} حدث اترحّل بصاحبه")}

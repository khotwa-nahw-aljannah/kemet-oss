"""متابعة الحذف: شمول الحذف لكل المنصات المرتبطة بالرقم، استبعاد المحذوف من الإحصاءات،
الحذف المرتبط بملف أو صورة، إشعار اكتمال المسح، منع ظهور المحذوف في اقتراحات المراجعة،
وإغلاق الجلسة بعد الحذف الكامل.

بنود دفعة ١٢ جيميناي (high): ١٤٦٨–١٤٨١.
"""
from __future__ import annotations


def cross_platform_erase(platforms) -> dict:
    """التحقق من شمول الحذف لكل المنصات المرتبطة بالرقم (البند ١٤٦٨)."""
    rows = [p for p in (platforms or []) if str(p.get("name") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش منصات مرتبطة"}
    left = [str(p["name"]) for p in rows if not p.get("erased")]
    if left:
        return {"ok": False, "left": left,
                "verdict": "لسه بيانات على: " + "، ".join(left)}
    return {"ok": True, "left": [], "platforms": len(rows),
            "verdict": f"الحذف شمل {len(rows)} منصة مرتبطة بالرقم"}


def exclude_from_stats(deleted_ids, records) -> dict:
    """منع استخدام بيانات محذوفة في إحصاءات أو تقارير لاحقة (البند ١٤٧٣)."""
    gone = {str(d) for d in (deleted_ids or [])}
    rows = [r for r in (records or []) if str(r.get("student")) not in gone]
    kept_out = len(list(records or [])) - len(rows)
    return {"ok": True, "kept": len(rows), "excluded": kept_out,
            "verdict": (f"{kept_out} سجل محذوف اتستبعد من الإحصاء" if kept_out
                        else "مفيش سجلات محذوفة في المدخلات")}


def delete_by_file(file_id: str, items) -> dict:
    """حذف البيانات المرتبطة بملف أو صورة محددة (البند ١٤٧٥)."""
    if not str(file_id or "").strip():
        return {"ok": False, "verdict": "مفيش ملف محدد"}
    rows = [i for i in (items or []) if str(i.get("file")) == str(file_id)]
    if not rows:
        return {"ok": False, "verdict": f"مفيش بيانات مرتبطة بالملف {file_id}"}
    return {"ok": True, "file": file_id, "count": len(rows),
            "delete": [i.get("id") for i in rows],
            "verdict": f"{len(rows)} عنصر مرتبط بالملف اتمسح"}


def completion_notice(report: dict) -> dict:
    """إشعار الطالب عند اكتمال مسح الذاكرة والملفات (البند ١٤٧٧)."""
    if not report:
        return {"ok": False, "verdict": "مفيش تقرير"}
    memory_done = bool(report.get("memory_erased"))
    files_done = bool(report.get("files_erased"))
    if not (memory_done and files_done):
        missing = [n for n, ok in (("الذاكرة", memory_done), ("الملفات", files_done)) if not ok]
        return {"ok": False, "missing": missing,
                "verdict": "الرسالة ما تتبعتش: لسه " + "، ".join(missing)}
    return {"ok": True, "message": "تم مسح ذاكرتك الطويلة وملفاتك المرتبطة بالكامل",
            "verdict": "إشعار الاكتمال اتبعت للطالب"}


def no_deleted_in_suggestions(suggestions, deleted_ids) -> dict:
    """منع ظهور عناصر محذوفة في اقتراحات المراجعة (البند ١٤٧٩)."""
    gone = {str(d) for d in (deleted_ids or [])}
    rows = list(suggestions or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش اقتراحات"}
    leaked = [r for r in rows if str(r.get("id")) in gone]
    if leaked:
        return {"ok": False, "leaked": [r.get("id") for r in leaked],
                "verdict": f"{len(leaked)} عنصر محذوف ظهر في الاقتراحات — يتشال"}
    return {"ok": True, "verdict": f"{len(rows)} اقتراح كلهم من غير المحذوف"}


def auto_close_after_erase(confirm: bool) -> dict:
    """إغلاق الجلسة الحالية تلقائيًا بعد الحذف الكامل المؤكد (البند ١٤٨١)."""
    if not confirm:
        return {"ok": True, "closed": False,
                "verdict": "الحذف مش مؤكد — الجلسة مستمرة"}
    return {"ok": True, "closed": True, "clear_context": True,
            "verdict": "الجلسة اتقفلت وسياقها اتمسح بعد الحذف الكامل"}

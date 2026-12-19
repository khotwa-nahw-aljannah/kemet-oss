"""الأرشيف والتصدير والاستعادة ونقل الحساب (gemini 16، ٤٥ بندًا): سلامة الأرشيف، نطاقه،
معاينته، مقارنته بآخر نسخة، ضغطه، استبعاد المسودات، طابع زمني لكل سجل، مدة النسخ المؤقتة،
JSON مقروء، تقرير أرشفة، وضع صيانة، تحقق من الاستعادة، استعادة السياق، نقل كامل للذاكرة،
توافق المنصات، تصدير الملاحظات والمصطلحات والحصص والدرجات، اختيار الصيغة، حزمة ليلة
الامتحان، المصادر والتذييل، حدود التخزين، الأرشفة التفاضلية، حالة الإتقان، تغيير رقم
الهاتف، إشعار اكتمال النقل، التفضيلات، وعلامة الثقة في الملاحظة.

القاعدة: ما يتصدّرش خطأ تقني داخلي، وكل ملف بيقول تاريخه وحدوده، والحذف بيتشال من الأرشيف الجاي.
"""
from __future__ import annotations

import json
import re


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def _lst(v) -> list:
    return [_w(x) for x in (v or []) if _w(x)]


def archive_integrity(size_bytes: int, checksum_ok: bool) -> dict:
    """١٩٧٩: فحص سلامة ملف الأرشيف قبل التنزيل."""
    try:
        s = int(size_bytes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الحجم لازم رقم"}
    if s <= 0:
        return {"ok": False, "verdict": "الأرشيف فاضي أو تالف"}
    if not checksum_ok:
        return {"ok": False, "verdict": "بصمة الملف مش مطابقة — الأرشيف ناقص، يتولد تاني"}
    return {"ok": True, "size": s, "verdict": f"الأرشيف سليم ({s} بايت)"}


def archive_scope(subject: str = "", period: str = "") -> dict:
    """١٩٨١: نطاق الأرشفة حسب المادة أو الفترة."""
    s, p = _w(subject), _w(period)
    if not s and not p:
        return {"ok": True, "scope": "الكل",
                "verdict": "أرشفة كاملة — لو النت ضعيف حدد مادة أو فترة"}
    return {"ok": True, "scope": {"subject": s or None, "period": p or None},
            "verdict": "نطاق محدد: " + "، ".join(x for x in (s, p) if x)}


def archive_preview(items) -> dict:
    """١٩٨٣: معاينة محتوى الأرشيف قبل التحميل."""
    its = _lst(items)
    if not its:
        return {"ok": False, "verdict": "الأرشيف فاضي"}
    return {"ok": True, "count": len(its), "sample": its[:3],
            "verdict": f"معاينة {min(len(its), 3)} من {len(its)} عنصر"}


def compare_with_last_archive(current, last) -> dict:
    """١٩٨٥: مقارنة النسخة الحالية بآخر أرشيف."""
    c = {_w(x) for x in (current or []) if _w(x)}
    l = {_w(x) for x in (last or []) if _w(x)}
    if not c:
        return {"ok": False, "verdict": "مفيش بيانات حالية"}
    return {"ok": True, "added": sorted(c - l), "removed": sorted(l - c),
            "verdict": f"{len(c - l)} جديد و{len(l - c)} اتشال من آخر أرشيف"}


def compress_archive(fmt: str, size_mb: float, target_mb: float = 5) -> dict:
    """١٩٨٧: ضغط الأرشيف لتقليل الحجم."""
    f = _w(fmt).lower()
    try:
        s, t = float(size_mb), float(target_mb)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الحجم لازم رقم"}
    if s <= 0 or t <= 0:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    heavy = f in ("json", "png", "bmp")
    if heavy and s > t:
        return {"ok": False, "format": f, "size": s,
                "verdict": f"{f} غير مضغوط ({s} ميجا) — استخدم zip أو gzip"}
    return {"ok": True, "format": f, "size": s, "verdict": f"حجم الأرشيف مقبول ({s} ميجا)"}


def exclude_drafts(records) -> dict:
    """١٩٩٠: استبعاد المسودات المؤقتة من الأرشيف الأساسي."""
    rows = [r for r in (records or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش سجلات"}
    keep = [r for r in rows if not r.get("draft") and not r.get("welcome")]
    dropped = len(rows) - len(keep)
    return {"ok": True, "keep": len(keep), "dropped": dropped,
            "verdict": f"اتشال {dropped} مسودة/ترحيب من الأرشيف"}


def timestamp_each(records) -> dict:
    """١٩٩٤: طابع زمني دقيق لكل سجل مؤرشف."""
    rows = [r for r in (records or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش سجلات"}
    missing = [i + 1 for i, r in enumerate(rows) if not _w(r.get("at"))]
    return {"ok": not missing, "missing": missing,
            "verdict": (f"{len(missing)} سجل بلا طابع زمني" if missing
                        else f"{len(rows)} سجل بطابعه الزمني")}


def temp_retention_hours(hours: float, limit: float = 24) -> dict:
    """٢٠٠٢: توضيح مدة بقاء النسخ المؤقتة على الخادم."""
    try:
        h, l = float(hours), float(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الساعات لازم رقم"}
    if h < 0 or l <= 0:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    return {"ok": h <= l, "hours": h,
            "verdict": (f"النسخة المؤقتة تبقى {h} ساعة — تتقال للطالب" if h <= l
                        else f"{h} ساعة أطول من الحد {l} — ما تبقاش على الخادم")}


def json_pretty(obj) -> dict:
    """٢٠٠٣: أرشيف JSON منظم وسهل القراءة."""
    try:
        text = json.dumps(obj, ensure_ascii=False, indent=2)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "المحتوى مش قابل للتحويل لـJSON"}
    return {"ok": True, "text": text, "lines": text.count("\n") + 1,
            "verdict": f"JSON منسّق في {text.count(chr(10)) + 1} سطر"}


def archive_report(success: bool, error: str = "") -> dict:
    """٢٠٠٤: تقرير نجاح أو تعثر الأرشفة بوضوح."""
    e = _w(error)
    if success:
        return {"ok": True, "message": "الأرشيف جاهز للتنزيل", "verdict": "تقرير نجاح واضح"}
    if not e:
        return {"ok": False, "message": "الأرشفة ما كملتش",
                "verdict": "تعثر بلا سبب — لازم سبب مفهوم للطالب"}
    return {"ok": False, "message": f"الأرشفة ما كملتش: {e}",
            "verdict": "تقرير تعثر بسبب مفهوم"}


def maintenance_mode(enabled: bool) -> dict:
    """٢٠٠٨: وضع صيانة أثناء توقف الخدمة."""
    if enabled:
        return {"ok": True, "reply": "الخدمة في صيانة قصيرة — شغلك محفوظ، هرجع حالًا",
                "verdict": "رد صيانة واضح بدل صمت"}
    return {"ok": True, "reply": None, "verdict": "الخدمة شغالة عادي"}


def verify_restore(before: dict, after: dict) -> dict:
    """٢٠٠٩: التحقق من تطابق السجلات بعد الاستعادة."""
    if not isinstance(before, dict) or not isinstance(after, dict):
        return {"ok": False, "verdict": "محتاج قبل وبعد"}
    missing = [k for k in before if k not in after]
    changed = [k for k in before if k in after and before[k] != after[k]]
    return {"ok": not missing and not changed, "missing": missing, "changed": changed,
            "verdict": (f"{len(missing)} ناقص و{len(changed)} متغير بعد الاستعادة"
                        if missing or changed else "الاستعادة مطابقة")}


def restore_last_context(context: str = "", topic: str = "") -> dict:
    """٢٠١٤: استعادة سياق المحادثة الأخيرة بعد انقطاع الخدمة."""
    c, t = _w(context), _w(topic)
    if not c:
        return {"ok": False, "verdict": "مفيش سياق محفوظ"}
    return {"ok": True, "context": c, "topic": t or None,
            "verdict": "السياق الأخير اترجع — نكمل من نفس النقطة"}


def transfer_all(memory: bool, grades: bool, notes: bool) -> dict:
    """٢٠٢٨: نقل كامل للذاكرة الطويلة وسجل الأخطاء والملاحظات."""
    parts = {"الذاكرة": memory, "الدرجات": grades, "الملاحظات": notes}
    missing = [k for k, v in parts.items() if not v]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": f"النقل ناقص: {'، '.join(missing)}"}
    return {"ok": True, "transferred": list(parts), "verdict": "نقل كامل لكل الأجزاء"}


def platform_compat(from_platform: str, to_platform: str) -> dict:
    """٢٠٣٤: فحص التوافق عند النقل بين واتساب وتيليجرام."""
    f, t = _w(from_platform), _w(to_platform)
    if not f or not t:
        return {"ok": False, "verdict": "محتاج المنصتين"}
    if f == t:
        return {"ok": True, "compatible": True, "verdict": "نفس المنصة"}
    return {"ok": True, "compatible": True, "from": f, "to": t,
            "note": "الرسائل القديمة بتتنقل كنص، والمزايا الخاصة بالمنصة مش بتتنقل",
            "verdict": f"النقل من {f} لـ{t} متاح بحدوده"}


def export_notes(notes, printable: bool = True) -> dict:
    """٢٠٣٧: تصدير الملاحظات كملف قابل للقراءة والطباعة."""
    ns = _lst(notes)
    if not ns:
        return {"ok": False, "verdict": "مفيش ملاحظات"}
    return {"ok": True, "count": len(ns), "printable": bool(printable),
            "verdict": f"{len(ns)} ملاحظة مصدّرة" + (" وقابلة للطباعة" if printable else "")}


def export_terms(terms) -> dict:
    """٢٠٤١: تصدير قائمة المصطلحات والقواعد المستخرجة."""
    ts = _lst(terms)
    if not ts:
        return {"ok": False, "verdict": "مفيش مصطلحات مستخرجة"}
    return {"ok": True, "count": len(ts), "list": ts[:5],
            "verdict": f"{len(ts)} مصطلح مصدّر"}


def choose_format(purpose: str) -> dict:
    """٢٠٤٣: اختيار الصيغة قبل بدء التصدير."""
    p = _w(purpose)
    table = {"درجات": "CSV", "طباعة": "PDF", "مذاكرة": "TXT", "أرشيف": "JSON"}
    if p not in table:
        return {"ok": False, "purposes": list(table), "verdict": "غرض غير معروف"}
    return {"ok": True, "purpose": p, "format": table[p], "verdict": f"{p} → {table[p]}"}


def final_review_pack(items) -> dict:
    """٢٠٤٤: حزمة مراجعة نهائية مجمّعة لليلة الامتحان."""
    its = _lst(items)
    if not its:
        return {"ok": False, "verdict": "مفيش عناصر للتجميع"}
    return {"ok": True, "pack": its, "count": len(its),
            "verdict": f"حزمة واحدة فيها {len(its)} عنصر بدل ملفات متفرقة"}


def include_sources(notes) -> dict:
    """٢٠٤٩: رابط أو مرجع مصدر كل ملاحظة في التصدير."""
    rows = [r for r in (notes or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش ملاحظات"}
    missing = [i + 1 for i, r in enumerate(rows) if not _w(r.get("source"))]
    return {"ok": not missing, "missing": missing,
            "verdict": (f"{len(missing)} ملاحظة بلا مصدر في التصدير" if missing
                        else "كل ملاحظة بمصدرها")}


def export_lessons_homework(lessons) -> dict:
    """٢٠٥٠: تصدير سجل الحصص والواجبات المسجلة."""
    ls = _lst(lessons)
    if not ls:
        return {"ok": False, "verdict": "مفيش حصص مسجلة"}
    return {"ok": True, "count": len(ls), "verdict": f"{len(ls)} حصة/واجب مصدّر"}


def copy_ready_summary(text: str, max_words: int = 120) -> dict:
    """٢٠٥٢: نسخ ملخص نصي جاهز للإرسال."""
    t = _w(text)
    try:
        m = int(max_words)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الحد لازم رقم"}
    if not t:
        return {"ok": False, "verdict": "مفيش نص"}
    words = t.split()
    out = " ".join(words[:m])
    return {"ok": True, "text": out, "truncated": len(words) > m,
            "verdict": "ملخص جاهز للنسخ والإرسال"}


def footer(generated_at: str, limits: str) -> dict:
    """٢٠٥٣: تذييل بتاريخ التوليد وحدود البيانات."""
    g, l = _w(generated_at), _w(limits)
    if not g or not l:
        return {"ok": False, "verdict": "التذييل محتاج تاريخ التوليد وحدود البيانات"}
    return {"ok": True, "footer": f"اتولد في {g} — {l}", "verdict": "تذييل كامل"}


def exclude_large_attachments(attachments, max_mb: float = 10) -> dict:
    """٢٠٥٩: منع أرشفة المرفقات الضخمة أو غير الدراسية."""
    rows = [r for r in (attachments or []) if isinstance(r, dict)]
    try:
        m = float(max_mb)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الحد لازم رقم"}
    if not rows:
        return {"ok": True, "kept": [], "verdict": "مفيش مرفقات"}
    kept, skipped = [], []
    for r in rows:
        try:
            size = float(r.get("size_mb") or 0)
        except (TypeError, ValueError):
            return {"ok": False, "verdict": "أحجام المرفقات لازم أرقام"}
        (kept if size <= m and not r.get("unrelated") else skipped).append(_w(r.get("name")))
    return {"ok": True, "kept": kept, "skipped": skipped,
            "verdict": f"{len(kept)} مرفق في الأرشيف و{len(skipped)} مستبعد"}


def cleanup_failed_exports(pending) -> dict:
    """٢٠٦٠: تنظيف النسخ المؤقتة الفاشلة أو غير المكتملة."""
    ps = _lst(pending)
    if not ps:
        return {"ok": True, "cleaned": 0, "verdict": "مفيش نسخ مؤقتة فاشلة"}
    return {"ok": True, "cleaned": len(ps),
            "verdict": f"{len(ps)} نسخة مؤقتة فاشلة اتنضفت"}


def storage_warning(used_mb: float, limit_mb: float) -> dict:
    """٢٠٦١: تنبيه عند الاقتراب من حد التخزين."""
    try:
        u, l = float(used_mb), float(limit_mb)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأحجام لازم أرقام"}
    if u < 0 or l <= 0:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    share = u / l
    return {"ok": share < 0.8, "share": round(share, 2),
            "verdict": (f"استخدمت {round(share * 100)}% من الحد — قربت من الآخر" if share >= 0.8
                        else f"استخدمت {round(share * 100)}% من الحد")}


def transparency_message() -> dict:
    """٢٠٦٢: توثيق صريح للحدود والأمان والتكلفة."""
    return {"ok": True,
            "message": "اللي بيتأرشف: درجاتك وملاحظاتك وسجل مراجعتك. اللي مش بيتأرشف: كلمات المرور. "
                       "التكلفة عليك صفر، والملف بيتشال من الخادم بعد ٢٤ ساعة.",
            "verdict": "رسالة حدود وأمان واضحة"}


def unlink_deleted_attachments(archive_items, deleted) -> dict:
    """٢٠٦٣: إلغاء ربط المرفقات المحذوفة من الأرشيفات الجاية."""
    ai = {_w(x) for x in (archive_items or []) if _w(x)}
    dl = {_w(x) for x in (deleted or []) if _w(x)}
    still = sorted(ai & dl)
    return {"ok": not still, "still_linked": still,
            "verdict": (f"{len(still)} مرفق محذوف لسه مربوط بالأرشيف" if still
                        else "المحذوف مش مربوط بأرشيف جديد")}


def differential_archive(new_items, last_archive) -> dict:
    """٢٠٦٤: أرشفة تفاضلية للبيانات الجديدة فقط."""
    ni = {_w(x) for x in (new_items or []) if _w(x)}
    la = {_w(x) for x in (last_archive or []) if _w(x)}
    fresh = sorted(ni - la)
    return {"ok": True, "fresh": fresh, "skipped": len(ni & la),
            "verdict": f"{len(fresh)} عنصر جديد بس في الأرشيف التفاضلي"}


def include_mastery(lessons) -> dict:
    """٢٠٦٧: تضمين حالة إتقان الدروس والأخطاء المحلولة."""
    rows = [r for r in (lessons or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش دروس"}
    missing = [i + 1 for i, r in enumerate(rows) if r.get("mastered") is None]
    return {"ok": not missing, "missing": missing,
            "verdict": (f"{len(missing)} درس بلا حالة إتقان في الأرشيف" if missing
                        else "حالة الإتقان مضمّنة لكل درس")}


def restore_grades(history) -> dict:
    """٢٠٦٩: استعادة الدرجات مع الحفاظ على أصلها وتعديلاتها."""
    rows = [r for r in (history or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش سجل درجات"}
    missing = [i + 1 for i, r in enumerate(rows) if r.get("original") is None]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": f"{len(missing)} درجة بلا أصل محفوظ — التعديل هيضيع السجل"}
    changed = [r for r in rows if r.get("current") is not None and r.get("current") != r.get("original")]
    return {"ok": True, "count": len(rows), "changed": len(changed),
            "verdict": f"{len(rows)} درجة مستعادة ({len(changed)} معدّلة بأصلها)"}


def phone_change_plan(same_device: bool) -> dict:
    """٢٠٧١: خطة انتقال سلسة عند تغيير رقم الهاتف."""
    if same_device:
        return {"ok": True, "steps": ["أكد الرقم الجديد", "الحساب والبيانات تفضل زي ما هي"],
                "verdict": "تغيير الرقم على نفس الجهاز — مفيش فقد بيانات"}
    return {"ok": True, "steps": ["نزّل نسخة أرشيف قبل التغيير", "أكد الرقم الجديد",
                                  "استرجع الأرشيف لو الجهاز اتغير"],
            "verdict": "جهاز جديد — نسخة أرشيف قبل التغيير"}


def transfer_complete_notice(done: bool, parts: int = 0) -> dict:
    """٢٠٧٢: إشعار عند اكتمال نقل الحساب."""
    try:
        n = int(parts)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الأجزاء لازم رقم"}
    if not done:
        return {"ok": True, "notice": f"النقل شغال ({n} جزء خلص)",
                "verdict": "إشعار تقدّم النقل"}
    return {"ok": True, "notice": "النقل اكتمل — كل بياناتك موجودة",
            "verdict": "إشعار اكتمال النقل"}


def comparison_table(rows) -> dict:
    """٢٠٧٣: جدول مقارنة الأداء عبر المواد والفترات."""
    rs = [r for r in (rows or []) if isinstance(r, dict)]
    if not rs:
        return {"ok": False, "verdict": "مفيش صفوف للمقارنة"}
    return {"ok": True, "rows": len(rs), "columns": ["المادة", "الفترة", "الأداء"],
            "verdict": f"جدول مقارنة بـ{len(rs)} صف"}


def plain_text_export(notes) -> dict:
    """٢٠٧٤: تصدير الملاحظات بصيغة نص عادي نظيف."""
    ns = _lst(notes)
    if not ns:
        return {"ok": False, "verdict": "مفيش ملاحظات"}
    text = "\n".join(f"- {n}" for n in ns)
    return {"ok": True, "text": text, "format": "txt",
            "verdict": f"{len(ns)} ملاحظة في ملف نص عادي"}


def strip_internal_errors(text: str) -> dict:
    """٢٠٧٥: منع رسائل الخطأ التقنية الداخلية في الملفات المصدّرة."""
    t = str(text or "")
    if not t.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    patterns = (r"Traceback", r"File \"", r"0x[0-9a-f]{6,}", r"sqlalchemy", r"Exception")
    found = [p for p in patterns if re.search(p, t, re.IGNORECASE)]
    if found:
        return {"ok": False, "found": found,
                "verdict": "الملف فيه تفاصيل تقنية داخلية — تتشال قبل التصدير"}
    return {"ok": True, "verdict": "مفيش رسائل تقنية داخلية"}


def privacy_notice() -> dict:
    """٢٠٧٦: تنبيه خصوصية داخل الأرشيفات المصدّرة."""
    return {"ok": True, "notice": "الملف ده فيه بياناتك الدراسية — خليه في مكان خاص",
            "verdict": "تنبيه خصوصية مضمّن"}


def separate_archive_path(archive_seconds: float, reply_seconds: float) -> dict:
    """٢٠٧٨: فصل مسار الأرشفة عن مسار الرد الفوري."""
    try:
        a, r = float(archive_seconds), float(reply_seconds)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأزمنة لازم أرقام"}
    if a <= 0 or r <= 0:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    return {"ok": a > r, "archive": a, "reply": r,
            "verdict": ("الأرشفة أطول من الرد — تتشغل في مسار منفصل" if a > r
                        else "الأرشفة سريعة — مسار واحد كفاية")}


def restore_after_wipe(has_backup: bool) -> dict:
    """٢٠٨١: استعادة السجل بعد مسح بيانات تطبيق المراسلة."""
    if has_backup:
        return {"ok": True, "restorable": True,
                "verdict": "فيه أرشيف محفوظ — الاستعادة ممكنة"}
    return {"ok": False, "restorable": False,
            "verdict": "مفيش أرشيف محفوظ — ما نوعدش باستعادة مش مضمونة"}


def frequent_errors_sheet(errors, limit: int = 10) -> dict:
    """٢٠٨٤: ورقة الأخطاء الأكثر تكرارًا قابلة للطباعة."""
    rows = [r for r in (errors or []) if isinstance(r, dict)]
    try:
        l = int(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الحد لازم رقم"}
    if not rows or l < 1:
        return {"ok": False, "verdict": "محتاج أخطاء وحدًا موجبًا"}
    ordered = sorted(rows, key=lambda r: float(r.get("count") or 0), reverse=True)[:l]
    return {"ok": True, "sheet": [_w(r.get("error")) for r in ordered],
            "verdict": f"ورقة فيها {len(ordered)} خطأ متكرر"}


def archive_before_beta(enabled: bool) -> dict:
    """٢٠٨٨: أرشفة السجل قبل تفعيل ميزة تجريبية."""
    if enabled:
        return {"ok": True, "archived": True,
                "verdict": "أرشيف اتحفظ قبل تفعيل الميزة التجريبية"}
    return {"ok": False, "archived": False,
            "verdict": "ميزة تجريبية بلا أرشيف قبلها — تتفعل بعد الحفظ"}


def transfer_preferences(prefs) -> dict:
    """٢٠٩٠: نقل تفضيلات التذكيرات ومواعيد المذاكرة مع الحساب."""
    ps = _lst(prefs)
    if not ps:
        return {"ok": False, "verdict": "مفيش تفضيلات للنقل"}
    return {"ok": True, "count": len(ps), "prefs": ps,
            "verdict": f"{len(ps)} تفضيل بيتنقل مع الحساب"}


def grades_table_with_total(grades) -> dict:
    """٢٠٩١: جدول الدرجات مع المجموع والنسبة التقديرية."""
    rows = [r for r in (grades or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش درجات"}
    total = 0.0
    maximum = 0.0
    for r in rows:
        try:
            total += float(r.get("score") or 0)
            maximum += float(r.get("max") or 0)
        except (TypeError, ValueError):
            return {"ok": False, "verdict": "الدرجات لازم أرقام"}
    if maximum <= 0:
        return {"ok": False, "verdict": "الدرجات النهائية مش محددة"}
    pct = round(total / maximum * 100, 1)
    return {"ok": True, "total": total, "max": maximum, "percent": pct,
            "verdict": f"المجموع {total} من {maximum} ({pct}%)"}


def error_sort(order: str) -> dict:
    """٢٠٩٢: ترتيب الأخطاء من الأحدث أو حسب الأولوية."""
    o = _w(order)
    allowed = {"الأحدث": "by date desc", "الأقدم": "by date asc", "الأهم": "by priority desc"}
    if o not in allowed:
        return {"ok": False, "options": list(allowed), "verdict": "ترتيب غير معروف"}
    return {"ok": True, "order": o, "rule": allowed[o], "verdict": f"ترتيب الأخطاء: {o}"}


def confidence_flag(confirmed: bool) -> dict:
    """٢١١٤: هل الملاحظة مؤكدة أم تحتاج مراجعة."""
    return {"ok": True, "confirmed": bool(confirmed),
            "label": "مؤكدة" if confirmed else "تحتاج مراجعة",
            "verdict": "الملاحظة مؤكدة" if confirmed else "الملاحظة مبدئية — تتوثق قبل الاعتماد"}

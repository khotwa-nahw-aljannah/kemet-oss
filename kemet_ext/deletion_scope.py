"""نطاق الحذف: الحذف الكامل، الحذف الجزئي حسب المادة أو الفترة، حذف الأخطاء والدرجات
بس أو الذاكرة بس، التأكيد المزدوج، إيصال تفصيلي بما اتحذف، منع الاستدعاء الشبحي، حذف
الملفات المرفقة والمولدة، إيقاف التذكيرات المرتبطة، منع الاسترجاع التلقائي، وحذف
العناصر الحساسة بس.

بنود دفعة ١٢ جيميناي (high): ١٤٥٢–١٤٦٧.
"""
from __future__ import annotations

import re

DATA_AREAS = ("answers", "progress", "memories", "files", "grades", "errors",
              "summaries", "schedules", "cache")

SENSITIVE_KINDS = ("صحي", "أسري", "عاطفي", "محرج", "شخصي حساس")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-0-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def full_erase(student_id: str) -> dict:
    """حذف كامل لبيانات الطالب من القاعدة والذاكرة والملفات (البند ١٤٥٢)."""
    if not str(student_id or "").strip():
        return {"ok": False, "verdict": "مفيش هوية للحذف"}
    return {"ok": True, "student_id": student_id, "areas": list(DATA_AREAS),
            "verdict": f"حذف كامل على {len(DATA_AREAS)} منطقة بيانات"}


def partial_by_subject(student_id: str, subject: str) -> dict:
    """حذف جزئي حسب المادة أو الفرع الدراسي (البند ١٤٥٣)."""
    if not str(student_id or "").strip() or not str(subject or "").strip():
        return {"ok": False, "verdict": "محتاج الطالب والمادة"}
    return {"ok": True, "subject": subject,
            "areas": ["answers", "errors", "memories", "summaries"],
            "keep": ["grades", "files"],
            "verdict": f"حذف بيانات مادة {subject} بس، وباقي المواد زي ما هي"}


def partial_by_period(start_day: float, end_day: float) -> dict:
    """حذف جزئي حسب النطاق الزمني (البند ١٤٥٤)."""
    start, end = float(start_day), float(end_day)
    if start < 0 or end < 0:
        return {"ok": False, "verdict": "النطاق الزمني غير صالح"}
    if end <= start:
        return {"ok": False, "verdict": "نهاية النطاق لازم تكون بعد بدايته"}
    return {"ok": True, "start": start, "end": end,
            "areas": ["answers", "errors", "summaries", "memories"],
            "verdict": f"حذف سجلات الفترة من يوم {start:g} ليوم {end:g}"}


def selective_delete(kinds) -> dict:
    """حذف الأخطاء والدرجات فقط مع الإبقاء على الملخصات أو العكس (البند ١٤٥٥)."""
    rows = [str(k) for k in (kinds or []) if str(k).strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش أنواع محددة للحذف"}
    unknown = [k for k in rows if k not in DATA_AREAS]
    if unknown:
        return {"ok": False, "verdict": "أنواع غير معروفة: " + "، ".join(unknown)}
    keep = [k for k in DATA_AREAS if k not in rows]
    return {"ok": True, "delete": rows, "keep": keep,
            "verdict": f"حذف {len(rows)} نوع، وإبقاء {len(keep)}"}


def double_confirm(first: bool, second: bool) -> dict:
    """تأكيد صريح مزدوج قبل الحذف النهائي (البند ١٤٥٦)."""
    if not first:
        return {"ok": True, "proceed": False, "stage": 1,
                "verdict": "التأكيد الأول مطلوب — اكتب «احذف»"}
    if not second:
        return {"ok": True, "proceed": False, "stage": 2,
                "verdict": "تأكيد تاني مطلوب: اكتب «احذف نهائي»"}
    return {"ok": True, "proceed": True, "stage": 2,
            "verdict": "التأكيد المزدوج اكتمل — الحذف ينفذ"}


def deletion_receipt(report: dict) -> dict:
    """إيصال مفصل يوضح ما تم حذفه فعليًا (البند ١٤٥٧)."""
    if not report:
        return {"ok": False, "verdict": "مفيش تقرير حذف"}
    deleted = {k: int(v) for k, v in (report.get("deleted") or {}).items()}
    failed = [str(f) for f in (report.get("failed") or [])]
    total = sum(deleted.values())
    if failed:
        return {"ok": False, "deleted": deleted, "failed": failed,
                "verdict": "الحذف مش مكتمل — فشل في: " + "، ".join(failed)}
    return {"ok": True, "deleted": deleted, "total": total,
            "verdict": f"اتحذف {total} عنصر من {len(deleted)} منطقة"}


def memory_purge_check(audit) -> dict:
    """أثر الحذف على الذاكرة الطويلة ومنع الاستدعاء الشبحي (البند ١٤٥٨)."""
    rows = [a for a in (audit or []) if str(a.get("where") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش تدقيق ذاكرة"}
    ghosts = [a for a in rows if int(a.get("recalled", 0)) > 0]
    if ghosts:
        return {"ok": False, "ghosts": ghosts,
                "verdict": "لسه في استدعاء شبحي لبيانات محذوفة: " +
                           "، ".join(str(g["where"]) for g in ghosts)}
    return {"ok": True, "ghosts": [], "verdict": "مفيش استدعاء شبحي بعد الحذف"}


def files_purge(files) -> dict:
    """أثر الحذف على الملفات المرفقة والمولدة (البند ١٤٥٩)."""
    rows = [f for f in (files or []) if str(f.get("name") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش ملفات"}
    left = [f for f in rows if not f.get("deleted")]
    if left:
        return {"ok": False, "left": len(left),
                "verdict": f"{len(left)} ملف لسه موجود — الحذف مش مكتمل"}
    return {"ok": True, "left": 0, "verdict": f"{len(rows)} ملف اتمسح"}


def scheduled_stop(tasks) -> dict:
    """إيقاف التذكيرات والمراجعات المرتبطة ببيانات محذوفة (البند ١٤٦١)."""
    rows = [t for t in (tasks or []) if str(t.get("id") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش مهام مجدولة"}
    affected = [t for t in rows if t.get("data_deleted")]
    keep = [t for t in rows if not t.get("data_deleted")]
    return {"ok": True, "stopped": len(affected), "keep": len(keep),
            "verdict": (f"{len(affected)} تذكير اتوقف لأنه مربوط ببيانات محذوفة" if affected
                        else "مفيش تذكيرات مربوطة ببيانات محذوفة")}


def no_auto_restore(attempt: dict) -> dict:
    """منع استرجاع البيانات المحذوفة تلقائيًا (البند ١٤٦٣)."""
    if not attempt:
        return {"ok": False, "verdict": "مفيش محاولة استرجاع"}
    if attempt.get("automatic"):
        return {"ok": False, "blocked": True,
                "verdict": "الاسترجاع التلقائي بعد الحذف النهائي ممنوع"}
    if not attempt.get("explicit_request"):
        return {"ok": False, "blocked": True,
                "verdict": "الاسترجاع محتاج طلب صريح من الطالب"}
    return {"ok": True, "allowed": True,
            "verdict": "استرجاع بطلب صريح — من نسخة محفوظة قبل الحذف بس"}


def memory_only_delete(scope: str) -> dict:
    """حذف الذاكرة طويلة الأمد فقط مع الإبقاء على سجل الدرجات (البند ١٤٦٥)."""
    key = str(scope or "").strip()
    if key == "الذاكرة فقط":
        return {"ok": True, "delete": ["memories"], "keep": ["grades", "errors", "answers"],
                "verdict": "الذاكرة اتمسحت وسجل الدرجات زي ما هو"}
    if key == "الدرجات فقط":
        return {"ok": True, "delete": ["grades"], "keep": ["memories", "answers"],
                "verdict": "سجل الدرجات اتمسح والذاكرة زي ما هي"}
    return {"ok": False, "verdict": "النطاق لازم يكون «الذاكرة فقط» أو «الدرجات فقط»"}


def sensitive_only_delete(items) -> dict:
    """حذف العناصر الحساسة أو المحرجة فقط بأمر واحد (البند ١٤٦٧)."""
    rows = [i for i in (items or []) if str(i.get("text") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش عناصر"}
    sensitive = [i for i in rows if str(i.get("kind") or "") in SENSITIVE_KINDS]
    if not sensitive:
        return {"ok": True, "delete": [], "count": 0,
                "verdict": "مفيش عناصر حساسة محفوظة"}
    return {"ok": True, "delete": sensitive, "count": len(sensitive),
            "verdict": f"{len(sensitive)} عنصر حساس اتمسح والباقي زي ما هو"}

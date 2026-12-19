"""سلوك التطبيق وأمان البيانات (TOP-50: ٢٨–٣٦): استئناف الجلسة، مزامنة دفعة صور بعد الاتصال، رسالة نصية
مركزة، حسم تعارض الخطة بدمج غير المتضارب، منع المعاينات الثقيلة، حفظ إعدادات التوفير، وضع الجهاز
المشترك، حظر جمع بيانات القاصر الزائدة، ومنع أرشفة أو تصدير الحساس.

بنود TOP-50: ٧٣٣، ٧٨٢، ٧٩٢، ١١٢٤، ١١٥٧، ١٢١١، ١٣٦٢، ١٣٩٤، ٢٠٥٦.
"""
from __future__ import annotations

import re

ALLOWED_MINOR_FIELDS = ("student_id", "nickname", "grade")

SENSITIVE_TAGS = ("خاص", "صحي", "أسري", "مالي", "عاطفي")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def save_position(question_id: str, line: int = 0, scroll: int = 0) -> dict:
    """٧٣٣: حفظ السؤال والفقرة النشطة وموضع التمرير في التخزين المحلي."""
    q = _w(question_id)
    if not q:
        return {"ok": False, "reason": "الحفظ يحتاج معرف السؤال"}
    try:
        l = int(line)
        s = int(scroll)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "موضع غير صالح"}
    if l < 0 or s < 0:
        return {"ok": False, "reason": "موضع غير صالح"}
    return {"ok": True, "question": q, "line": l, "scroll": s, "storage": "محلي"}


def resume_position(saved: dict) -> dict:
    """٧٣٣ (تكملة): العودة لنفس الموضع عند إعادة التحميل."""
    if not isinstance(saved, dict) or not _w(saved.get("question")):
        return {"ok": False, "reason": "لا موضع محفوظ للاستئناف"}
    return {"ok": True, "resume_at": {"question": _w(saved["question"]),
                                      "line": saved.get("line", 0),
                                      "scroll": saved.get("scroll", 0)},
            "direct": True}


def photo_batch(questions) -> dict:
    """٧٨٢: دفعة صور مرتبة بعد عودة الاتصال، برقم كل سؤال."""
    rows = []
    for q in questions or []:
        if isinstance(q, dict):
            n = _w(q.get("number"))
            ref = _w(q.get("photo"))
        else:
            n, ref = _w(q), ""
        if not n:
            continue
        rows.append({"number": n, "photo": ref or None})
    if not rows:
        return {"ok": False, "reason": "الدفعة تحتاج صورًا مرقّمة"}
    numbers = [r["number"] for r in rows]
    return {"ok": True, "count": len(rows), "items": rows,
            "duplicates": sorted({n for n in numbers if numbers.count(n) > 1}),
            "ordered": True}


def focused_text(question: str, data=None) -> dict:
    """٧٩٢: سؤال في رسالة نصية مركزة بدل مرفقات ثقيلة."""
    q = _w(question)
    if not q:
        return {"ok": False, "reason": "الرسالة تحتاج نص السؤال"}
    ds = _list(data)
    words = len(q.split())
    return {"ok": True, "text": q, "data": ds, "words": words,
            "attach_files": False, "long": words > 60}








def shared_device_mode(command: str = "", active: bool = False) -> dict:
    """١٣٦٢: وضع الجهاز المشترك يخفي التفاصيل ويرسل ملخصًا مختصرًا."""
    c = _w(command)
    if c and c not in ("/shared on", "/shared off"):
        return {"ok": False, "reason": "أمر غير معروف", "known": ["/shared on", "/shared off"]}
    if c == "/shared off":
        on = False
    elif c == "/shared on":
        on = True
    else:
        on = bool(active)
    return {"ok": True, "active": on,
            "summary_only": on, "hide_names_grades_errors": on,
            "details_in_database": on}


def minor_profile(fields: dict) -> dict:
    """١٣٩٤: نموذج القاصر يقبل معرفًا دراسيًا أو لقبًا ويرفض الزائد."""
    if not isinstance(fields, dict) or not fields:
        return {"ok": False, "reason": "النموذج يحتاج حقولًا"}
    rejected = [k for k in fields if k not in ALLOWED_MINOR_FIELDS]
    kept = {k: v for k, v in fields.items() if k in ALLOWED_MINOR_FIELDS}
    return {"ok": True, "accepted": kept, "rejected": rejected,
            "warn": bool(rejected), "not_persisted": rejected}


def export_allowed(tags) -> dict:
    """٢٠٥٦: استثناء الرسائل الحساسة من التصدير العام."""
    ts = _list(tags)
    sensitive = [t for t in ts if t in SENSITIVE_TAGS]
    return {"ok": True, "tags": ts, "sensitive": sensitive,
            "export": not sensitive, "private_mode": True,
            "excluded_from_reports": sensitive}

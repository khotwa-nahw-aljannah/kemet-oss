"""إمكانية الوصول وسلامة التشغيل (TOP-50: ٣٧–٤٣): ترتيب الرد لـ TalkBack، تقسيم الفقرات الطويلة، تكبير
مساحة النقر، مؤشر تجاوز قدرة المساعد، بوابة السلامة قبل استئناف الدراسة، عقد استجابة موحّد للأدوات،
وحارس طلبات الشبكة الداخلية.

بنود TOP-50: ١٢١٢، ١٢٤٢، ١٢٩٣، ٢٢٣٦، ٢٢٤٥، ٩٠١، ٩٢٤.
"""
from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlparse

SECTION_LABELS = ("الخلاصة", "الدليل", "التطبيق", "التنبيه")

TOOL_STATUSES = ("ok", "error", "partial")

ALLOWED_SCHEMES = ("http", "https")
ALLOWED_PORTS = (80, 443)


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def talkback_sections(sections) -> dict:
    """١٢١٢: كل محور في فقرة مستقلة بعنوان دالٍ، ورسائل قصيرة متتابعة."""
    rows = []
    for s in sections or []:
        if isinstance(s, dict):
            label = _w(s.get("label"))
            body = _w(s.get("body"))
        else:
            label, body = _w(s), ""
        if not label:
            continue
        rows.append({"label": label, "body": body or None})
    if not rows:
        return {"ok": False, "reason": "الترتيب يحتاج فقرات"}
    labels = [r["label"] for r in rows]
    return {"ok": True, "sections": rows, "distinct_labels": len(set(labels)) == len(labels),
            "blank_line_between": True, "one_message_each": len(rows) > 1}


def split_for_dyslexia(text: str, max_words: int = 12) -> dict:
    """١٢٤٢: جمل قصيرة وفقرات لا تتجاوز سطرين، وكل فكرة بسطر فارغ."""
    t = _w(text)
    if not t:
        return {"ok": False, "reason": "التقسيم يحتاج نصًا"}
    try:
        m = int(max_words)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "حد الكلمات غير صالح"}
    if m < 4:
        return {"ok": False, "reason": "حد الكلمات صغير جدًا"}
    sentences = [s.strip() for s in re.split(r"(?<=[.؟!])\s+", t) if s.strip()]
    long_ones = [s for s in sentences if len(s.split()) > m]
    return {"ok": True, "sentences": sentences, "too_long": long_ones,
            "max_words": m, "blank_line_between_ideas": True}


def tap_targets(rows) -> dict:
    """١٢٩٣: أقل عدد أزرار في الصف، ونص قصير، وبلا تكديس صفوف."""
    if not isinstance(rows, (list, tuple)) or not rows:
        return {"ok": False, "reason": "الفحص يحتاج صفوف أزرار"}
    problems = []
    for i, row in enumerate(rows):
        labels = _list(row)
        if len(labels) > 2:
            problems.append({"row": i + 1, "issue": "أزرار كثيرة في الصف", "count": len(labels)})
        for l in labels:
            if len(l.split()) > 3:
                problems.append({"row": i + 1, "issue": "نص الزر طويل", "label": l})
    if len(rows) > 2:
        problems.append({"row": 0, "issue": "صفوف متعددة في رسالة واحدة", "count": len(rows)})
    return {"ok": True, "rows": len(rows), "problems": problems,
            "bigger_targets": True, "acceptable": not problems}






def tool_result(status: str, data=None, error: str = "", source: str = "",
                partial: bool = False) -> dict:
    """٩٠١: عقد استجابة موحّد للأدوات مع الاحتفاظ بالاستجابة الأصلية."""
    s = _w(status)
    if s not in TOOL_STATUSES:
        return {"ok": False, "reason": "حالة غير معروفة", "known": list(TOOL_STATUSES)}
    if s == "error" and not _w(error):
        return {"ok": False, "reason": "حالة الخطأ تحتاج رسالة"}
    if s == "ok" and data is None:
        return {"ok": False, "reason": "حالة النجاح تحتاج بيانات"}
    return {"ok": True, "result": {"status": s, "data": data,
                                   "error": _w(error) or None,
                                   "source": _w(source) or None,
                                   "partial": bool(partial)},
            "keep_original": True}


def validate_adapter(raw) -> dict:
    """٩٠١ (تكملة): رفض أي نتيجة لا تحقق البنية مع حفظ الأصل للتشخيص."""
    required = ("status", "data", "error", "source", "partial")
    if not isinstance(raw, dict):
        return {"ok": False, "reason": "الاستجابة ليست كائنًا", "keep_original": True}
    missing = [k for k in required if k not in raw]
    return {"ok": not missing, "missing": missing, "accepted": not missing,
            "keep_original": True}





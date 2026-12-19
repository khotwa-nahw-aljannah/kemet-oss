"""دورة حياة السؤال: استقلاله عن سياقه، مصفوفة أنواع الاستجابة، تصنيف السؤال الشرعي،
هوية طبعة الكتاب وبصمة نص المصدر، لقطة نص الفقرة، حالة الصلاحية حسب النسخة، سجل
التعديل بسبب، خريطة انتقال الفقرة، سجل الحذف المبرر، وعزل السؤال المتنازع عليه.

بنود دفعة ٩ (high): ١١٦٤–١١٨٠.
"""
from __future__ import annotations

import hashlib

RESPONSE_TYPES = ("اختيار", "مقالي", "ملء فراغ", "إعراب", "حساب")

SHARIA_TYPES = ("فقه", "عقيدة", "تفسير", "حديث", "أصول فقه", "سيرة", "لغة")

VALIDITY = ("صالح", "معلق", "ملغى")


# ------------------------------------------------------------- ١١٦٤ الاستقلال

def context_independence(question: dict, independent_answers) -> dict:
    """مراجع مستقل من غير بقية المجموعة؛ عجزه بسبب سياق غير معلن بيتسجل (البند ١١٦٤)."""
    rows = list(independent_answers or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش مراجعة مستقلة للسؤال"}
    stuck = [r for r in rows if not r.get("answered")]
    if stuck:
        reasons = {r.get("reason", "سياق غير معلن") for r in stuck}
        return {"ok": False, "stuck": len(stuck), "reasons": sorted(reasons),
                "verdict": f"{len(stuck)} مراجع عجز عن الإجابة — السؤال بيعتمد على سياق غير معلن"}
    if not question.get("stem"):
        return {"ok": False, "verdict": "مفيش نص للسؤال"}
    return {"ok": True, "verdict": f"السؤال مفهوم لوحده ({len(rows)} مراجع مستقل)"}


# ------------------------------------------------------------- ١١٦٦–١١٦٨ التصنيف

def response_type_matrix(items, target=None) -> dict:
    """نوع الاستجابة لكل سؤال، والتوزيع مقابل نسب المحرر (البند ١١٦٦)."""
    counts = {t: 0 for t in RESPONSE_TYPES}
    unknown = []
    for item in items or []:
        kind = item.get("response_type")
        if kind in counts:
            counts[kind] += 1
        else:
            unknown.append(item.get("id"))
    if unknown:
        return {"ok": False, "unknown": unknown,
                "verdict": f"{len(unknown)} سؤال من غير response_type معروف"}
    total = sum(counts.values())
    if total == 0:
        return {"ok": False, "verdict": "مفيش أسئلة"}
    drift = {}
    for kind, wanted in (target or {}).items():
        actual = counts.get(kind, 0) / total
        if abs(actual - float(wanted)) > 0.1:
            drift[kind] = {"target": float(wanted), "actual": round(actual, 3)}
    if drift:
        return {"ok": False, "counts": counts, "drift": drift,
                "verdict": "انحراف عن نسب المحرر في: " + "، ".join(sorted(drift))}
    return {"ok": True, "counts": counts, "total": total,
            "verdict": f"{total} سؤال موزعة على أنواع الاستجابة"}


def sharia_type(question: dict, allowed=SHARIA_TYPES) -> dict:
    """التصنيف الفرعي مطلوب قبل النشر (البند ١١٦٨)."""
    kind = question.get("sharia_type")
    if kind not in allowed:
        return {"ok": False, "blocked": True,
                "verdict": f"تصنيف السؤال الشرعي غير محدد ({kind or 'فاضي'}) — مش هيتنشر"}
    return {"ok": True, "type": kind, "verdict": f"التصنيف {kind}"}


def sharia_diversity(items) -> dict:
    """إحصاء تنوع التصنيفات الشرعية (البند ١١٦٨)."""
    counts = {}
    for item in items or []:
        kind = item.get("sharia_type")
        if kind not in SHARIA_TYPES:
            return {"ok": False, "bad": item.get("id"),
                    "verdict": "سؤال من غير تصنيف شرعي معروف"}
        counts[kind] = counts.get(kind, 0) + 1
    return {"ok": len(counts) >= 3, "counts": counts,
            "verdict": f"{len(counts)} تصنيف فرعي مستخدم"}


# ------------------------------------------------------------- ١١٧١–١١٧٣ المصدر

def edition_identity(edition: dict) -> dict:
    """الناشر والسنة ومعرف الملف والبصمة الرقمية (البند ١١٧١)."""
    missing = [f for f in ("publisher", "year", "file_id", "digest")
               if not str(edition.get(f) or "").strip()]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "هوية طبعة ناقصة: " + "، ".join(missing)}
    return {"ok": True, "id": edition.get("id", ""), "digest": edition["digest"],
            "verdict": f"طبعة {edition['publisher']} {edition['year']} ببصمة مسجلة"}


def source_digest(content: bytes | str) -> str:
    """بصمة SHA-256 لنص أو ملف الكتاب (البند ١١٧٢)."""
    data = content.encode("utf-8") if isinstance(content, str) else bytes(content)
    return hashlib.sha256(data).hexdigest()


def compare_digest(stored: str, current: bytes | str) -> dict:
    """ملف ببصمة مختلفة مش نسخة مطابقة من غير مراجعة (البند ١١٧٢)."""
    now = source_digest(current)
    if str(stored or "") != now:
        return {"ok": False, "stored": stored, "current": now, "review": True,
                "verdict": "بصمة الملف مختلفة — مش نسخة مطابقة، محتاج مراجعة"}
    return {"ok": True, "digest": now, "verdict": "البصمة مطابقة"}


def paragraph_snapshot(current: str, stored: str) -> dict:
    """نص الفقرة وقت الاعتماد مقابل النص الحالي (البند ١١٧٣)."""
    if not str(stored or "").strip():
        return {"ok": False, "verdict": "مفيش لقطة نص محفوظة وقت الاعتماد"}
    if str(current or "") == str(stored):
        return {"ok": True, "verdict": "النص مطابق للقطة وقت الاعتماد"}
    a, b = str(stored).split(), str(current).split()
    diff = [w for w in a if w not in b] + [w for w in b if w not in a]
    return {"ok": False, "diff": diff[:8], "review": True,
            "verdict": "النص اتغير بعد الاعتماد — الفروق للمراجع قبل النشر"}


# ------------------------------------------------------------- ١١٧٤–١١٧٦ النسخ

def validity_status(question: dict, active_edition: str) -> dict:
    """صالح/معلق/ملغى لكل إصدار، والبنك بيستبعد المعلق والملغى (البند ١١٧٤)."""
    status = question.get("status")
    if status not in VALIDITY:
        return {"ok": False, "verdict": f"حالة غير معروفة ({status or 'فاضية'})"}
    edition = question.get("edition")
    usable = status == "صالح" and edition == active_edition
    return {"ok": usable, "status": status, "edition": edition,
            "usable_in_bank": usable,
            "verdict": (f"السؤال {status} للإصدار {edition} — "
                        + ("بيدخل بنك الأسئلة" if usable else "مستبعد من الإصدار النشط"))}


def revision_log(previous: dict, new: dict) -> dict:
    """نسخة سابقة وجديدة وسبب التغيير، وممنوع الكتابة فوق النسخة القديمة (البند ١١٧٥)."""
    if not str(new.get("reason") or "").strip():
        return {"ok": False, "verdict": "تعديل من غير سبب مسجل"}
    if not str(new.get("approved_at") or "").strip():
        return {"ok": False, "verdict": "تعديل من غير تاريخ اعتماد"}
    if previous.get("id") and previous.get("id") == new.get("id") and previous.get("stem") == new.get("stem"):
        return {"ok": False, "verdict": "التعديل مش بيغير حاجة — مش محتاج نسخة"}
    return {"ok": True, "previous": previous.get("id"), "current": new.get("id"),
            "reason": new["reason"],
            "verdict": f"نسخة جديدة بسبب: {new['reason']} — القديمة محفوظة"}


def paragraph_transition(old_id: str, new_id: str, content_match: bool,
                         position_matches: bool) -> dict:
    """نقل ارتباطات الأسئلة بعد التحقق من تطابق المحتوى ودلالة الموضع (البند ١١٧٦)."""
    if not str(old_id or "").strip() or not str(new_id or "").strip():
        return {"ok": False, "verdict": "معرف قديم أو جديد ناقص"}
    if not content_match:
        return {"ok": False, "blocked": True,
                "verdict": "المحتوى مش متطابق — مفيش نقل للارتباطات"}
    if not position_matches:
        return {"ok": False, "blocked": True,
                "verdict": "دلالة الموضع مختلفة — مفيش نقل قبل مراجعة"}
    return {"ok": True, "from": old_id, "to": new_id,
            "verdict": f"نقل الارتباطات من {old_id} لـ{new_id} بعد التحقق"}


# ------------------------------------------------------------- ١١٧٩–١١٨٠ الحذف والنزاع

def deletion_log(entry: dict) -> dict:
    """حذف بمرجع قرار وتاريخ، والأسئلة المتأثرة قابلة للاستعادة (البند ١١٧٩)."""
    missing = [f for f in ("decision_ref", "date") if not str(entry.get(f) or "").strip()]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "حذف من غير " + "، ".join(missing)}
    affected = list(entry.get("affected_questions") or [])
    return {"ok": True, "affected": affected, "restorable": True,
            "verdict": f"حذف موثق ({entry['decision_ref']}) و{len(affected)} سؤال قابل للاستعادة"}


def contested_question(question: dict, reviews) -> dict:
    """سؤال متنازع على نسخته: رأي كل مراجع، وممنوع النشر قبل قرار موثق (البند ١١٨٠)."""
    rows = list(reviews or [])
    if not question.get("contested"):
        return {"ok": True, "blocked": False, "verdict": "السؤال مش متنازع عليه"}
    if not rows:
        return {"ok": False, "blocked": True, "verdict": "متنازع عليه من غير آراء مسجلة"}
    missing = [r for r in rows if not str(r.get("reviewer") or "").strip()]
    if missing:
        return {"ok": False, "blocked": True, "verdict": "رأي من غير معرف مراجع"}
    decision = question.get("decision")
    if not decision:
        return {"ok": False, "blocked": True, "reviews": len(rows),
                "verdict": f"{len(rows)} رأي مسجل ومفيش قرار موثق — مش هيتنشر في النسخة النشطة"}
    return {"ok": True, "blocked": False, "decision": decision, "reviews": len(rows),
            "verdict": f"قرار موثق ({decision}) بعد {len(rows)} رأي"}

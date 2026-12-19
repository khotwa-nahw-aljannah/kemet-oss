"""الشبكة المتقطعة وتوفير البيانات: تجميع الطلبات، تقدير الاستهلاك، تعارض التعديلات،
اختصار الردود، ومزامنة الصف المنتظر.

بنود دفعة ٧: ٧٣٤، ٧٣٧، ٧٣٨، ٧٣٩، ٧٦٣.
"""
from __future__ import annotations

import hashlib


def _sha(text: str) -> str:
    return hashlib.sha256(str(text or "").encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------- ٧٣٤ التجميع

def batch_requests(actions, max_batch: int = 20, max_bytes: int = 64_000) -> dict:
    """الطلبات الصغيرة بتتجمّع في اتصال واحد بدل اتصال لكل نقرة (البند ٧٣٤)."""
    rows = list(actions or [])
    if not rows:
        return {"batches": [], "verdict": "مفيش طلبات تتجمّع"}
    batches, current, size = [], [], 0
    for action in rows:
        cost = int(action.get("bytes") or 200)
        if current and (len(current) >= max_batch or size + cost > max_bytes):
            batches.append(current)
            current, size = [], 0
        current.append(action.get("id") or action.get("name"))
        size += cost
    if current:
        batches.append(current)
    saved = len(rows) - len(batches)
    return {"batches": batches, "calls": len(batches), "saved_calls": saved,
            "verdict": f"{len(rows)} طلب في {len(batches)} اتصال (وفّر {saved} اتصال)"}


# ---------------------------------------------------------------- ٧٣٧ تقدير البيانات

SIZE_HINTS = {"سؤال": 12, "رد": 8, "صورة": 220, "حزمة درس": 900, "فيديو": 8000}


def estimate_data(items) -> dict:
    """تقدير الاستهلاك بالكيلوبايت قبل بدء الجلسة أو التحميل (البند ٧٣٧)."""
    total, unknown = 0.0, []
    for item in items or []:
        kind = str(item.get("kind") or "")
        count = int(item.get("count") or 1)
        unit = item.get("kb") or SIZE_HINTS.get(kind)
        if unit is None:
            unknown.append(kind or "غير محدد")
            unit = 50
        total += float(unit) * count
    mb = round(total / 1024, 2)
    level = "خفيف" if mb < 5 else "متوسط" if mb < 50 else "ثقيل"
    return {"kb": round(total, 1), "mb": mb, "level": level, "unknown": unknown,
            "verdict": f"الاستهلاك التقديري {mb:g} ميجا ({level})"}


# ---------------------------------------------------------------- ٧٣٨ تعارض التعديلات

def merge_offline(local: dict, remote: dict) -> dict:
    """تعديل أوفلاين وتحديث لاحق: مفيش تعديل بيضيع بصمت (البند ٧٣٨)."""
    keys = set(local) | set(remote)
    merged, conflicts = {}, []
    for key in keys:
        mine, theirs = local.get(key), remote.get(key)
        if mine == theirs:
            merged[key] = mine
        elif mine is None:
            merged[key] = theirs
        elif theirs is None:
            merged[key] = mine
        else:
            conflicts.append({"field": key, "local": mine, "remote": theirs})
    if conflicts:
        return {"ok": False, "merged": merged, "conflicts": conflicts,
                "verdict": f"{len(conflicts)} تعارض محتاج قرار: " +
                           "، ".join(c["field"] for c in conflicts)}
    return {"ok": True, "merged": merged, "conflicts": [],
            "verdict": "التعديلين اتدمجوا من غير تعارض"}


def resolve_conflict(conflict: dict, choice: str) -> dict:
    """القرار بيبقى صريح: نسختي، نسخة السحابة، أو دمج (البند ٧٣٨)."""
    field = conflict.get("field")
    if choice == "محلي":
        return {"field": field, "value": conflict.get("local"),
                "verdict": f"{field}: اتاخد التعديل المحلي"}
    if choice == "سحابة":
        return {"field": field, "value": conflict.get("remote"),
                "verdict": f"{field}: اتاخد تعديل السحابة"}
    if choice == "دمج":
        return {"field": field, "value": f"{conflict.get('local')} | {conflict.get('remote')}",
                "verdict": f"{field}: الاتنين محفوظين مدمجين"}
    return {"field": field, "value": None,
            "verdict": f"قرار غير معروف ({choice}) — التعارض لسه مفتوح"}


# ---------------------------------------------------------------- ٧٣٩ اختصار الردود

def trim_for_data_saver(text: str, max_chars: int = 240, max_sentences: int = 3) -> dict:
    """وضع توفير البيانات بيرجّع رد مركز، والاختصار بيتقال (البند ٧٣٩)."""
    body = str(text or "").strip()
    if not body:
        return {"text": "", "trimmed": False, "verdict": "مفيش نص"}
    sentences = [s.strip() for s in body.replace("؟", "؟.").split(".") if s.strip()]
    out = body
    trimmed = False
    if len(sentences) > max_sentences:
        out = ". ".join(sentences[:max_sentences]) + "."
        trimmed = True
    if len(out) > max_chars:
        out = out[: max_chars - 1].rstrip() + "…"
        trimmed = True
    return {"text": out, "trimmed": trimmed, "chars": len(out),
            "saved_chars": max(0, len(body) - len(out)),
            "verdict": (f"رد مختصر لوضع توفير البيانات ({len(body) - len(out)} حرف أقل)"
                        if trimmed else "الرد أصلاً قصير")}


# ---------------------------------------------------------------- ٧٦٣ الشبكة المتذبذبة

def flaky_sync(pending, online: bool, sent=None) -> dict:
    """الصف بيستنى الانقطاع وبيتبعت مرة واحدة عند الرجوع (البند ٧٦٣)."""
    queue = [dict(item) for item in pending or []]
    already = set(sent or [])
    for item in queue:
        item.setdefault("id", _sha(str(item.get("body") or item)))
    unique, dupes = [], []
    seen = set(already)
    for item in queue:
        if item["id"] in seen:
            dupes.append(item["id"])
            continue
        seen.add(item["id"])
        unique.append(item)
    if not online:
        return {"sent": [], "queued": [i["id"] for i in unique], "duplicates": dupes,
                "verdict": f"الشبكة مقطوعة — {len(unique)} عنصر في الصف، ومفيش فقد"}
    return {"sent": [i["id"] for i in unique], "queued": [], "duplicates": dupes,
            "verdict": f"اتزامن {len(unique)} عنصر عند رجوع الشبكة" +
                       (f" و{len(dupes)} مكرر اتجاهل" if dupes else "")}

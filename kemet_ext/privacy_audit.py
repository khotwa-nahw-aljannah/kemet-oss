"""الخصوصية وسلامة التدقيق: صلاحية روابط المشاركة، سجل موافقات قابل للتدقيق، محدد نطاق
الاطلاع، ملكية المرفقات، حارس نتائج البحث الشخصية، فصل سجلات التدقيق، صلاحية التصدير،
حدود الذاكرة المشتركة، مصدر المعلومة المشتركة، سلامة الدمج، محاكي استيلاء الهوية،
خريطة تبعيات الطالب، سلامة العلاقات، استقلال الكاش، مفاتيح الكاش، صلاحية الكاش العام،
فصل طوابير القنوات، وأولوية الرسائل.

بنود دفعة ١٠ chatgpt (high): ١٢٤٨–١٢٦٧.
"""
from __future__ import annotations

import re

SCOPE_FIELDS = {
    "المصحح": ("answers", "grades"),
    "الملخص": ("summary",),
    "الإحصاء": ("grades", "progress"),
    "الإشعار": ("name",),
}

PERSONAL_MARKERS = ("رقم الهاتف", "بريد", "اسم الطالب", "رقم الجلوس", "درجاته")

TRUSTED_SOURCES = ("المنهج", "بنك الأسئلة", "كتاب الوزارة", "ملزمة معتمدة")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def share_link_validity(link: dict, now: float) -> dict:
    """صلاحية رابط المشاركة: الانتهاء أو الإلغاء أو انتهاء الغرض (البند ١٢٤٨)."""
    if not link:
        return {"ok": False, "verdict": "مفيش رابط"}
    if link.get("revoked"):
        return {"ok": True, "valid": False, "verdict": "الرابط ملغي"}
    expires = link.get("expires_at")
    if expires is None:
        return {"ok": True, "valid": False,
                "verdict": "الرابط بلا وقت انتهاء — يتقفل لحد ما يتحدد"}
    if float(now) >= float(expires):
        return {"ok": True, "valid": False, "verdict": "الرابط انتهت صلاحيته"}
    if link.get("purpose_done"):
        return {"ok": True, "valid": False,
                "verdict": "الغرض من الرابط خلص — يتقفل حتى لو الوقت باقي"}
    return {"ok": True, "valid": True,
            "verdict": f"الرابط شغال لحد {float(expires):g}"}


def consent_log(events) -> dict:
    """سجل موافقات قابل للتدقيق (البند ١٢٤٩)."""
    rows = [e for e in (events or []) if str(e.get("item") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش موافقات مسجلة"}
    bad = [e for e in rows if not e.get("scope") or e.get("consent") is None]
    entries = [{"item": e["item"], "scope": e.get("scope", ""),
                "consent": bool(e.get("consent")), "at": e.get("at")} for e in rows]
    return {"ok": not bad, "entries": entries, "incomplete": bad,
            "verdict": (f"{len(entries)} موافقة مسجلة بنطاقها ووقتها" if not bad
                        else f"{len(bad)} سطر ناقص النطاق أو الموافقة")}


def verify_consent(log, item: str, scope: str) -> dict:
    """إثبات إن الطالب وافق على مشاركة عنصر بنطاق معين (البند ١٢٤٩)."""
    for e in log or []:
        if _norm(e.get("item", "")) == _norm(item) and _norm(e.get("scope", "")) == _norm(scope):
            if e.get("consent"):
                return {"ok": True, "at": e.get("at"),
                        "verdict": f"موافقة موثقة على {item} بنطاق {scope}"}
            return {"ok": False, "verdict": f"الطالب رفض مشاركة {item} بنطاق {scope}"}
    return {"ok": False, "verdict": f"مفيش موافقة مسجلة على {item} بنطاق {scope} — ممنوع المشاركة"}


def scope_limiter(component: str, requested_fields) -> dict:
    """محدد نطاق الاطلاع للمكونات الداخلية (البند ١٢٥٠)."""
    allowed = SCOPE_FIELDS.get(str(component or "").strip())
    fields = [str(f) for f in (requested_fields or [])]
    if allowed is None:
        return {"ok": False, "verdict": f"مكوّن غير معروف: {component or 'فاضي'}"}
    extra = [f for f in fields if f not in allowed]
    if extra:
        return {"ok": False, "allowed": list(allowed), "extra": extra,
                "verdict": "المكوّن طلب حقول أكبر من نطاقه: " + "، ".join(extra)}
    return {"ok": True, "fields": fields, "allowed": list(allowed),
            "verdict": f"{component} بيشوف {len(fields)} حقل بس من نطاقه"}


def attachment_ownership(attachment: dict, requester: str) -> dict:
    """مراجع ملكية المرفقات (البند ١٢٥١)."""
    owner = str((attachment or {}).get("owner") or "").strip()
    if not owner:
        return {"ok": False, "verdict": "المرفق مش موسوم بمالك — ممنوع الوصول"}
    if _norm(owner) != _norm(str(requester or "")):
        return {"ok": False, "blocked": True, "owner": owner,
                "verdict": f"المرفق بتاع {owner} والطالب الحالي {requester}"}
    return {"ok": True, "verdict": "المرفق مملوك للطالب اللي بيطلبه"}


def personal_search_guard(results, requester: str) -> dict:
    """حارس نتائج البحث الشخصية (البند ١٢٥٢)."""
    rows = list(results or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش نتائج"}
    foreign = [r for r in rows if str(r.get("owner")) != str(requester)]
    return {"ok": not foreign, "foreign": foreign,
            "verdict": ("كل نتائج البحث بتاعة الطالب" if not foreign
                        else f"{len(foreign)} نتيجة بتاعة طالب تاني — تتشال")}


def audit_separation(logs) -> dict:
    """فصل سجلات التدقيق بين الطلاب (البند ١٢٥٣)."""
    rows = list(logs or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش سجلات"}
    unowned = [l for l in rows if not str(l.get("owner") or "").strip()]
    by_owner = {}
    for l in rows:
        if l.get("owner"):
            by_owner.setdefault(str(l["owner"]), 0)
            by_owner[str(l["owner"])] += 1
    return {"ok": not unowned, "unowned": unowned, "by_owner": by_owner,
            "verdict": (f"{len(by_owner)} سجل منفصل لكل طالب" if not unowned
                        else f"{len(unowned)} حدث بلا مالك — ممنوع الخلط")}


def export_validity(request: dict, records) -> dict:
    """مراجع صلاحية التصدير (البند ١٢٥٤)."""
    owner = str((request or {}).get("owner") or "").strip()
    if not owner:
        return {"ok": False, "verdict": "طلب التصدير بلا صاحب"}
    rows = list(records or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش سجلات للتصدير"}
    foreign = [r for r in rows if _norm(r.get("owner", "")) != _norm(owner)]
    if foreign:
        return {"ok": False, "blocked": True, "foreign": len(foreign),
                "verdict": f"التصدير فيه {len(foreign)} سجل مش بتاع صاحب الطلب — مرفوض"}
    return {"ok": True, "count": len(rows), "verdict": f"التصدير فيه {len(rows)} سجل كلهم بتاع {owner}"}


def shared_memory_bounds(entry: dict) -> dict:
    """فاحص حدود الذاكرة المشتركة: ممنوع معلومات فردية (البند ١٢٥٥)."""
    body = str((entry or {}).get("text") or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    hits = [m for m in PERSONAL_MARKERS if _norm(m) in _norm(body)]
    if (entry or {}).get("personal"):
        hits.append("موسوم كشخصي")
    if hits:
        return {"ok": False, "blocked": True, "hits": hits,
                "verdict": "ممنوع دخول الذاكرة المشتركة: " + "، ".join(hits)}
    return {"ok": True, "verdict": "المحتوى عام — ينفع في الذاكرة المشتركة"}


def shared_info_source(entry: dict) -> dict:
    """مراجع مصدر المعلومة المشتركة (البند ١٢٥٦)."""
    src = str((entry or {}).get("source") or "").strip()
    if not src:
        return {"ok": False, "blocked": True, "verdict": "بلا مصدر — ممنوع الانتشار للجميع"}
    if _norm(src) not in {_norm(s) for s in TRUSTED_SOURCES}:
        return {"ok": False, "blocked": True, "source": src,
                "verdict": f"مصدر غير موثوق ({src}) — ما تنتقلش للجميع"}
    return {"ok": True, "source": src, "verdict": f"المصدر موثوق: {src}"}


def merge_safety(a: dict, b: dict) -> dict:
    """سلامة الدمج: منع دمج حسابين ببيانات شخصية مختلفة (البند ١٢٥٨)."""
    if not a or not b:
        return {"ok": False, "verdict": "محتاج حسابين"}
    conflicts = []
    for field, label in (("name", "الاسم"), ("phone", "رقم الهاتف"), ("school", "المدرسة")):
        va, vb = a.get(field), b.get(field)
        if va and vb and _norm(va) != _norm(vb):
            conflicts.append(label)
    if conflicts:
        return {"ok": False, "blocked": True, "conflicts": conflicts,
                "verdict": "الدمج موقوف — بيانات مختلفة في: " + "، ".join(conflicts)}
    return {"ok": True, "verdict": "البيانات متوافقة — الدمج ممكن بعد تأكيد الطالب"}


def takeover_simulation(attempt: dict) -> dict:
    """محاكي استيلاء الهوية على إجراء ربط الحساب (البند ١٢٥٩)."""
    if not attempt:
        return {"ok": False, "verdict": "مفيش محاولة للاختبار"}
    signals = []
    if not attempt.get("known_channel"):
        signals.append("قناة غير معروفة")
    if int(attempt.get("evidence_count", 0)) < 2:
        signals.append("أدلة أقل من دليلين")
    if attempt.get("urgent_pressure"):
        signals.append("ضغط بالاستعجال")
    if signals:
        return {"ok": True, "blocked": True, "signals": signals,
                "verdict": "المحاولة مرفوضة: " + "، ".join(signals)}
    return {"ok": True, "blocked": False,
            "verdict": "المحاولة تستاهل مراجعة بشرية — مفيش رفض تلقائي"}


def dependency_map(student_id: str, tables) -> dict:
    """خريطة تبعيات الطالب: كل البيانات المرتبطة بالحساب (البند ١٢٦٠)."""
    sid = str(student_id or "").strip()
    if not sid:
        return {"ok": False, "verdict": "مفيش هوية"}
    rows = [t for t in (tables or []) if t.get("table")]
    if not rows:
        return {"ok": False, "verdict": "مفيش جداول محددة"}
    counts = {str(t["table"]): int(t.get("rows_for_student", 0)) for t in rows}
    empty = [k for k, v in counts.items() if v == 0]
    return {"ok": True, "student_id": sid, "counts": counts, "empty": empty,
            "verdict": f"{len(counts)} جدول مرتبط بالحساب، و{len(empty)} جدول فاضي"}


def relation_integrity(relations, records) -> dict:
    """سلامة العلاقات: مفيش إشارة لسجل غير موجود (البند ١٢٦١)."""
    known = {str(r.get("id")) for r in (records or [])}
    rows = list(relations or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش علاقات للفحص"}
    dangling = [r for r in rows if str(r.get("target")) not in known]
    return {"ok": not dangling, "dangling": dangling,
            "verdict": (f"{len(dangling)} علاقة بتشير لسجل مش موجود" if dangling
                        else "كل العلاقات بتشير لسجلات موجودة")}


def cache_independence(cached: dict, requester: str) -> dict:
    """اختبار استقلال الكاش: النتيجة المخزنة لصاحبها بس (البند ١٢٦٢)."""
    owner = str((cached or {}).get("owner") or "").strip()
    if not owner:
        return {"ok": False, "verdict": "نتيجة مخزنة بلا مالك — ممنوع الاستخدام"}
    if _norm(owner) != _norm(str(requester or "")):
        return {"ok": False, "blocked": True, "owner": owner,
                "verdict": f"النتيجة المخزنة بتاعة {owner} — ما تترجعش لـ{requester}"}
    return {"ok": True, "verdict": "النتيجة المخزنة بتاعة الطالب نفسه"}


def cache_key_guard(key: str, student_id: str) -> dict:
    """فاحص مفاتيح الكاش: لازم هوية الطالب جوه المفتاح (البند ١٢٦٣)."""
    key = str(key or "")
    sid = str(student_id or "").strip()
    if not key or not sid:
        return {"ok": False, "verdict": "محتاج المفتاح وهوية الطالب"}
    if _norm(sid) not in _norm(key):
        return {"ok": False, "suggested": f"{key}|owner={sid}",
                "verdict": "المفتاح من غير هوية الطالب — ممكن يرجّع نتيجة حد تاني"}
    return {"ok": True, "verdict": "المفتاح فيه هوية الطالب"}


def public_cache_validity(entry: dict) -> dict:
    """مراجع صلاحية الكاش العام: ممنوع نتيجة شخصية كعامة (البند ١٢٦٤)."""
    if not entry:
        return {"ok": False, "verdict": "مفيش مدخل"}
    if entry.get("personal"):
        return {"ok": False, "blocked": True,
                "verdict": "نتيجة شخصية ما تتخزنش كعامة — تخزن بمفتاح صاحبها"}
    if entry.get("owner"):
        return {"ok": False, "blocked": True,
                "verdict": "مدخل ليه مالك ما ينفعش يكون في الكاش العام"}
    return {"ok": True, "verdict": "المدخل عام فعلاً — ينفع في الكاش العام"}


def channel_queue_separation(queues) -> dict:
    """فاصل طوابير القنوات: ضغط قناة ما يعطّلش التانية (البند ١٢٦٥)."""
    rows = {str(k): int(v) for k, v in (queues or {}).items()}
    if not rows:
        return {"ok": False, "verdict": "مفيش طوابير"}
    overloaded = {k: v for k, v in rows.items() if v > 100}
    independent = len(rows) > 1
    return {"ok": independent, "queues": rows, "overloaded": overloaded,
            "verdict": (f"{len(rows)} طابور مستقل — ضغط {list(overloaded) or 'مفيش'} ما بيأثرش على التاني"
                        if independent else "طابور واحد بس — مفيش فصل بين القنوات")}


def message_priority(messages) -> dict:
    """أولوية الرسائل: العاجل قبل الأعمال الخلفية (البند ١٢٦٧)."""
    rows = list(messages or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش رسائل"}
    urgent = [m for m in rows if m.get("urgent")]
    normal = [m for m in rows if not m.get("urgent") and str(m.get("kind", "")) == "رسالة"]
    background = [m for m in rows if not m.get("urgent") and str(m.get("kind", "")) != "رسالة"]
    return {"ok": True, "order": urgent + normal + background,
            "urgent_count": len(urgent), "background_count": len(background),
            "verdict": (f"{len(urgent)} رسالة عاجلة الأول، و{len(background)} عمل خلفي آخر النهار")
                       }

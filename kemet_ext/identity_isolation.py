"""هوية الطالب وعزل البيانات: هوية مستمرة عبر تغيير الرقم، كشف الحسابات المزدوجة،
عزل المعاملات المتزامنة، قفل السجل المتعارض برقم إصدار، استعادة الحساب بأدلة
متعددة، محو البيانات المتسلسل، موازنة الموارد والحصص، عدالة الطوابير، كشف الاستحواذ،
عزل فشل الحساب، موازنة المرفقات، فصل المعرفة العامة عن بيانات الطلاب، اختبار تسرب
السياق، استقلال الذاكرة، وبوابة مشاركة المحتوى.

بنود دفعة ١٠ chatgpt (high): ١٢٠١–١٢٢٢.
"""
from __future__ import annotations

import hashlib
import re

EVIDENCE_WEIGHTS = {"رقم الهاتف": 0.4, "كود على القناة": 0.3, "سؤال أمان": 0.2,
                    "آخر درس": 0.1}

PROTECTION_HOURS = 24

RELATED_TABLES = ("answers", "progress", "memories", "uploads", "sessions", "receipts")

CACHE_SURFACES = ("cache", "temp_files", "backups", "search_index")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def stable_identity(existing_id: str = "", channels=None, phone_change: str = "") -> dict:
    """معرف داخلي ثابت وربط القنوات وتوثيق تغيير الرقم (البند ١٢٠١)."""
    channels = [str(c) for c in (channels or []) if str(c).strip()]
    if not channels:
        return {"ok": False, "verdict": "مفيش قناة تتربط بالمعرف"}
    sid = existing_id or "stu-" + hashlib.sha256(
        "|".join(sorted(channels)).encode("utf-8")).hexdigest()[:10]
    log = []
    if phone_change:
        log.append({"event": "phone_change", "to": str(phone_change)})
    return {"ok": True, "student_id": sid, "channels": channels, "log": log,
            "verdict": (f"المعرف الثابت {sid} مربوط بـ{len(channels)} قناة"
                        + (" — تغيير الرقم متوثق" if phone_change else ""))}


def duplicate_detector(accounts, threshold: float = 0.6) -> dict:
    """كشف الحسابات المزدوجة وإظهار احتمالية التكرار قبل أي دمج (البند ١٢٠٢)."""
    rows = list(accounts or [])
    if len(rows) < 2:
        return {"ok": False, "verdict": "محتاج حسابين على الأقل للمقارنة"}
    pairs = []
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            a, b = rows[i], rows[j]
            score, signals = 0.0, []
            if a.get("phone") and a.get("phone") == b.get("phone"):
                score += 0.5
                signals.append("نفس رقم الهاتف")
            if a.get("name") and _norm(a["name"]) == _norm(b.get("name", "")):
                score += 0.2
                signals.append("نفس الاسم")
            if a.get("school") and _norm(a["school"]) == _norm(b.get("school", "")):
                score += 0.1
                signals.append("نفس المدرسة")
            if set(a.get("channels") or []) & set(b.get("channels") or []):
                score += 0.2
                signals.append("قناة مشتركة")
            pairs.append({"a": a.get("id"), "b": b.get("id"),
                          "score": round(min(score, 1.0), 2), "signals": signals})
    likely = [p for p in pairs if p["score"] >= float(threshold)]
    return {"ok": True, "pairs": pairs, "likely": likely,
            "requires_confirmation": True,
            "verdict": (f"{len(likely)} زوج محتمل إنه نفس الطالب — محتاج تأكيد قبل أي دمج"
                        if likely else "مفيش تشابه كافي لدمج حسابات")}


def transaction_guard(record: dict, actor_id: str) -> dict:
    """عزل المعاملة: نطاقها وقيد الملكية (البند ١٢٠٤)."""
    if not record:
        return {"ok": False, "verdict": "مفيش سجل للمعاملة"}
    owner = str(record.get("owner_id") or "")
    if not owner:
        return {"ok": False, "verdict": "السجل مالوش مالك — ممنوع الكتابة"}
    if str(actor_id or "") != owner:
        return {"ok": False, "scope": "مرفوض",
                "verdict": f"الطالب {actor_id or 'بدون هوية'} مش مالك السجل — العملية مرفوضة"}
    return {"ok": True, "scope": owner, "record_id": record.get("id"),
            "verdict": f"المعاملة محصورة في سجلات {owner}"}


def versioned_write(record: dict, expected_version: int, new_value) -> dict:
    """قفل السجل المتعارض: رفض الكتابة على إصدار قديم (البند ١٢٠٥)."""
    if not record:
        return {"ok": False, "verdict": "مفيش سجل"}
    current = record.get("version")
    if current is None:
        return {"ok": False, "verdict": "السجل مالوش رقم إصدار — مش هكتب عليه"}
    if int(expected_version) != int(current):
        return {"ok": False, "stale": True, "current_version": int(current),
                "action": "re-read",
                "verdict": (f"الإصدار اللي معاك {int(expected_version)} والحديث {int(current)} — "
                            f"اقرأ السجل من جديد قبل الكتابة")}
    return {"ok": True, "stale": False, "next_version": int(current) + 1, "value": new_value,
            "verdict": f"الكتابة مسموحة — السجل هيتحول للإصدار {int(current) + 1}"}


def recovery_assess(evidence) -> dict:
    """استعادة الحساب بأدلة متعددة وفترة حماية (البند ١٢٠٦)."""
    rows = [e for e in (evidence or []) if str(e.get("kind") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش أدلة تحقق"}
    score = 0.0
    used = []
    for e in rows:
        kind = str(e["kind"]).strip()
        weight = EVIDENCE_WEIGHTS.get(kind)
        if weight is None:
            continue
        if e.get("passed"):
            score += weight
            used.append(kind)
    score = round(min(score, 1.0), 2)
    if score < 0.6:
        return {"ok": False, "score": score, "used": used,
                "verdict": f"الأدلة مش كفاية ({score:.0%}) — ممنوع تغيير بيانات الحساب"}
    return {"ok": True, "score": score, "used": used, "protection_hours": PROTECTION_HOURS,
            "verdict": (f"أدلة كافية ({score:.0%}) — تغيير محمي لمدة {PROTECTION_HOURS} ساعة "
                        f"مع إمكانية التراجع")}


def erasure_plan(student_id: str, present_tables=None) -> dict:
    """محو البيانات المتسلسل والتحقق من الكاش والنسخ المؤقتة (البند ١٢٠٧)."""
    if not str(student_id or "").strip():
        return {"ok": False, "verdict": "مفيش هوية للحذف"}
    present = set(present_tables or RELATED_TABLES)
    steps = [{"table": t, "action": "delete_where_owner"} for t in RELATED_TABLES if t in present]
    surfaces = [{"surface": s, "action": "purge"} for s in CACHE_SURFACES]
    missing = [t for t in RELATED_TABLES if t not in present]
    return {"ok": True, "steps": steps, "surfaces": surfaces, "missing_tables": missing,
            "rule": "الحذف مش مكتمل غير لما الكاش والملفات المؤقتة والنسخ الاحتياطية تتمسح كمان",
            "verdict": f"{len(steps)} جدول تابع + {len(surfaces)} سطح كاش للمحو"}


def verify_erasure(audit) -> dict:
    """التحقق من عدم بقاء أي أثر للطالب بعد الحذف (البند ١٢٠٧)."""
    hits = [a for a in (audit or []) if int(a.get("rows_found", 0)) > 0]
    if hits:
        return {"ok": False, "hits": hits,
                "verdict": "لسه في أثر: " + "، ".join(str(h.get("where")) for h in hits)}
    return {"ok": True, "hits": [], "verdict": "مفيش أي أثر متبقي للطالب في الجداول والكاش"}


def resource_balance(usage, cap_share: float = 0.4) -> dict:
    """موازنة الموارد: حصة كل طالب من الحمل الكلي (البند ١٢١٠)."""
    rows = [u for u in (usage or []) if str(u.get("id") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش قياسات استهلاك"}
    total = sum(float(u.get("units", 0)) for u in rows) or 1.0
    table = [{"id": u["id"], "share": round(float(u.get("units", 0)) / total, 3)} for u in rows]
    fair = 1.0 / len(rows)
    cap = min(1.0, max(float(cap_share), fair * 1.5))
    hogs = [t for t in table if t["share"] > cap]
    return {"ok": True, "table": table, "hogs": hogs, "cap_share": round(cap, 3),
            "fair_share": round(fair, 3),
            "verdict": (f"{len(hogs)} حساب واخد أكتر من {cap:.0%} من الحمل — يتقيّد"
                        if hogs else "التوزيع عادل — مفيش حساب مستحوذ")}


def adaptive_quota(request_kind: str, declared_max: int = 100) -> dict:
    """حصة استخدام تكيفية حسب تكلفة الطلب (البند ١٢١١)."""
    kind = str(request_kind or "").strip()
    costs = {"سؤال": 1, "مراجعة": 3, "حزمة": 10, "ملف": 15, "تصحيح دفعة": 20}
    cost = costs.get(kind)
    if cost is None:
        return {"ok": False, "verdict": f"نوع الطلب «{kind}» مش مصنّف في جدول التكلفة"}
    quota = max(1, int(declared_max) // cost)
    return {"ok": True, "kind": kind, "cost": cost, "quota": quota,
            "declared_max": int(declared_max),
            "verdict": f"{kind} بيكلّف {cost} وحدة — الحصة {quota} طلب في الحد المعلن"}


def fair_queue(queues) -> dict:
    """عدالة الطوابير: دور مستقل لكل فئة وتدوير بين الطلاب (البند ١٢١٢)."""
    rows = {str(k): list(v or []) for k, v in (queues or {}).items()}
    if not rows:
        return {"ok": False, "verdict": "مفيش طوابير"}
    order, i = [], 0
    while any(len(v) > i for v in rows.values()):
        for name in sorted(rows):
            if len(rows[name]) > i:
                order.append({"class": name, "request": rows[name][i]})
        i += 1
    return {"ok": True, "order": order,
            "rule": "كل فئة ليها دورها، فطلب صغير ما يستناش ورا طلب ثقيل",
            "verdict": "تدوير بين " + "، ".join(sorted(rows))}


def burst_detect(rates, limit_per_min: int = 20) -> dict:
    """كشف الاستحواذ على المعالجة والتهدئة التدريجية (البند ١٢١٣)."""
    rows = [float(r) for r in (rates or [])]
    if not rows:
        return {"ok": False, "verdict": "مفيش معدلات طلبات"}
    peak = max(rows)
    avg = round(sum(rows) / len(rows), 2)
    if peak <= float(limit_per_min):
        return {"ok": True, "burst": False, "peak": peak, "avg": avg,
                "verdict": f"أعلى معدل {peak:g} طلب/دقيقة — في الحدود"}
    steps = [{"stage": 1, "action": "تأخير ثانية لكل طلب"},
             {"stage": 2, "action": "تأخير تصاعدي لو استمر التجاوز"},
             {"stage": 3, "action": "إيقاف مؤقت وإشعار الطالب"}]
    return {"ok": True, "burst": True, "peak": peak, "avg": avg, "throttle": steps,
            "verdict": f"معدل {peak:g} طلب/دقيقة فوق الحد {float(limit_per_min):g} — تهدئة تدريجية"}


def fault_isolation(failures, scope: str = "") -> dict:
    """عزل فشل حساب واحد عن باقي الطلبات (البند ١٢١٤)."""
    rows = [f for f in (failures or []) if str(f.get("owner") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش طلبات فاشلة"}
    failed_owners = {str(f["owner"]) for f in rows}
    affected = str(scope) in failed_owners if scope else False
    if affected:
        return {"ok": True, "contained": True, "affected": True, "owner": scope,
                "verdict": f"الفشل محصور في {scope} — باقي الطلبات مكملة عادي"}
    return {"ok": True, "contained": True, "affected": False,
            "failed_owners": sorted(failed_owners),
            "verdict": "الفشل محصور في أصحابه — باقي الطلبات مكملة"}


def attachment_balance(files, limit_mb: float = 5.0) -> dict:
    """موازنة المرفقات: حدود المعالجة وتقسيم الملف الكبير (البند ١٢١٦)."""
    rows = [f for f in (files or []) if f.get("name") is not None]
    if not rows:
        return {"ok": False, "verdict": "مفيش مرفقات"}
    big = [f for f in rows if float(f.get("mb", 0)) > float(limit_mb)]
    small = [f for f in rows if float(f.get("mb", 0)) <= float(limit_mb)]
    jobs = [{"name": f["name"], "parts": max(2, int(float(f["mb"]) / float(limit_mb)) + 1)}
            for f in big]
    return {"ok": True, "now": small, "split": jobs, "limit_mb": float(limit_mb),
            "verdict": (f"{len(small)} ملف بيتعالج فورًا، و{len(big)} ملف كبير اتقسم لمهام منفصلة"
                        if big else "كل المرفقات في الحد — مفيش تعطيل للطابور")}


def public_vs_private(stores) -> dict:
    """فصل المعرفة العامة عن بيانات الطلاب (البند ١٢١٨)."""
    rows = list(stores or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش مخازن محددة"}
    bad = [s for s in rows if str(s.get("kind")) not in ("public_knowledge", "student_data")]
    if bad:
        return {"ok": False, "verdict": "مخزن بنوع غير معروف: " + "، ".join(str(b.get("name")) for b in bad)}
    mixed = [s for s in rows if s.get("mixed")]
    rules = {"public_knowledge": {"read": "الكل", "write": "مشرف بس"},
             "student_data": {"read": "المالك بس", "write": "المالك بس"}}
    return {"ok": not mixed, "mixed": mixed, "rules": rules,
            "verdict": ("كل مخزن منفصل بقواعده" if not mixed
                        else "مخازن مخلوطة: " + "، ".join(str(m.get("name")) for m in mixed))}


def cross_context_check(answers, planted) -> dict:
    """اختبار تسرب السياق المتقاطع بعلامات مزروعة لكل هوية (البند ١٢١٩)."""
    planted = {str(k): str(v) for k, v in (planted or {}).items()}
    if not planted:
        return {"ok": False, "verdict": "مفيش علامات مزروعة — مفيش اختبار"}
    leaks = []
    for a in answers or []:
        owner = str(a.get("owner"))
        text = str(a.get("text", ""))
        for other, marker in planted.items():
            if other != owner and marker and marker in text:
                leaks.append({"owner": owner, "leaked_from": other, "marker": marker})
    return {"ok": not leaks, "leaks": leaks,
            "verdict": ("مفيش تسرب — كل إجابة فيها بيانات صاحبها بس" if not leaks
                        else f"{len(leaks)} تسرب سياق بين طلاب")}


def memory_independence(results, requester: str) -> dict:
    """استقلال الذاكرة: كل نتيجة مملوكة للطالب الطالب (البند ١٢٢٠)."""
    rows = list(results or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش نتائج ذاكرة"}
    foreign = [r for r in rows if str(r.get("owner")) != str(requester)]
    return {"ok": not foreign, "foreign": foreign,
            "verdict": ("كل الذكريات المسترجعة مملوكة للطالب الحالي" if not foreign
                        else f"{len(foreign)} ذكرى مش مملوكة للحساب الحالي")}


def share_gate(item: dict, scope: str, consent) -> dict:
    """بوابة مشاركة المحتوى بموافقة صريحة مسجلة (البند ١٢٢٢)."""
    if not item or not str(item.get("id") or "").strip():
        return {"ok": False, "verdict": "مفيش عنصر محدد للمشاركة"}
    if str(scope or "") not in ("شخص واحد", "مجموعة", "رابط"):
        return {"ok": False, "verdict": "نطاق المشاركة لازم يتحدد: شخص واحد / مجموعة / رابط"}
    if not consent:
        return {"ok": False, "needs_consent": True, "scope": scope,
                "verdict": f"محتاج موافقة صريحة على مشاركة «{item.get('id')}» بنطاق {scope}"}
    return {"ok": True, "shared": True, "scope": scope,
            "record": {"item": item.get("id"), "scope": scope, "consent": True},
            "verdict": f"المشاركة تمت بموافقة مسجلة — النطاق {scope}"}

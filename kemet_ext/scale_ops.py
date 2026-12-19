"""تشغيل الخدمة على مقياس أكبر: تكلفة كل حساب، محاكاة هويات متزامنة، كشف التدهور
الجماعي، اختبار ترحيل البيانات، تعطيل ميزة انتقائي، اختبار استعادة الهويات، تضارب
ملكية السجل، بصمة الملكية، تبديل القنوات، حارس ربط القناة، إشعار تغيير الهوية،
صلاحية الجلسات، وكشف الجلسة المنقولة.

بنود دفعة ١٠ chatgpt (high): ١٢٣٣–١٢٤٧.
"""
from __future__ import annotations

import hashlib
import re

UNIT_PRICES = {"سؤال": 0.002, "مراجعة": 0.006, "حزمة": 0.02, "ملف": 0.03, "تصحيح دفعة": 0.04}


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def student_cost(usage, prices=None) -> dict:
    """تكلفة تشغيل كل حساب (البند ١٢٣٣)."""
    table = dict(UNIT_PRICES)
    if prices:
        table.update({str(k): float(v) for k, v in prices.items()})
    rows = [u for u in (usage or []) if str(u.get("id") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش استهلاك مسجل"}
    out = []
    for u in rows:
        cost, unknown = 0.0, []
        for kind, count in (u.get("counts") or {}).items():
            price = table.get(str(kind))
            if price is None:
                unknown.append(str(kind))
                continue
            cost += price * int(count)
        out.append({"id": u["id"], "cost": round(cost, 4), "unknown": unknown})
    out.sort(key=lambda r: (-r["cost"], r["id"]))
    total = round(sum(r["cost"] for r in out), 4)
    return {"ok": True, "per_student": out, "total": total,
            "verdict": (f"إجمالي {total:g} وحدة تكلفة — أغلى حساب: {out[0]['id']} "
                        f"({out[0]['cost']:g})")}


def load_simulation(identities: int, requests_per_identity: int = 5,
                    capacity: int = 20) -> dict:
    """محاكاة عدة هويات متزامنة وكشف تداخل الطلبات (البند ١٢٣٤)."""
    identities = int(identities)
    if identities <= 0:
        return {"ok": False, "verdict": "عدد الهويات لازم يكون أكبر من صفر"}
    total = identities * int(requests_per_identity)
    if int(capacity) <= 0:
        return {"ok": False, "verdict": "السعة لازم تكون أكبر من صفر"}
    owners = []
    for i in range(identities):
        for r in range(int(requests_per_identity)):
            owners.append({"owner": f"stu-{i + 1}", "request": r + 1})
    cap = int(capacity)
    waves = (total + cap - 1) // cap
    schedule = [owners[w * cap:(w + 1) * cap] for w in range(waves)]
    flat = [r for w in schedule for r in w]
    keys = [(r["owner"], r["request"]) for r in flat]
    duplicates = sorted({k for k in keys if keys.count(k) > 1})
    missing = [k for k in {(o["owner"], o["request"]) for o in owners} if k not in set(keys)]
    per_wave = [len(w) for w in schedule]
    return {"ok": not duplicates and not missing, "total_requests": total, "waves": waves,
            "per_wave": per_wave, "duplicates": duplicates, "missing": missing,
            "verdict": (f"{total} طلب من {identities} هوية في {waves} موجة — كل طلب مرة واحدة "
                        f"وصاحبه معاه" if not duplicates and not missing
                        else "جدول المحاكاة فيه تكرار أو فقد")}


def degradation_detect(metrics, latency_limit: float = 3.0, error_limit: float = 0.05) -> dict:
    """كشف التدهور الجماعي اللي بيصيب عدة طلاب (البند ١٢٣٥)."""
    rows = list(metrics or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش قياسات"}
    affected = [m for m in rows
                if float(m.get("latency_s", 0)) > float(latency_limit)
                or float(m.get("error_rate", 0)) > float(error_limit)]
    students = {str(m.get("student")) for m in affected}
    group = len(students) >= 3
    return {"ok": True, "affected": affected, "affected_students": len(students),
            "group_wide": group,
            "verdict": (f"تدهور جماعي على {len(students)} طالب — مش مشكلة حساب واحد"
                        if group else
                        f"{len(students)} طالب متأثر — متابعة فردية كفاية")}


def migration_check(before, after, identities) -> dict:
    """اختبار ترحيل البيانات: مفيش فقد ولا خلط بين الهويات (البند ١٢٣٦)."""
    ids = [str(i) for i in (identities or [])]
    if not ids:
        return {"ok": False, "verdict": "مفيش هويات للاختبار"}
    b = {str(r.get("owner")): r.get("value") for r in (before or [])}
    a = {str(r.get("owner")): r.get("value") for r in (after or [])}
    lost = [i for i in ids if i in b and i not in a]
    mixed = [i for i in ids if i in b and i in a and b[i] != a[i]]
    missing = [i for i in ids if i not in b]
    return {"ok": not lost and not mixed, "lost": lost, "mixed": mixed, "missing_before": missing,
            "verdict": ("الترحيل سليم — كل هوية رجعت لصاحبها" if not lost and not mixed
                        else f"مشكلة ترحيل: {len(lost)} مفقود و{len(mixed)} مخلوط")}


def feature_switch(features, broken) -> dict:
    """تعطيل الميزة المعطلة بس والباقي يشتغل (البند ١٢٣٨)."""
    rows = {str(k): bool(v) for k, v in (features or {}).items()}
    if not rows:
        return {"ok": False, "verdict": "مفيش ميزات مسجلة"}
    broken = [str(b) for b in (broken or [])]
    unknown = [b for b in broken if b not in rows]
    if unknown:
        return {"ok": False, "verdict": "ميزة غير معروفة: " + "، ".join(unknown)}
    after = dict(rows)
    for b in broken:
        after[b] = False
    still_on = [k for k, v in after.items() if v]
    return {"ok": True, "disabled": broken, "still_on": still_on,
            "verdict": (f"اتعطّلت {len(broken)} ميزة، و{len(still_on)} ميزة شغالة عادي"
                        if broken else "مفيش ميزة معطلة")}


def restore_check(restored, expected) -> dict:
    """اختبار استعادة الهويات: كل بيانات ترجع لصاحبها (البند ١٢٣٩)."""
    exp = {str(r.get("owner")): r.get("value") for r in (expected or [])}
    got = {}
    for r in restored or []:
        got.setdefault(str(r.get("owner")), []).append(r.get("value"))
    if not exp:
        return {"ok": False, "verdict": "مفيش بيانات متوقعة للمقارنة"}
    wrong = []
    for owner, vals in got.items():
        if owner not in exp:
            wrong.append({"owner": owner, "reason": "حساب مش في القائمة"})
            continue
        if exp[owner] not in vals:
            wrong.append({"owner": owner, "reason": "قيمة مش بتاعته"})
    missing = [o for o in exp if o not in got]
    return {"ok": not wrong and not missing, "wrong": wrong, "missing": missing,
            "verdict": ("كل هوية استعادت بياناتها" if not wrong and not missing
                        else f"{len(wrong)} استعادة خاطئة و{len(missing)} ناقصة")}


def ownership_conflict(records) -> dict:
    """كشف سجل مرتبط بأكثر من طالب (البند ١٢٤٠)."""
    owners = {}
    for r in records or []:
        rid = str(r.get("record_id"))
        owners.setdefault(rid, set()).add(str(r.get("owner")))
    conflicts = [{"record_id": k, "owners": sorted(v)} for k, v in owners.items() if len(v) > 1]
    if not owners:
        return {"ok": False, "verdict": "مفيش سجلات"}
    return {"ok": not conflicts, "conflicts": conflicts,
            "verdict": (f"{len(conflicts)} سجل بأكتر من مالك — يتوقف ويتصلّح" if conflicts
                        else "كل سجل ليه مالك واحد")}


def ownership_fingerprint(record) -> dict:
    """بصمة ملكية السجل لإثبات صاحبه بعد النقل (البند ١٢٤١)."""
    owner = str((record or {}).get("owner") or "").strip()
    rid = str((record or {}).get("record_id") or "").strip()
    if not owner or not rid:
        return {"ok": False, "verdict": "محتاج رقم السجل ومالكه"}
    digest = hashlib.sha256((rid + "|" + owner).encode("utf-8")).hexdigest()[:16]
    return {"ok": True, "record_id": rid, "owner": owner, "fingerprint": digest,
            "verdict": f"بصمة الملكية {digest} — تثبت صاحب السجل بعد أي نقل"}


def verify_fingerprint(record, fingerprint: str) -> dict:
    """التحقق من بصمة الملكية (البند ١٢٤١)."""
    made = ownership_fingerprint(record)
    if not made["ok"]:
        return {"ok": False, "verdict": made["verdict"]}
    if str(fingerprint) != made["fingerprint"]:
        return {"ok": False, "verdict": "البصمة مش مطابقة — السجل مش لصاحبه أو اتغيّر"}
    return {"ok": True, "verdict": "البصمة مطابقة — الملكية مؤكدة"}


def channel_switch(student: dict, target_channel: str) -> dict:
    """تبديل القناة مع الحفاظ على نفس الهوية (البند ١٢٤٢)."""
    sid = str((student or {}).get("student_id") or "").strip()
    channels = [str(c) for c in ((student or {}).get("channels") or [])]
    if not sid:
        return {"ok": False, "verdict": "مفيش هوية للطالب"}
    if str(target_channel or "").strip() not in channels:
        return {"ok": False, "verdict": f"القناة {target_channel} مش مربوطة بالهوية {sid}"}
    return {"ok": True, "student_id": sid, "channel": target_channel,
            "verdict": f"الهوية {sid} واحدة على {target_channel} — نفس البيانات"}


def link_channel_guard(channel: str, owner_id: str, existing) -> dict:
    """حارس ربط القناة: منع ربط قناة بهوية تانية (البند ١٢٤٣)."""
    channel = str(channel or "").strip()
    owner_id = str(owner_id or "").strip()
    if not channel or not owner_id:
        return {"ok": False, "verdict": "محتاج القناة والهوية"}
    holder = str((existing or {}).get(channel) or "").strip()
    if holder and _norm(holder) != _norm(owner_id):
        return {"ok": False, "blocked": True, "held_by": holder,
                "verdict": f"القناة {channel} مربوطة بـ{holder} — ممنوع ربطها بـ{owner_id}"}
    return {"ok": True, "verdict": f"القناة {channel} تنفع تتتربط بـ{owner_id}"}


def identity_change_notice(change) -> dict:
    """إشعار الطالب بأي تغيير في ربط حسابه (البند ١٢٤٥)."""
    kind = str((change or {}).get("kind") or "").strip()
    allowed = ("ربط قناة", "فك قناة", "تغيير رقم", "دمج حساب")
    if kind not in allowed:
        return {"ok": False, "verdict": f"نوع تغيير غير معروف: {kind or 'فاضي'}"}
    return {"ok": True, "kind": kind,
            "message": f"تم عندك: {kind} — لو مش إنت اللي عملته كلّمنا فورًا",
            "verdict": f"إشعار تغيير الهوية ({kind}) اتبعت للطالب"}


def session_validity(sessions, account_changed_at) -> dict:
    """مراجع صلاحية الجلسات بعد تغيير الحساب (البند ١٢٤٦)."""
    rows = list(sessions or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش جلسات"}
    if account_changed_at is None:
        return {"ok": False, "verdict": "مفيش وقت تغيير الحساب — مش هقدر أحكم على الجلسات"}
    valid, expired = [], []
    for s in rows:
        created = s.get("created_at")
        if created is None:
            expired.append(s)
        elif created >= account_changed_at:
            valid.append(s)
        else:
            expired.append(s)
    return {"ok": True, "valid": valid, "expired": expired,
            "rule": "أي جلسة أقدم من تغيير الحساب تتلغي",
            "verdict": f"{len(expired)} جلسة قديمة تتلغي، و{len(valid)} جلسة سارية"}


def session_context_check(session: dict, requester: str) -> dict:
    """كشف الجلسة المنقولة من هوية تانية (البند ١٢٤٧)."""
    owner = str((session or {}).get("owner") or "").strip()
    if not owner:
        return {"ok": False, "verdict": "الجلسة مش مربوطة بهوية"}
    if _norm(owner) != _norm(str(requester or "")):
        return {"ok": False, "blocked": True, "session_owner": owner,
                "verdict": f"الجلسة بتاعة {owner} والطالب الحالي {requester} — مرفوضة"}
    return {"ok": True, "verdict": "الجلسة بتاعة نفس الطالب"}

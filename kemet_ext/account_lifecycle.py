"""دورة حياة الحساب والبيانات (chatgpt 10، ١٨ بندًا): انتقال هوية، تجميد، نقل صف،
حدود التخزين، جلسات، تفضيلات متعارضة، صلاحية البيانات، وإشعار الحوادث.

كل دالة بتتحقق من المدخل وبترجّع `ok: False` لو ناقص، و`blocked` لو العملية مش آمنة.
"""
from __future__ import annotations

import re


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def identity_transition(history) -> dict:
    """١٢٠٣: سجل انتقال الهوية — تاريخ كل تغيير في رقم الاتصال."""
    rows = [r for r in (history or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش تاريخ تغييرات"}
    timeline = []
    for r in rows:
        phone = _w(r.get("phone"))
        since = _w(r.get("since"))
        if not phone or not since:
            return {"ok": False, "verdict": "كل سجل محتاج رقم وتاريخ بداية"}
        timeline.append({"phone": phone, "since": since})
    timeline.sort(key=lambda r: r["since"])
    dup = [p for p in {r["phone"] for r in timeline} if sum(1 for x in timeline if x["phone"] == p) > 1]
    return {"ok": not dup, "timeline": timeline, "duplicate": dup,
            "verdict": ("الرقم اتكرر في فترتين — راجع السجل" if dup
                        else f"{len(timeline)} فترة هوية متسلسلة")}


def student_data_export(records: dict, student_id: str) -> dict:
    """١٢٠٨: حزمة نقل بيانات الطالب — كل شيء في حزمة واحدة بلا فقد."""
    sid = _w(student_id)
    if not sid:
        return {"ok": False, "verdict": "محتاج رقم الطالب"}
    if not isinstance(records, dict) or not records:
        return {"ok": False, "verdict": "مفيش بيانات للتصدير"}
    empty = [k for k, v in records.items() if not v]
    return {"ok": True, "student_id": sid, "parts": sorted(records), "empty": empty,
            "verdict": f"حزمة {len(records)} قسم" + (f"، {len(empty)} فاضي" if empty else "")}


def suspend_account(account: dict) -> dict:
    """١٢٠٩: التجميد المؤقت — يوقف الاستخدام ويحتفظ بالبيانات (مش حذف)."""
    if not isinstance(account, dict) or not _w(account.get("id")):
        return {"ok": False, "verdict": "محتاج حساب صالح"}
    return {"ok": True, "id": _w(account["id"]), "status": "مجمّد", "deleted": False,
            "kept": sorted(account.keys()),
            "verdict": "الحساب اتجمّد — البيانات كلها موجودة، مفيش حذف"}


def wait_fairness(waits) -> dict:
    """١٢١٥: مقياس عدالة الانتظار — فرق كبير في الانتظار محتاج تفسير."""
    ws = []
    for w in (waits or []):
        try:
            ws.append(float(w))
        except (TypeError, ValueError):
            return {"ok": False, "verdict": "الانتظار لازم أرقام"}
    if not ws:
        return {"ok": False, "verdict": "مفيش قياسات انتظار"}
    if min(ws) < 0:
        return {"ok": False, "verdict": "الانتظار مش بالسالب"}
    lo, hi = min(ws), max(ws)
    fair = lo == 0 or hi <= lo * 3
    return {"ok": True, "pass": fair, "min": lo, "max": hi,
            "verdict": ("الانتظار متقارب" if fair
                        else f"أطول انتظار {hi} مقابل {lo} — محتاج تفسير")}


def grade_transition(student: dict, to_grade: str, carry_settings=None) -> dict:
    """١٢٢٩: انتقال الصف — الإعدادات العامة تنتقل وإعدادات الصف القديم تتصفّر."""
    if not isinstance(student, dict) or not _w(student.get("id")):
        return {"ok": False, "verdict": "محتاج طالب صالح"}
    g = _w(to_grade)
    if not g:
        return {"ok": False, "verdict": "محتاج الصف الجديد"}
    carry = [_w(c) for c in (carry_settings or []) if _w(c)]
    reset = sorted(k for k in student if k.startswith("grade_") and k not in carry)
    return {"ok": True, "id": _w(student["id"]), "grade": g, "carry": carry, "reset": reset,
            "verdict": f"اتنقل لـ{g}: {len(carry)} إعداد منتقل و{len(reset)} إعداد صف قديم اتصفّر"}


def org_settings_template(settings: dict, org_id: str) -> dict:
    """١٢٣٢: ملف إعدادات المؤسسة — قالب واحد بدل نسخة في كل حساب."""
    if not isinstance(settings, dict) or not settings:
        return {"ok": False, "verdict": "مفيش إعدادات"}
    oid = _w(org_id)
    if not oid:
        return {"ok": False, "verdict": "محتاج رقم المؤسسة"}
    return {"ok": True, "org_id": oid, "template": sorted(settings),
            "verdict": f"قالب إعدادات واحد لـ{oid} — الطلاب بيشاوروا عليه"}


def storage_growth(usage_bytes, days, per_day_limit: int = 5 * 1024 * 1024) -> dict:
    """١٢٣٧: مراقب نمو التخزين — تضخم حساب واحد يتكشف بدري."""
    try:
        used, d = int(usage_bytes), int(days)
        limit = int(per_day_limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "المدخلات لازم أرقام"}
    if used < 0 or d < 1 or limit < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    per_day = used / d
    return {"ok": True, "pass": per_day <= limit, "per_day": round(per_day),
            "verdict": ("النمو طبيعي" if per_day <= limit
                        else f"نمو {round(per_day / 1024 / 1024, 1)} ميجا/يوم — فوق الحد")}


def inactive_student(last_active_days: int, threshold: int = 90) -> dict:
    """١٢٦٨: كاشف الطالب غير النشط — جلسات وموارد لحساب متوقف."""
    try:
        d, t = int(last_active_days), int(threshold)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأيام لازم أرقام"}
    if d < 0 or t < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    return {"ok": True, "inactive": d >= t, "days": d,
            "verdict": (f"غير نشط من {d} يوم — يتحوّل لأرشيف" if d >= t
                        else f"نشط خلال {d} يوم")}


def single_item_restore(item_id: str, snapshot_items) -> dict:
    """١٢٧١: استعادة عنصر واحد من نسخة احتياطية بلا استعادة القاعدة كلها."""
    iid = _w(item_id)
    if not iid:
        return {"ok": False, "verdict": "محتاج رقم العنصر"}
    rows = [r for r in (snapshot_items or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "النسخة الاحتياطية فاضية"}
    hit = [r for r in rows if _w(r.get("id")) == iid]
    if not hit:
        return {"ok": False, "found": False, "verdict": f"العنصر {iid} مش في النسخة"}
    return {"ok": True, "found": True, "item": hit[0],
            "verdict": f"العنصر {iid} اتستعاد لوحده — القاعدة ما اتمسّتش"}


def preference_conflict(values) -> dict:
    """١٢٨١: تعارض التفضيلات — تعديلين متزامنين بيدّوا قيم مختلفة."""
    vals = [_w(v) for v in (values or []) if _w(v)]
    if not vals:
        return {"ok": False, "verdict": "مفيش قيم"}
    unique = sorted(set(vals))
    if len(unique) == 1:
        return {"ok": True, "conflict": False, "value": unique[0], "verdict": "مفيش تعارض"}
    return {"ok": True, "conflict": True, "values": unique,
            "verdict": f"{len(unique)} قيم لنفس التفضيل — محتاج حسم صريح"}


def profile_change_log(before: dict, after: dict, reason: str = "") -> dict:
    """١٢٨٢: سجل تغييرات الملف الشخصي — سبب كل تغيير."""
    if not isinstance(before, dict) or not isinstance(after, dict):
        return {"ok": False, "verdict": "محتاج الحالة قبل وبعد"}
    changes = {k: {"من": before.get(k), "إلى": after.get(k)}
               for k in set(before) | set(after) if before.get(k) != after.get(k)}
    r = _w(reason)
    if changes and not r:
        return {"ok": False, "changes": changes,
                "verdict": "فيه تغييرات بلا سبب مسجّل — لازم سبب"}
    return {"ok": True, "changes": changes, "reason": r,
            "verdict": f"{len(changes)} تغيير مسجّل بسبب" if changes else "مفيش تغيير"}


def session_close(session: dict, released=None) -> dict:
    """١٣٠٦: إغلاق الجلسات — الموارد المحجوزة تتحرر."""
    if not isinstance(session, dict) or not _w(session.get("id")):
        return {"ok": False, "verdict": "محتاج جلسة صالحة"}
    held = [_w(h) for h in (session.get("holds") or []) if _w(h)]
    freed = {_w(r) for r in (released or [])}
    stuck = [h for h in held if h not in freed]
    return {"ok": not stuck, "stuck": stuck,
            "verdict": (f"{len(stuck)} مورد لسه محجوز بعد الإغلاق" if stuck
                        else "كل الموارد اتحررت")}


def concurrent_sessions(sessions) -> dict:
    """١٣٠٧: مراقب الجلسات المتزامنة — عدد الجلسات النشطة لكل حساب."""
    rows = [r for r in (sessions or []) if isinstance(r, dict) and _w(r.get("account"))]
    if not rows:
        return {"ok": False, "verdict": "مفيش جلسات"}
    counts = {}
    for r in rows:
        if r.get("active", True):
            counts[_w(r["account"])] = counts.get(_w(r["account"]), 0) + 1
    return {"ok": True, "active": counts, "max": max(counts.values()) if counts else 0,
            "verdict": f"{len(counts)} حساب بجلسات نشطة، أقصى عدد {max(counts.values()) if counts else 0}"}


def language_sync(channels: dict, language: str) -> dict:
    """١٣٠٩: حارس تزامن إعدادات اللغة — لغة واحدة على كل القنوات."""
    lang = _w(language)
    if not lang:
        return {"ok": False, "verdict": "محتاج اللغة المطلوبة"}
    if not isinstance(channels, dict) or not channels:
        return {"ok": False, "verdict": "مفيش قنوات"}
    off = sorted(c for c, v in channels.items() if _w(v) != lang)
    return {"ok": not off, "drifted": off,
            "verdict": (f"{len(off)} قناة بلغة مختلفة — تتزامن" if off
                        else f"كل القنوات على {lang}")}


def incomplete_signup(steps_done, required) -> dict:
    """١٣١١: كاشف الحسابات غير المكتملة — إنشاء معلق يتكشف."""
    done = {_w(s) for s in (steps_done or []) if _w(s)}
    req = [_w(s) for s in (required or []) if _w(s)]
    if not req:
        return {"ok": False, "verdict": "محتاج خطوات التسجيل المطلوبة"}
    missing = [s for s in req if s not in done]
    return {"ok": True, "complete": not missing, "missing": missing,
            "verdict": ("التسجيل كامل" if not missing
                        else f"تسجيل معلق — ناقص: {'، '.join(missing)}")}


def data_freshness(as_of, now, max_days: int = 30) -> dict:
    """١٣١٦: صلاحية البيانات القديمة — بيانات منتهية ما تتستخدمش كأنها حالية."""
    try:
        age = float(now) - float(as_of)
        limit = int(max_days)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "التواريخ لازم أرقام (أيام أو طابع زمني)"}
    if age < 0:
        return {"ok": False, "verdict": "تاريخ البيانات في المستقبل — راجع المصدر"}
    if limit < 1:
        return {"ok": False, "verdict": "مدة الصلاحية لازم موجبة"}
    stale = age > limit
    return {"ok": True, "stale": stale, "age": age,
            "verdict": (f"البيانات عمرها {age} يوم — منتهية، محتاج تحديث" if stale
                        else f"البيانات حديثة ({age} يوم)")}


_INCIDENT = {
    "عطل": "الخدمة فيها عطل حاليًا، والشغل جاري عليه",
    "صيانة": "صيانة مجدولة، والخدمة بترجع بعدها",
    "تم الإصلاح": "المشكلة اتحلت، والخدمة رجعت طبيعي",
}


def incident_notice(status: str, affected: str = "") -> dict:
    """١٣٣٤: مراجع إشعار الحوادث — الرسالة لازم تطابق الحالة الفعلية."""
    s = _w(status)
    if s not in _INCIDENT:
        return {"ok": False, "statuses": list(_INCIDENT), "verdict": "حالة حادث غير معروفة"}
    a = _w(affected)
    text = _INCIDENT[s] + (f" — المتأثر: {a}" if a else "")
    return {"ok": True, "status": s, "notice": text,
            "rule": "الإشعار بيوصف الحالة الحالية بس، بلا وعود بوقت مش مضمون",
            "verdict": f"إشعار «{s}» مطابق للحالة"}


def fix_decision_log(incident: str, decisions) -> dict:
    """١٣٣٥: سجل قرارات الإصلاح — نفس الحادث ما يتعالجش مرتين بلا معرفة القرار القديم."""
    inc = _w(incident)
    rows = [r for r in (decisions or []) if isinstance(r, dict) and _w(r.get("decision"))]
    if not inc:
        return {"ok": False, "verdict": "محتاج رقم أو وصف الحادث"}
    if not rows:
        return {"ok": True, "repeat": False, "decisions": [],
                "verdict": f"حادث {inc} بلا قرارات سابقة — أول معالجة"}
    last = rows[-1]
    return {"ok": True, "repeat": True, "count": len(rows), "last": _w(last["decision"]),
            "verdict": f"الحادث {inc} اتعالج قبل كده {len(rows)} مرة — راجع القرار الأخير"}

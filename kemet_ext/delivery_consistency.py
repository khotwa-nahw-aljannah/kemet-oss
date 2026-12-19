"""اتساق التسليم والجلسات: اختلاف العدادات، التقارير المجمعة الصغيرة، حارس المقارنات
الفردية، نشر النتائج الجماعية، إعادة تشغيل الطلب، تسليم الرسائل، تضارب الردود، ترتيب
الرسائل، عزل الجلسات، انتهاء الجلسة، نقل الجلسة بين القنوات، اتساق الخصوصية، إنشاء
الحساب الذري، تعارض التسجيل المتزامن، الحذف المتزامن، وإعادة تفعيل الحساب.

بنود دفعة ١٠ chatgpt (high): ١٢٩٣–١٣١٥.
"""
from __future__ import annotations

import re

MIN_GROUP = 5


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def counter_mismatch(report: dict, database: dict, tolerance: int = 0) -> dict:
    """كاشف اختلاف عدادات البيانات بين التقرير والقاعدة (البند ١٢٩٣)."""
    if not report or database is None:
        return {"ok": False, "verdict": "محتاج أرقام التقرير والقاعدة"}
    diffs = []
    for key, value in report.items():
        if key not in database:
            diffs.append({"key": key, "report": value, "db": None, "note": "مش موجود في القاعدة"})
            continue
        if abs(int(value) - int(database[key])) > int(tolerance):
            diffs.append({"key": key, "report": int(value), "db": int(database[key]),
                          "diff": int(value) - int(database[key])})
    return {"ok": not diffs, "diffs": diffs,
            "verdict": ("التقرير مطابق للقاعدة" if not diffs
                        else f"{len(diffs)} عدّاد مختلف: " + "، ".join(d["key"] for d in diffs))}


def aggregate_report(bucket: dict, min_group: int = MIN_GROUP) -> dict:
    """مراجع التقارير المجمعة: ممنوع إحصاء يكشف طالبًا قليل العدد (البند ١٢٩٤)."""
    size = int((bucket or {}).get("count", 0))
    if size <= 0:
        return {"ok": False, "verdict": "مفيش بيانات في المجموعة"}
    if size < int(min_group):
        return {"ok": False, "blocked": True, "count": size, "min_group": int(min_group),
                "verdict": f"المجموعة {size} بس — ممكن تكشف طالبًا بعينه، تتجمّع مع غيرها"}
    return {"ok": True, "count": size,
            "verdict": f"مجموعة {size} — النشر المجمّع آمن"}


def individual_comparison(request: dict) -> dict:
    """حارس المقارنات الفردية: بيانات طالب ما تدخلش مقارنة بلا موافقته (البند ١٢٩٥)."""
    if not request:
        return {"ok": False, "verdict": "مفيش طلب مقارنة"}
    if request.get("uses_other_students") and not request.get("consent"):
        return {"ok": False, "blocked": True,
                "verdict": "المقارنة بتستخدم بيانات طلاب تانيين من غير موافقة — مرفوضة"}
    if request.get("names_student") and not request.get("consent"):
        return {"ok": False, "blocked": True,
                "verdict": "المقارنة بتسمّي طالبًا من غير موافقته — مرفوضة"}
    return {"ok": True, "verdict": "المقارنة مسموحة (بيانات الطالب نفسه أو بموافقة)"}


def group_result_publish(result: dict, min_group: int = MIN_GROUP) -> dict:
    """مراجع نشر النتائج الجماعية: ممنوع ربط نتيجة بطالب بعينه (البند ١٢٩٦)."""
    if not result:
        return {"ok": False, "verdict": "مفيش نتيجة"}
    if result.get("student_id") or result.get("name"):
        return {"ok": False, "blocked": True,
                "verdict": "النتيجة فيها بيانات طالب — ما تتنشرش كجماعية"}
    size = int(result.get("count", 0))
    if size < int(min_group):
        return {"ok": False, "blocked": True, "count": size,
                "verdict": f"عدد المجموعة {size} صغير — ممكن يتعرف صاحبها"}
    return {"ok": True, "verdict": f"نتيجة جماعية ({size}) بلا أي ربط بطالب"}


def replay_guard(request_id: str, completed) -> dict:
    """كاشف إعادة تشغيل الطلب بعد انقطاع رغم نجاحه (البند ١٢٩٨)."""
    if not str(request_id or "").strip():
        return {"ok": False, "verdict": "الطلب بلا معرّف — مفيش منع تكرار"}
    done = {str(c) for c in (completed or [])}
    if request_id in done:
        return {"ok": True, "replay": True, "action": "رد بالنتيجة المحفوظة",
                "verdict": "الطلب اتنفذ قبل كده — نرجّع نفس النتيجة بدل التنفيذ التاني"}
    return {"ok": True, "replay": False, "action": "تنفيذ",
            "verdict": "طلب جديد — ينفذ مرة واحدة"}


def delivery_state(message: dict) -> dict:
    """مراجع تسليم الرسائل: حالة واضحة لكل رسالة (البند ١٢٩٩)."""
    if not message:
        return {"ok": False, "verdict": "مفيش رسالة"}
    state = str(message.get("state") or "").strip()
    known = ("queued", "sent", "delivered", "read", "failed")
    if state not in known:
        return {"ok": False, "verdict": f"حالة غير معروفة: {state or 'فاضية'} — مش هنقول اتسلّمت"}
    if state == "sent":
        return {"ok": True, "final": False,
                "verdict": "اتبعتت بس التسليم مش مؤكد — ما نقولش اتسلّمت"}
    if state == "failed":
        return {"ok": True, "final": True, "retry": True,
                "verdict": "الرسالة فشلت — تتبعت تاني أو تتحفظ كمسودة"}
    return {"ok": True, "final": state in ("delivered", "read"),
            "verdict": f"الحالة: {state}"}


def reply_conflict(replies) -> dict:
    """حارس تضارب الردود: رد واحد معتمد لكل طلب (البند ١٣٠٠)."""
    rows = [r for r in (replies or []) if r.get("text") is not None]
    if not rows:
        return {"ok": False, "verdict": "مفيش ردود"}
    distinct = {_norm(r["text"]) for r in rows}
    if len(distinct) > 1:
        return {"ok": False, "blocked": True, "variants": len(distinct),
                "verdict": f"{len(distinct)} ردود مختلفة لطلب واحد — لازم رد واحد معتمد"}
    return {"ok": True, "verdict": "كل الردود متطابقة — ينفع واحد"}


def order_check(sent_order, received_order) -> dict:
    """مراجع ترتيب الرسائل كما أرسلها الطالب (البند ١٣٠١)."""
    sent = [str(x) for x in (sent_order or [])]
    got = [str(x) for x in (received_order or [])]
    if not sent or not got:
        return {"ok": False, "verdict": "محتاج ترتيب الإرسال والوصول"}
    if sorted(sent) != sorted(got):
        missing = [x for x in sent if x not in got]
        extra = [x for x in got if x not in sent]
        return {"ok": False, "missing": missing, "extra": extra,
                "verdict": f"في رسائل ناقصة ({len(missing)}) أو زيادة ({len(extra)})"}
    reordered = [i for i, (a, b) in enumerate(zip(sent, got)) if a != b]
    return {"ok": not reordered, "reordered_at": reordered,
            "verdict": ("الترتيب محفوظ" if not reordered
                        else f"{len(reordered)} موضع اتبدّل ترتيبه")}


def session_isolation(sessions) -> dict:
    """عازل جلسات الطلاب: مفيش سياق مشترك بين جلستين (البند ١٣٠٢)."""
    rows = [s for s in (sessions or []) if str(s.get("id") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش جلسات"}
    by_ctx = {}
    for s in rows:
        ctx = str(s.get("context_id") or "")
        if ctx:
            by_ctx.setdefault(ctx, set()).add(str(s["id"]))
    shared = [{"context": c, "sessions": sorted(v)} for c, v in by_ctx.items() if len(v) > 1]
    return {"ok": not shared, "shared": shared,
            "verdict": ("كل جلسة ليها سياقها" if not shared
                        else f"{len(shared)} سياق مشترك بين جلسات")}


def session_expiry(sessions, now: float) -> dict:
    """مراجع انتهاء الجلسة (البند ١٣٠٣)."""
    rows = [s for s in (sessions or []) if s.get("created_at") is not None]
    if not rows:
        return {"ok": False, "verdict": "مفيش جلسات بأوقات"}
    live, expired = [], []
    for s in rows:
        ttl = float(s.get("ttl", 3600))
        (live if float(now) - float(s["created_at"]) < ttl else expired).append(s)
    return {"ok": True, "live": live, "expired": expired,
            "verdict": f"{len(expired)} جلسة منتهية تتقفل، و{len(live)} شغالة"}


def session_transfer(session: dict, target_channel: str) -> dict:
    """مراجع نقل الجلسة بين القنوات (البند ١٣٠٨)."""
    ctx = str((session or {}).get("context_id") or "").strip()
    owner = str((session or {}).get("owner") or "").strip()
    if not ctx or not owner:
        return {"ok": False, "verdict": "الجلسة ناقصة السياق أو المالك"}
    if not str(target_channel or "").strip():
        return {"ok": False, "verdict": "محتاج القناة الهدف"}
    return {"ok": True, "context_id": ctx, "owner": owner, "channel": target_channel,
            "verdict": f"السياق {ctx} بيتنقل لـ{target_channel} مع نفس المالك"}


def privacy_consistency(parts) -> dict:
    """مراجع إعدادات الخصوصية عبر أجزاء النظام (البند ١٣١٠)."""
    rows = [p for p in (parts or []) if str(p.get("part") or "").strip()]
    if len(rows) < 2:
        return {"ok": False, "verdict": "محتاج جزئين على الأقل للمقارنة"}
    levels = {str(p.get("level")) for p in rows}
    if len(levels) > 1:
        return {"ok": False, "levels": sorted(levels),
                "verdict": "مستويات خصوصية مختلفة: " + "، ".join(sorted(levels))}
    return {"ok": True, "level": levels.pop(), "verdict": "مستوى الخصوصية موحّد"}


def atomic_signup(steps) -> dict:
    """مراجع إنشاء الحساب الذري: كله أو مفيش (البند ١٣١٢)."""
    rows = list(steps or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش خطوات"}
    failed = [r for r in rows if not r.get("ok")]
    if failed:
        return {"ok": False, "rollback": [r.get("step") for r in rows if r.get("ok")],
                "failed": [r.get("step") for r in failed],
                "verdict": "الإنشاء فشل — لازم تراجع كل الخطوات اللي نجحت"}
    return {"ok": True, "verdict": f"كل خطوات الإنشاء ({len(rows)}) نجحت مع بعض"}


def concurrent_signup(first: dict, second: dict) -> dict:
    """كاشف تعارض إنشاء الحساب عند طلبين متزامنين (البند ١٣١٣)."""
    if not first or not second:
        return {"ok": False, "verdict": "محتاج طلبين"}
    same = _norm(first.get("phone", "")) and _norm(first.get("phone", "")) == _norm(second.get("phone", ""))
    if same:
        return {"ok": False, "blocked": True, "winner": None,
                "verdict": "طلبين متزامنين لنفس الرقم — واحد بس ينشئ الحساب والتاني يقرأ الموجود"}
    return {"ok": True, "verdict": "طلبان مختلفان — ينفع يتنفذوا مع بعض"}


def delete_write_race(operation: dict) -> dict:
    """مراجع حذف الحساب المتزامن مع كتابة (البند ١٣١٤)."""
    if not operation:
        return {"ok": False, "verdict": "مفيش عملية"}
    if operation.get("write_in_progress") and operation.get("delete_requested"):
        return {"ok": False, "blocked": True,
                "verdict": "كتابة شغالة وقت طلب الحذف — الكتابة تتوقف والحذف يكمل بعدها"}
    return {"ok": True, "verdict": "مفيش تعارض بين الكتابة والحذف"}


def reactivation_guard(account: dict, evidence) -> dict:
    """حارس إعادة تفعيل حساب محذوف أو مجمد (البند ١٣١٥)."""
    state = str((account or {}).get("state") or "").strip()
    if state not in ("active", "frozen", "deleted"):
        return {"ok": False, "verdict": "حالة حساب غير معروفة"}
    if state == "active":
        return {"ok": True, "reactivate": False, "verdict": "الحساب شغال أصلاً"}
    kinds = {str(e.get("kind")) for e in (evidence or []) if e.get("passed")}
    if state == "deleted":
        return {"ok": False, "blocked": True,
                "verdict": "الحساب محذوف — ما يترجعش تلقائيًا؛ لو الطالب عايز يبدأ من جديد بحساب جديد"}
    if len(kinds) < 2:
        return {"ok": False, "blocked": True,
                "verdict": "إعادة تفعيل الحساب المجمد محتاجة دليلين على الأقل"}
    return {"ok": True, "reactivate": True,
            "verdict": "إعادة التفعيل مسموحة بدليلين موثقين"}

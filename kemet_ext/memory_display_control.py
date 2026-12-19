"""التحكم في استدعاء الذاكرة وعرضها: منع استدعاء الذكريات الحساسة في الأسئلة العادية،
تأمين روابط الأدوات، منع حفظ الرسائل المحذوفة، تقييد تفاصيل أخطاء الامتحانات التجريبية،
حظر بيانات الحساب في رسائل الخطأ، تأكيد صريح قبل البيانات الحساسة، منع تخزين النصوص غير
الدراسية، التحقق من هوية الجلسة لسجل الأداء، عزل بيانات الأدوات الخارجية، منع المحادثات
الخاصة من التجميع، أمر إخفاء فوري لآخر رد، ومنع حفظ التفاصيل العائلية.

بنود دفعة ١٢ جيميناي (high): ١٤٢٧–١٤٥٠.
"""
from __future__ import annotations

import re

SENSITIVE_MEMORY_KINDS = ("صحي", "أسري", "عاطفي", "مالي", "شخصي حساس")

ACCOUNT_FIELDS = ("رقم الطالب", "رقم الهاتف", "البريد", "رقم الجلوس")

FAMILY_MARKERS = ("أبويا", "أمي", "أخويا", "أختي", "بيتنا", "أسرتي", "المنزل", "شقتي")

NON_STUDY_MARKERS = ("محرج", "زلة", "أنا غبي", "مش عارف أعمل إيه في حياتي")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def recall_filter(question_kind: str, memories) -> dict:
    """منع استدعاء الذكريات الحساسة في محادثة سؤال عادي (البند ١٤٢٧)."""
    rows = [m for m in (memories or []) if str(m.get("text") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش ذكريات"}
    kind = str(question_kind or "").strip()
    if kind not in ("سؤال دراسي", "طلب مساعدة", "مراجعة"):
        return {"ok": False, "verdict": "نوع سؤال غير معروف"}
    if kind != "سؤال دراسي":
        return {"ok": True, "used": rows, "excluded": [],
                "verdict": "الطلب مش سؤال دراسي — الذاكرة متاحة حسب السياق"}
    excluded = [m for m in rows if str(m.get("kind") or "") in SENSITIVE_MEMORY_KINDS]
    used = [m for m in rows if m not in excluded]
    return {"ok": True, "used": used, "excluded": len(excluded),
            "verdict": (f"{len(excluded)} ذكرى حساسة مستبعدة من السؤال العادي" if excluded
                        else "مفيش ذكريات حساسة في السياق")}


def sanitize_tool_link(link: str, student_id: str = "") -> dict:
    """تأمين روابط أو مخرجات الأدوات من كشف بيانات الطالب (البند ١٤٣٠)."""
    body = str(link or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش رابط"}
    sid = str(student_id or "").strip()
    cleaned = body
    removed = []
    if sid and sid in cleaned:
        cleaned = cleaned.replace(sid, "[محذوف]")
        removed.append("معرف الطالب")
    for field in ACCOUNT_FIELDS:
        pattern = re.escape(field) + r"=\S+"
        if re.search(pattern, cleaned):
            cleaned = re.sub(pattern, field + "=[محذوف]", cleaned)
            removed.append(field)
    return {"ok": True, "link": cleaned, "removed": removed,
            "verdict": (f"اتشال من الرابط: {len(removed)} بيان" if removed
                        else "الرابط بلا بيانات طالب")}


def deleted_message_guard(message: dict) -> dict:
    """منع حفظ الرسائل المحذوفة أو المعدّلة في الذاكرة الطويلة (البند ١٤٣٢)."""
    if not message:
        return {"ok": False, "verdict": "مفيش رسالة"}
    if message.get("deleted"):
        return {"ok": True, "store": False, "purge": True,
                "verdict": "الرسالة محذوفة — تتشال من الذاكرة الطويلة"}
    if message.get("edited"):
        return {"ok": True, "store": True, "use": "النسخة المعدّلة",
                "purge": "النسخة القديمة",
                "verdict": "النسخة القديمة تتشال وتتحفظ المعدّلة بس"}
    return {"ok": True, "store": True, "verdict": "الرسالة سليمة — تتحفظ"}


def exam_error_detail_scope(scope: str) -> dict:
    """تقييد عرض تفاصيل أخطاء الامتحانات التجريبية (البند ١٤٣٣)."""
    key = str(scope or "").strip()
    if key not in ("ملخص", "تفصيل كامل"):
        return {"ok": False, "verdict": "نطاق عرض غير معروف"}
    if key == "تفصيل كامل":
        return {"ok": False, "needs_confirmation": True,
                "verdict": "التفصيل الكامل لأخطاء الامتحان محتاج تأكيد صريح"}
    return {"ok": True, "verdict": "ملخص الأخطاء بس — التفصيل عند الطلب"}


def sanitize_error_message(text: str, student: dict = None) -> dict:
    """حظر بيانات الحساب في رسائل الخطأ التقني (البند ١٤٣٤)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص خطأ"}
    out = body
    removed = []
    for field, value in (student or {}).items():
        if value and str(value) in out:
            out = out.replace(str(value), "[محذوف]")
            removed.append(str(field))
    for field in ACCOUNT_FIELDS:
        if field in out:
            out = out.replace(field, "[حقل محذوف]")
            removed.append(field)
    return {"ok": True, "text": out, "removed": removed,
            "verdict": (f"اتشال من رسالة الخطأ: {len(removed)} بيان" if removed
                        else "رسالة الخطأ بلا بيانات حساب")}


def confirm_before_sensitive(show: bool, confirmed: bool = False) -> dict:
    """تأكيد صريح قبل عرض أي بيانات حساسة أو تاريخية كاملة (البند ١٤٣٨)."""
    if not show:
        return {"ok": True, "shown": False, "verdict": "مفيش عرض للبيانات"}
    if not confirmed:
        return {"ok": False, "shown": False, "needs_confirmation": True,
                "verdict": "البيانات الكاملة محتاجة تأكيد صريح قبل العرض"}
    return {"ok": True, "shown": True, "verdict": "البيانات اتعرضت بعد التأكيد"}


def non_study_storage(text: str) -> dict:
    """منع تخزين النصوص غير الدراسية المحرجة افتراضيًا (البند ١٤٤٠)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    hits = [m for m in NON_STUDY_MARKERS if _norm(m) in _norm(body)]
    study = any(w in body for w in ("درس", "سؤال", "مادة", "امتحان", "قاعدة"))
    if hits and not study:
        return {"ok": False, "blocked": True, "hits": hits,
                "verdict": "نص غير دراسي — ما يتحفظش في الذاكرة افتراضيًا"}
    return {"ok": True, "verdict": "النص دراسي — ينفع يتحفظ"}


def session_identity_check(session: dict, student: dict) -> dict:
    """التحقق من هوية الجلسة قبل إظهار سجل الأداء الكامل (البند ١٤٤١)."""
    if not session or not student:
        return {"ok": False, "verdict": "محتاج الجلسة والطالب"}
    sid = str(session.get("student_id") or "").strip()
    platform = str(session.get("platform") or "").strip()
    if not sid or not platform:
        return {"ok": False, "verdict": "الجلسة ناقصة الهوية أو المنصة"}
    if _norm(sid) != _norm(str(student.get("student_id") or "")):
        return {"ok": False, "blocked": True,
                "verdict": "معرّف الجلسة مش مطابق لصاحب السجل"}
    return {"ok": True, "verdict": "هوية الجلسة مطابقة — سجل الأداء الكامل مسموح"}


def quarantine_tool_data(result: dict) -> dict:
    """عزل بيانات الأدوات الخارجية عن السجل العام (البند ١٤٤٣)."""
    if not result:
        return {"ok": False, "verdict": "مفيش نتيجة أداة"}
    if result.get("sensitive") or result.get("personal"):
        return {"ok": True, "quarantined": True, "merge": False,
                "verdict": "نتيجة الأداة معزولة — ما تدمجش في السجل العام"}
    return {"ok": True, "quarantined": False, "merge": True,
            "verdict": "نتيجة الأداة عامة — ينفع تدمج"}


def aggregate_scope(chats) -> dict:
    """منع إدراج المحادثات الخاصة في سياق تجميعي تلقائي (البند ١٤٤٨)."""
    rows = [c for c in (chats or []) if str(c.get("id") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش محادثات"}
    private = [c for c in rows if c.get("private")]
    included = [c for c in rows if not c.get("private")]
    return {"ok": True, "included": len(included), "excluded": len(private),
            "verdict": (f"{len(private)} محادثة خاصة مستبعدة من التجميع" if private
                        else "كل المحادثات قابلة للتجميع")}


def hide_last_reply(confirm: bool) -> dict:
    """أمر فوري لإخفاء آخر رد فيه معلومة حساسة (البند ١٤٤٩)."""
    if not confirm:
        return {"ok": True, "hidden": False, "prompt": "اكتب «إخفاء» لتأكيد مسح آخر رد",
                "verdict": "محتاج تأكيد قبل الإخفاء"}
    return {"ok": True, "hidden": True, "kept_in_memory": False,
            "verdict": "آخر رد اتخفى ومش هيتحفظ في الذاكرة"}


def family_details_block(text: str) -> dict:
    """منع حفظ أي تفاصيل عائلية أو منزلية (البند ١٤٥٠)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    hits = [m for m in FAMILY_MARKERS if _norm(m) in _norm(body)]
    if hits:
        return {"ok": False, "blocked": True, "hits": hits,
                "verdict": "تفاصيل عائلية أو منزلية — ما تتحفظش في الذاكرة"}
    return {"ok": True, "verdict": "مفيش تفاصيل عائلية"}

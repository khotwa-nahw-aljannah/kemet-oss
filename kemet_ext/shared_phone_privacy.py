"""الخصوصية على الهاتف المشترك وحماية القاصر: إخفاء التفاصيل عند الفتح، القفل التلقائي،
تصفية الرسائل من نفس الرقم عند تعدد الحسابات، وضع قراءة صامت بلا درجات، رمز مرور
للعمليات الحساسة، إخفاء سجل الأخطاء في وضع العائلة، مسح سريع للشاشة، فصل الملاحظات
الشخصية، وضع تصفح مؤقت، إيقاف سجل الجلسات، تقييد أوامر الإدارة، إغلاق الجلسة بأمر،
التحقق من العمر، موافقة ولي الأمر، تقليل البيانات، ومنع تخزين المحادثات الحساسة.

بنود دفعة ١٢ جيميناي (high): ١٣٦٢–١٣٩٥.
"""
from __future__ import annotations

import re

SENSITIVE_ACTIONS = ("سجل الأداء", "تغيير الإعدادات", "تصدير البيانات", "حذف الحساب")

SENSITIVE_MARKERS = ("مشكلة أسرية", "مشكلة عاطفية", "بحب", "اكتئاب", "طلاق", "خلافات",
                     "أهلي بيضربوني", "بفكر في")

UNNECESSARY_FIELDS = ("العنوان الكامل", "الرقم القومي", "اسم المدرسة", "رقم ولي الأمر",
                      "صور الهوية")

MIN_AGE = 13
IDLE_LOCK_SECONDS = 60


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def hide_details_on_open(state: dict) -> dict:
    """إخفاء الردود التفصيلية عند فتح الجلسة على هاتف مشترك (البند ١٣٦٢)."""
    if not state:
        return {"ok": False, "verdict": "مفيش حالة جلسة"}
    if not state.get("shared_device"):
        return {"ok": True, "collapsed": False,
                "verdict": "جهاز شخصي — التفاصيل ظاهرة عادي"}
    return {"ok": True, "collapsed": True, "show": "ملخص بس",
            "verdict": "جهاز مشترك: التفاصيل مخفية لحد ما الطالب يفتحها بنفسه"}


def auto_lock(idle_seconds: float, enabled: bool = True) -> dict:
    """قفل تلقائي للجلسة بعد خمول قصير (البند ١٣٦٣)."""
    if not enabled:
        return {"ok": True, "lock": False, "verdict": "القفل التلقائي مقفول بطلب الطالب"}
    idle = float(idle_seconds)
    if idle < 0:
        return {"ok": False, "verdict": "مدة الخمول غير صالحة"}
    if idle >= IDLE_LOCK_SECONDS:
        return {"ok": True, "lock": True,
                "verdict": f"خمول {idle:g} ثانية — الجلسة تتقفل"}
    return {"ok": True, "lock": False,
            "verdict": f"خمول {idle:g} ثانية أقل من حد القفل ({IDLE_LOCK_SECONDS})"}


def filter_own_number(messages, own_number: str, current_account: str) -> dict:
    """تصفية الرسائل الواردة من نفس الرقم عند تعدد الحسابات (البند ١٣٦٥)."""
    rows = list(messages or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش رسائل"}
    if not str(own_number or "").strip() or not str(current_account or "").strip():
        return {"ok": False, "verdict": "محتاج الرقم والحساب الحالي"}
    keep, dropped = [], []
    for m in rows:
        if _norm(m.get("from", "")) == _norm(own_number) and \
                _norm(m.get("account", "")) != _norm(current_account):
            dropped.append(m)
        else:
            keep.append(m)
    return {"ok": True, "kept": len(keep), "dropped": len(dropped),
            "verdict": (f"{len(dropped)} رسالة من جهاز تاني بنفس الرقم — اتشالت من السياق"
                        if dropped else "كل الرسائل من الحساب الحالي")}


def silent_read_mode(mode: str) -> dict:
    """وضع قراءة صامت بلا أرقام درجات على الشاشة المشتركة (البند ١٣٦٦)."""
    key = str(mode or "").strip()
    if key not in ("عادي", "عائلة", "صامت"):
        return {"ok": False, "verdict": "وضع عرض غير معروف"}
    if key == "عادي":
        return {"ok": True, "show_grades": True, "verdict": "الدرجات ظاهرة"}
    return {"ok": True, "show_grades": False,
            "verdict": f"وضع {key}: الدرجات والأرقام مخفية"}


def passcode_gate(action: str, provided: bool) -> dict:
    """رمز مرور داخل البوت للعمليات الحساسة (البند ١٣٧٠)."""
    key = str(action or "").strip()
    if not key:
        return {"ok": False, "verdict": "مفيش عملية محددة"}
    if key not in SENSITIVE_ACTIONS:
        return {"ok": True, "needs_passcode": False,
                "verdict": f"«{key}» مش عملية حساسة — مفيش رمز مطلوب"}
    if not provided:
        return {"ok": False, "needs_passcode": True,
                "verdict": f"«{key}» محتاجة رمز المرور قبل التنفيذ"}
    return {"ok": True, "needs_passcode": True,
            "verdict": f"الرمز اتأكد — «{key}» تتنفذ"}


def hide_error_history(mode: str) -> dict:
    """إخفاء سجل الأخطاء المتكررة في وضع العائلة (البند ١٣٧١)."""
    key = str(mode or "").strip()
    if key not in ("عادي", "عائلة"):
        return {"ok": False, "verdict": "وضع عرض غير معروف"}
    if key == "عائلة":
        return {"ok": True, "show": False,
                "verdict": "وضع العائلة: قائمة نقاط الضعف مخفية"}
    return {"ok": True, "show": True, "verdict": "سجل الأخطاء ظاهر"}


def quick_wipe(confirm: bool) -> dict:
    """مسح شاشة المحادثة الحالية بأمر تمويهي سريع (البند ١٣٧٤)."""
    if not confirm:
        return {"ok": True, "wiped": False, "prompt": "اكتب «مسح» لتأكيد إخفاء الشاشة",
                "verdict": "محتاج تأكيد قبل المسح"}
    return {"ok": True, "wiped": True, "kept": "التقدم محفوظ",
            "verdict": "الشاشة اتمسحت والتقدم محفوظ"}


def separate_notes(kind: str) -> dict:
    """فصل الملاحظات الشخصية عن الدراسية في العرض (البند ١٣٧٦)."""
    key = str(kind or "").strip()
    if key not in ("شخصي", "دراسي"):
        return {"ok": False, "verdict": "نوع ملاحظة غير معروف"}
    if key == "شخصي":
        return {"ok": True, "section": "ملاحظات شخصية", "in_study_view": False,
                "verdict": "الملاحظة الشخصية مش هتظهر في ملخصات المذاكرة"}
    return {"ok": True, "section": "ملاحظات دراسية", "in_study_view": True,
            "verdict": "الملاحظة الدراسية تظهر في ملخصات المذاكرة"}


def incognito_window(minutes: float, now: float = 0.0) -> dict:
    """وضع تصفح خفي مؤقت لمدة محددة (البند ١٣٧٩)."""
    value = float(minutes)
    if value <= 0:
        return {"ok": False, "verdict": "المدة لازم تكون أكبر من صفر"}
    if value > 60:
        return {"ok": False, "verdict": "الوضع الخفي مؤقت — الحد ساعة"}
    return {"ok": True, "until": float(now) + value * 60, "minutes": value,
            "save_history": False,
            "verdict": f"وضع خفي لمدة {value:g} دقيقة — مفيش حفظ للسجل"}


def history_command_allowed(command: str, mode: str) -> dict:
    """إيقاف عرض سجل الجلسات السابقة بأمر عرضي (البند ١٣٨٣)."""
    cmd = str(command or "").strip().lstrip("/")
    mode = str(mode or "").strip()
    if mode not in ("عادي", "خاص"):
        return {"ok": False, "verdict": "وضع غير معروف"}
    if cmd in ("history", "سجل") and mode == "خاص":
        return {"ok": False, "blocked": True,
                "verdict": "عرض السجل مقفول في الوضع الخاص"}
    return {"ok": True, "verdict": f"الأمر «{cmd}» مسموح في الوضع {mode}"}


def admin_command_scope(session: dict, active_session: str) -> dict:
    """تقييد أوامر الإدارة على الجلسة النشطة (البند ١٣٨٥)."""
    if not session:
        return {"ok": False, "verdict": "مفيش جلسة"}
    sid = str(session.get("id") or "").strip()
    if not sid:
        return {"ok": False, "verdict": "الجلسة بلا معرّف"}
    if _norm(sid) != _norm(str(active_session or "")):
        return {"ok": False, "blocked": True,
                "verdict": f"الجلسة {sid} مش النشطة — ما تعدّلش إعدادات الخصوصية"}
    return {"ok": True, "verdict": "أوامر الإدارة من الجلسة النشطة بس"}


def logout_on_command(command: str) -> dict:
    """إغلاق جلسة البوت تلقائيًا عند أمر خروج (البند ١٣٩٠)."""
    cmd = str(command or "").strip().lstrip("/")
    if cmd in ("خروج", "logout", "خ"):
        return {"ok": True, "closed": True, "clear_context": True,
                "verdict": "الجلسة اتقفلت والسياق اتمسح"}
    return {"ok": True, "closed": False, "verdict": "الأمر مش أمر خروج"}


def age_gate(age: int, guardian_consent: bool = False) -> dict:
    """التحقق من العمر والحدود القانونية لقاصر (البند ١٣٩٢)."""
    try:
        value = int(age)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "العمر غير صالح"}
    if value < 0 or value > 120:
        return {"ok": False, "verdict": "العمر غير منطقي"}
    if value < MIN_AGE:
        return {"ok": False, "blocked": True, "needs_guardian": True,
                "verdict": f"أقل من {MIN_AGE} سنة — الخدمة محتاجة موافقة ولي أمر"}
    if value < 18 and not guardian_consent:
        return {"ok": False, "needs_guardian": True,
                "verdict": "قاصر: المزايا الحساسة محتاجة موافقة ولي أمر موثقة"}
    return {"ok": True, "needs_guardian": False,
            "verdict": "التفعيل الكامل مسموح"}


def guardian_consent(consent: dict) -> dict:
    """تسجيل موافقة ولي الأمر قبل المزايا الحساسة (البند ١٣٩٣)."""
    if not consent:
        return {"ok": False, "verdict": "مفيش موافقة مسجلة"}
    missing = [k for k in ("guardian_name", "at", "scopes") if not consent.get(k)]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "الموافقة ناقصة: " + "، ".join(missing)}
    return {"ok": True, "scopes": list(consent["scopes"]),
            "verdict": "موافقة ولي الأمر مسجلة بنطاقها"}


def data_minimization(fields) -> dict:
    """حظر جمع بيانات شخصية غير لازمة للمذاكرة (البند ١٣٩٤)."""
    rows = [str(f) for f in (fields or []) if str(f).strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش حقول مطلوبة"}
    extra = [f for f in rows if f in UNNECESSARY_FIELDS]
    if extra:
        return {"ok": False, "blocked": True, "extra": extra,
                "verdict": "ممنوع جمع: " + "، ".join(extra) + " — مش لازمة للمذاكرة"}
    return {"ok": True, "fields": rows, "verdict": f"{len(rows)} حقل كلهم لازمين للمذاكرة"}


def sensitive_memory_block(text: str) -> dict:
    """منع تسجيل المحادثات العاطفية أو الحساسة في ذاكرة القاصر (البند ١٣٩٥)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    hits = [m for m in SENSITIVE_MARKERS if _norm(m) in _norm(body)]
    if hits:
        return {"ok": False, "blocked": True, "hits": hits,
                "reply": "كلامك مهم، ومش هيتخزن في الذاكرة — لو محتاج مساعدة كلّم شخص كبير تثق فيه",
                "verdict": "ممنوع التخزين: محتوى عاطفي أو حساس"}
    return {"ok": True, "blocked": False, "verdict": "النص آمن للتخزين في الذاكرة"}

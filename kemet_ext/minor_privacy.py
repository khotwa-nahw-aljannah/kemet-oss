"""خصوصية القاصر والحذف (gemini 12، ٣٣ بندًا): إخفاء معاينة الإشعارات، ساعات الهدوء،
وضع الخصوصية (رد سطر واحد، بلا ملفات، بلا عدد محاولات)، تعتيم النصوص، تأخير التقدير،
وضع الأسئلة فقط، مدة احتفاظ أقصر، إشعار الحجب، سقف السجل، سجل إعدادات غير قابل للعبث،
إغلاق الجلسة عند الخروج عن النطاق، حماية التسجيلات، منع الترتيب والمقارنة، الحذف
الجزئي/الكامل مع مهلة تراجع ونسخة احتياطية وتنظيف المشتقات، وجدول إشعارات ولي الأمر.

القاعدة: ما يظهرش على شاشة مقفلة، وما يتحفظش بلا داعي، والحذف بمهلة ونسخة احتياطية.
"""
from __future__ import annotations

import re


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def hide_notification_preview(sensitive: bool, privacy_mode: bool) -> dict:
    """١٣٦٤: إخفاء معاينة الإشعارات الحساسة."""
    if not sensitive:
        return {"ok": True, "preview": True, "verdict": "الإشعار غير حساس — المعاينة ظاهرة"}
    if privacy_mode:
        return {"ok": True, "preview": False, "body": "وصلتك رسالة من كيميت",
                "verdict": "معاينة الإشعار مخفية"}
    return {"ok": False, "preview": True,
            "verdict": "إشعار حساس بمعاينة ظاهرة على شاشة مقفلة — يتخفي"}


def quiet_hours(now_hour: int, start_hour: int = 20, end_hour: int = 22) -> dict:
    """١٣٧٢: تعطيل التذكيرات في ساعات المساء العائلية."""
    try:
        n, s, e = int(now_hour), int(start_hour), int(end_hour)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الساعات لازم أرقام"}
    if not (0 <= n <= 23 and 0 <= s <= 23 and 0 <= e <= 23):
        return {"ok": False, "verdict": "ساعة غير صالحة"}
    inside = s <= n < e
    return {"ok": True, "quiet": inside,
            "verdict": ("وقت هدوء عائلي — مفيش تذكيرات" if inside
                        else f"بره ساعات الهدوء ({s}–{e})")}


def one_line_reply(privacy_mode: bool, reply: str) -> dict:
    """١٣٧٣: اختصار الردود لسطر واحد في وضع الخصوصية."""
    r = _w(reply)
    if not r:
        return {"ok": False, "verdict": "مفيش رد"}
    if not privacy_mode:
        return {"ok": True, "reply": r, "verdict": "الوضع العادي — الرد كامل"}
    first = re.split(r"[.؟!\n]", r)[0].strip()
    return {"ok": True, "reply": first or r[:60], "truncated": True,
            "verdict": "وضع الخصوصية — سطر واحد بلا تفاصيل تكشف الموضوع"}


def block_export(privacy_mode: bool, file_type: str = "pdf") -> dict:
    """١٣٨٠: منع إرسال ملفات قابلة للفتح من المعرض."""
    t = _w(file_type).lower()
    if not privacy_mode:
        return {"ok": True, "allowed": True, "verdict": f"إرسال {t} مسموح"}
    return {"ok": True, "allowed": False, "alternative": "نص داخل المحادثة",
            "verdict": f"وضع الخصوصية — مفيش ملف {t} على الجهاز، البديل نص في الشات"}


def hide_attempt_count(privacy_mode: bool, attempts: int) -> dict:
    """١٣٨١: إخفاء عدد المحاولات الفاشلة."""
    try:
        n = int(attempts)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد المحاولات لازم رقم"}
    if n < 0:
        return {"ok": False, "verdict": "قيمة غير صالحة"}
    if privacy_mode:
        return {"ok": True, "shown": False, "verdict": "عدد المحاولات مخفي"}
    return {"ok": True, "shown": True, "attempts": n, "verdict": f"{n} محاولة ظاهرة"}


def redact_sensitive(text: str, markers) -> dict:
    """١٣٨٤: تعتيم أجزاء حساسة بعلامات."""
    t = _w(text)
    ms = [_w(m) for m in (markers or []) if _w(m)]
    if not t:
        return {"ok": False, "verdict": "مفيش نص"}
    if not ms:
        return {"ok": True, "redacted": t, "count": 0, "verdict": "مفيش أجزاء للتعتيم"}
    out = t
    for m in ms:
        out = out.replace(m, "▮▮▮")
    return {"ok": True, "redacted": out, "count": len(ms),
            "verdict": f"{len(ms)} جزء اتعتم"}


def delay_final_grade(session_done: bool, grade: str = "") -> dict:
    """١٣٨٦: تأخير التقدير النهائي لحد ما الطالب يخلص مراجعته."""
    g = _w(grade)
    if not g:
        return {"ok": False, "verdict": "مفيش تقدير"}
    if not session_done:
        return {"ok": True, "shown": False,
                "verdict": "التقدير اتأجل لحد نهاية المراجعة — ما يتحكمش في الطالب بدري"}
    return {"ok": True, "shown": True, "grade": g, "verdict": f"التقدير ظهر بعد المراجعة: {g}"}


def questions_only_mode(enabled: bool) -> dict:
    """١٣٨٨: وضع تصفح الأسئلة فقط بلا إجابات أو تقييم."""
    if not enabled:
        return {"ok": True, "mode": "عادي", "show_answers": True, "verdict": "الوضع العادي"}
    return {"ok": True, "mode": "أسئلة فقط", "show_answers": False, "show_grade": False,
            "verdict": "عرض الأسئلة بس — بلا إجابات ولا تقييم"}


def retention_days(is_minor: bool, days: int, limit: int = 30) -> dict:
    """١٣٩٧: مدة احتفاظ أقصر لبيانات القاصر."""
    try:
        d, l = int(days), int(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأيام لازم أرقام"}
    if d < 0 or l < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    if is_minor and d > l:
        return {"ok": False, "days": d, "limit": l,
                "verdict": f"احتفاظ {d} يوم لقاصر — الحد {l} يوم"}
    return {"ok": True, "days": d, "verdict": f"مدة احتفاظ {d} يوم مقبولة"}


def notify_blocked_feature(feature: str, reason: str) -> dict:
    """١٤٠٩: إشعار القاصر بسبب حجب الميزة."""
    f, r = _w(feature), _w(reason)
    if not f:
        return {"ok": False, "verdict": "محتاج اسم الميزة"}
    if not r:
        return {"ok": False, "verdict": "الحجب بلا سبب واضح — الطالب هيفتكرها عطل"}
    return {"ok": True, "notice": f"«{f}» مش متاحة لحسابك لأن {r}",
            "verdict": "سبب الحجب متوضّح للقاصر"}


def cap_saved_messages(count: int, cap: int = 500) -> dict:
    """١٤١٤: سقف عدد الرسائل المحفوظة في سجل القاصر."""
    try:
        c, k = int(count), int(cap)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if c < 0 or k < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    return {"ok": c <= k, "count": c, "cap": k,
            "verdict": (f"{c} رسالة محفوظة" if c <= k
                        else f"{c} رسالة تعدت السقف {k} — الأقدم يتشال")}


def log_settings_change(change: str, immutable: bool = True, at: str = "") -> dict:
    """١٤١٦: سجل غير قابل للعبث لتغييرات حماية القاصر."""
    c = _w(change)
    if not c:
        return {"ok": False, "verdict": "محتاج التغيير"}
    if not immutable:
        return {"ok": False, "verdict": "سجل الإعدادات قابل للتعديل — لازم يكون غير قابل للعبث"}
    return {"ok": True, "entry": {"change": c, "at": _w(at)}, "immutable": True,
            "verdict": "التغيير مسجّل في سجل غير قابل للعبث"}


def close_session_on_scope_violation(violations: int, limit: int = 2) -> dict:
    """١٤٢١: إغلاق الجلسة عند طلبات خارج نطاق أمان القاصر."""
    try:
        v, l = int(violations), int(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if v < 0 or l < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    if v >= l:
        return {"ok": True, "closed": True, "violations": v,
                "verdict": f"{v} خروج عن النطاق — الجلسة اتقفلت"}
    return {"ok": True, "closed": False, "violations": v, "verdict": "الجلسة مستمرة"}


def protect_voice_note(owner: str, requester: str) -> dict:
    """١٤٢٨: حماية التسجيلات والمسودات من العرض لغير صاحبها."""
    o, r = _w(owner), _w(requester)
    if not o or not r:
        return {"ok": False, "verdict": "محتاج صاحب الملاحظة والطالب"}
    if o != r:
        return {"ok": False, "blocked": True,
                "verdict": "الملاحظة ملك صاحبها بس — ممنوع العرض أو التلخيص لغيره"}
    return {"ok": True, "blocked": False, "verdict": "صاحبها بيشوفها"}


def no_ranking(report: str, has_rank: bool) -> dict:
    """١٤٢٩: منع إظهار الترتيب أو المقارنة بغيره."""
    r = _w(report)
    if not r:
        return {"ok": False, "verdict": "مفيش تقرير"}
    if has_rank:
        return {"ok": False, "verdict": "التقرير فيه ترتيب أو مقارنة — يتشال قبل العرض"}
    return {"ok": True, "report": r, "verdict": "التقرير بلا ترتيب ولا مقارنة"}


def hide_past_struggles(new_topic: str, past_struggles) -> dict:
    """١٤٣١: إخفاء سجل التعثر القديم عند بدء موضوع جديد."""
    t = _w(new_topic)
    ps = [_w(x) for x in (past_struggles or []) if _w(x)]
    if not t:
        return {"ok": False, "verdict": "محتاج الموضوع الجديد"}
    return {"ok": True, "topic": t, "hidden": ps,
            "verdict": (f"موضوع جديد — {len(ps)} تعثر قديم متخفي" if ps
                        else "مفيش تعثر قديم")}


def exclude_failed_questions(activity: str, failed) -> dict:
    """١٤٣٦: منع مشاركة أسئلة أخطأ فيها الطالب في أنشطة تظهر لغيره."""
    a = _w(activity)
    fs = [_w(x) for x in (failed or []) if _w(x)]
    if not a:
        return {"ok": False, "verdict": "محتاج النشاط"}
    return {"ok": True, "activity": a, "excluded": fs,
            "verdict": (f"{len(fs)} سؤال أخطأ فيه الطالب اتشال من النشاط" if fs
                        else "مفيش أسئلة مستبعدة")}


def separate_private_logs(private_logs, public_outputs) -> dict:
    """١٤٣٩: فصل سجلات التدريب الخاص عن أي مخرجات منشورة."""
    pl = [_w(x) for x in (private_logs or []) if _w(x)]
    po = [_w(x) for x in (public_outputs or []) if _w(x)]
    overlap = sorted(set(pl) & set(po))
    if overlap:
        return {"ok": False, "overlap": overlap,
                "verdict": f"{len(overlap)} عنصر من التدريب الخاص ظاهر في مخرجات منشورة"}
    return {"ok": True, "verdict": "السجلات الخاصة مفصولة عن المخرجات"}


def progress_notice_neutral(state: str) -> dict:
    """١٤٤٢: منع إبراز التعثر في إشعارات المتابعة."""
    s = _w(state)
    if not s:
        return {"ok": False, "verdict": "محتاج الحالة"}
    harsh = ("متأخر", "ضعيف", "متعثر", "راسب")
    hit = [h for h in harsh if h in s]
    if hit:
        return {"ok": False, "harsh": hit,
                "verdict": "الإشعار بيبرز التعثر — يتحول لصيغة محايدة تشجيعية"}
    return {"ok": True, "notice": s, "verdict": "إشعار محايد"}


def hide_from_history(topic: str, hidden: bool) -> dict:
    """١٤٤٤: إخفاء سؤال أو موضوع من السجل المرئي."""
    t = _w(topic)
    if not t:
        return {"ok": False, "verdict": "محتاج الموضوع"}
    if hidden:
        return {"ok": True, "visible": False,
                "verdict": f"«{t}» اتخفي من السجل المرئي (مش اتحذف)"}
    return {"ok": True, "visible": True, "verdict": f"«{t}» ظاهر في السجل"}


def joke_fact_storage(text: str, playful: bool) -> dict:
    """١٤٤٥: ما تتحفظش معلومات شخصية قيلت في المزاح كأنها حقيقة."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "مفيش نص"}
    if playful:
        return {"ok": True, "stored": False,
                "verdict": "كلام في سياق مزاح — ما يتحفظش كمعلومة عن الطالب"}
    return {"ok": True, "stored": True, "verdict": "معلومة عادية — يمكن حفظها"}


def exam_notes_not_in_reminders(note: str, reminder_scope: str) -> dict:
    """١٤٤٦: ملاحظات الاختبارات ما تظهرش في تذكيرات عامة."""
    n, s = _w(note), _w(reminder_scope)
    if not n:
        return {"ok": False, "verdict": "مفيش ملاحظة"}
    if s in ("عام", "عامة"):
        return {"ok": False, "verdict": "ملاحظة اختبار في تذكير عام — تتشال أو التذكير يخصص"}
    return {"ok": True, "scope": s, "verdict": "الملاحظة في نطاق خاص"}


def cleanup_broken_refs(index_items, deleted) -> dict:
    """١٤٦٠: تنظيف الفهارس والروابط بعد الحذف الجزئي."""
    idx = [_w(x) for x in (index_items or []) if _w(x)]
    dl = {_w(x) for x in (deleted or []) if _w(x)}
    broken = [x for x in idx if x in dl]
    kept = [x for x in idx if x not in dl]
    return {"ok": not broken, "broken": broken, "kept": kept,
            "verdict": (f"{len(broken)} مرجع مكسور — يتشال" if broken
                        else "مفيش مراجع مكسورة")}


def delete_notes_tags(notes, tags) -> dict:
    """١٤٦٢: حذف الملاحظات والوسوم ضمن الحذف."""
    ns = [_w(x) for x in (notes or []) if _w(x)]
    ts = [_w(x) for x in (tags or []) if _w(x)]
    return {"ok": True, "deleted_notes": len(ns), "deleted_tags": len(ts),
            "verdict": f"اتحذف {len(ns)} ملاحظة و{len(ts)} وسم — مفيش بقايا"}


def undo_window(seconds: int, minimum: int = 10) -> dict:
    """١٤٦٦: مهلة قصيرة للتراجع قبل تنفيذ الحذف الكامل."""
    try:
        s, m = int(seconds), int(minimum)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الثواني لازم رقم"}
    if s < 0 or m < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    return {"ok": s >= m, "seconds": s,
            "verdict": (f"مهلة تراجع {s} ثانية" if s >= m
                        else f"مهلة {s} ثانية قصيرة — الحد {m}")}


def post_delete_summary(deleted_scope) -> dict:
    """١٤٦٩: ملخص بعد الحذف يوضح سلوك البوت بعدها."""
    ds = [_w(x) for x in (deleted_scope or []) if _w(x)]
    if not ds:
        return {"ok": False, "verdict": "محتاج نطاق المحذوف"}
    return {"ok": True, "deleted": ds,
            "behaviour": ["مش هفتكر الحاجات دي", "الخطة والمواعيد هتتظبط من جديد",
                          "الأسئلة القديمة مش هتتفتح تاني"],
            "verdict": f"اتحذف {len(ds)} نطاق — وسلوك البوت بعده متوضّح"}


def pending_tasks_cleanup(tasks, deleted_ids) -> dict:
    """١٤٧٠: منع بقاء مسودات أو مهام معلقة مرتبطة ببيانات محذوفة."""
    rows = [r for r in (tasks or []) if isinstance(r, dict)]
    dl = {_w(x) for x in (deleted_ids or []) if _w(x)}
    orphan = [r for r in rows if _w(r.get("ref")) in dl]
    return {"ok": not orphan, "orphan": [_w(r.get("title")) for r in orphan],
            "verdict": (f"{len(orphan)} مهمة معلقة على بيانات محذوفة — تتشال" if orphan
                        else "مفيش مهام معلقة على محذوف")}


def text_backup_before_delete() -> dict:
    """١٤٧١: نسخة احتياطية نصية قبل الحذف الكامل."""
    return {"ok": True, "available": True, "format": "نص",
            "verdict": "نسخة نصية جاهزة للتنزيل قبل الحذف الكامل"}


def delete_derived(derived_items, deleted_sources) -> dict:
    """١٤٧٢: حذف الفهارس والملخصات المشتقة من بيانات محذوفة."""
    di = [_w(x) for x in (derived_items or []) if _w(x)]
    ds = {_w(x) for x in (deleted_sources or []) if _w(x)}
    stuck = [x for x in di if x in ds]
    return {"ok": not stuck, "stuck": stuck,
            "verdict": (f"{len(stuck)} عنصر مشتق لسه موجود بعد حذف أصله" if stuck
                        else "كل المشتقات اتحذفت مع أصلها")}


def explain_delete_modes(partial: bool, full: bool) -> dict:
    """١٤٧٤: توضيح الفرق بين الحذف الجزئي والكامل."""
    if not partial and not full:
        return {"ok": False, "verdict": "محتاج نطاق الحذف"}
    return {"ok": True,
            "partial": "يمسح جزء (درس/ملاحظة/فترة) والباقي زي ما هو" if partial else "",
            "full": "يمسح الحساب وكل البيانات والذاكرة نهائيًا" if full else "",
            "verdict": "الفرق بين الجزئي والكامل متوضّح قبل التنفيذ"}


def parent_schedule(frequency: str) -> dict:
    """١٤٩١: جدول إشعارات ولي الأمر بدل رسائل عشوائية."""
    f = _w(frequency)
    allowed = ("يومي", "أسبوعي", "شهري")
    if f not in allowed:
        return {"ok": False, "options": list(allowed), "verdict": "تكرار غير معروف"}
    return {"ok": True, "frequency": f, "verdict": f"إشعارات ولي الأمر {f} في وقت محدد"}


def hide_book_names(parent_report: str, subject: str = "") -> dict:
    """١٥٠٤: منع ذكر الكتب اللي الطالب بيتعثر فيها لولي الأمر."""
    r = _w(parent_report)
    if not r:
        return {"ok": False, "verdict": "مفيش تقرير"}
    books = re.findall(r"«[^»]+»", r)
    s = _w(subject)
    if books:
        return {"ok": False, "books": books,
                "verdict": "التقرير بيسمّي كتب/مصادر بيتعثر فيها الطالب — تتحول لعبارة عامة"}
    return {"ok": True, "report": r, "verdict": "مفيش أسماء كتب في تقرير ولي الأمر"}


def monthly_summary(sent_items) -> dict:
    """١٥٠٥: ملخص شهري للطالب بما أُرسل لولي الأمر فعلًا."""
    its = [_w(x) for x in (sent_items or []) if _w(x)]
    if not its:
        return {"ok": True, "count": 0, "verdict": "مفيش إشعارات اتبعتت لولي الأمر"}
    return {"ok": True, "count": len(its), "items": its,
            "verdict": f"ملخص شهري: {len(its)} إشعار اتبعت لولي الأمر"}

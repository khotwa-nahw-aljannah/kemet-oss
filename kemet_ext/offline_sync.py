"""الأوفلاين والمزامنة وتوفير البيانات (gemini 10، ٤٠ بندًا): تصدير خفيف، تحميل مسبق مجدول،
فلترة الصعوبة، استبعاد المحلول، ترتيب الرفع بوقت الحل، دمج تغييرات الجدول، تنظيف المؤقت،
درجات مؤجلة، تبديل الشبكة بأمان، أولويات التحديث، تعارضات النسخ (الأكمل/الأطول/المصحح)،
دفعات التعارض، الافتراض الآمن، تقليل الرسائل، مقارنة وضع التوفير، عداد الباقة،
وتخفيف الرسائل للجهاز الضعيف.

القاعدة: ما يضيعش شغل الطالب، وما يتكتبش فوق نسخة مصححة، والافتراض الآمن يتقال صريح.
"""
from __future__ import annotations

import re


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def _lst(v) -> list:
    return [_w(x) for x in (v or []) if _w(x)]


def export_bank_compact(questions, formatted: bool = False) -> dict:
    """١٠٦٥: تصدير بنك الأسئلة كنص مضغوط بلا تنسيق ثقيل."""
    qs = _lst(questions)
    if not qs:
        return {"ok": False, "verdict": "مفيش أسئلة للتصدير"}
    if formatted:
        return {"ok": False, "count": len(qs),
                "verdict": "التصدير فيه تنسيق ثقيل — يبطئ التحميل ويستهلك بيانات"}
    return {"ok": True, "count": len(qs), "lines": [f"{i + 1}. {q}" for i, q in enumerate(qs)],
            "verdict": f"{len(qs)} سؤال كنص مضغوط"}


def schedule_prefetch(hour: int, minutes: int = 30) -> dict:
    """١٠٦٨: جدولة تحميل مسبق في وقت محدد."""
    try:
        h, m = int(hour), int(minutes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الساعة والدقايق أرقام"}
    if not 0 <= h <= 23 or not 1 <= m <= 120:
        return {"ok": False, "verdict": "وقت غير صالح"}
    return {"ok": True, "at": f"{h:02d}:00", "window_minutes": m,
            "verdict": f"تحميل مسبق مجدول {h:02d}:00 لمدة {m} دقيقة"}


def difficulty_filter(student_level: str, question_level: str) -> dict:
    """١٠٧٣: اختيار مستوى الصعوبة قبل تنزيل الحزمة."""
    order = {"سهل": 1, "متوسط": 2, "صعب": 3}
    s, q = _w(student_level), _w(question_level)
    if s not in order or q not in order:
        return {"ok": False, "levels": list(order), "verdict": "مستوى غير معروف"}
    return {"ok": order[q] <= order[s] + 1, "student": s, "question": q,
            "verdict": (f"سؤال {q} مناسب لمستوى {s}" if order[q] <= order[s] + 1
                        else f"سؤال {q} فوق مستوى {s} — يتأجل")}


def include_evidence(pack: dict, evidence) -> dict:
    """١٠٧٦: شواهد وأدلة الدرس ضمن الحزمة."""
    if not isinstance(pack, dict) or not pack:
        return {"ok": False, "verdict": "مفيش حزمة"}
    ev = _lst(evidence)
    if not ev:
        return {"ok": False, "verdict": "الحزمة بلا شواهد — الطالب محتاجها أوفلاين"}
    return {"ok": True, "pack": sorted(pack), "evidence": len(ev),
            "verdict": f"{len(ev)} شاهد مضمّن في الحزمة"}


def exclude_solved(questions, solved) -> dict:
    """١٠٧٧: استبعاد الأسئلة المحلولة من التحميل."""
    qs = _lst(questions)
    sv = {_w(x) for x in (solved or []) if _w(x)}
    if not qs:
        return {"ok": False, "verdict": "مفيش أسئلة"}
    keep = [q for q in qs if q not in sv]
    return {"ok": True, "keep": keep, "excluded": len(qs) - len(keep),
            "verdict": f"{len(keep)} سؤال جديد و{len(qs) - len(keep)} محلول مستبعد"}


def order_uploads_by_time(answers) -> dict:
    """١١٠٢: ترتيب الإجابات المرفوعة حسب وقت حلها."""
    rows = [r for r in (answers or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش إجابات للرفع"}
    bad = [i + 1 for i, r in enumerate(rows) if r.get("solved_at") in (None, "")]
    if bad:
        return {"ok": False, "missing": bad,
                "verdict": f"{len(bad)} إجابة بلا وقت حل — الترتيب مش مضمون"}
    ordered = sorted(rows, key=lambda r: r["solved_at"])
    return {"ok": True, "order": [_w(r.get("id")) for r in ordered],
            "verdict": "الرفع بترتيب وقت الحل مش ترتيب الوصول"}


def merge_schedule_changes(local, remote) -> dict:
    """١١٠٥: مزامنة تغييرات جدول المراجعة بلا إهدار."""
    l = [r for r in (local or []) if isinstance(r, dict)]
    r_ = [r for r in (remote or []) if isinstance(r, dict)]
    if not l and not r_:
        return {"ok": False, "verdict": "مفيش تغييرات"}
    changed = [x for x in l if _w(x.get("id")) in {_w(y.get("id")) for y in r_}]
    only_local = [x for x in l if _w(x.get("id")) not in {_w(y.get("id")) for y in r_}]
    return {"ok": True, "changed": len(changed), "only_local": len(only_local),
            "verdict": f"{len(changed)} تغيير مشترك و{len(only_local)} محلي بس محفوظ"}


def cleanup_temp(remaining) -> dict:
    """١١٠٦: تنظيف العناصر المؤقتة بعد نجاح المزامنة."""
    rs = _lst(remaining)
    if not rs:
        return {"ok": True, "cleaned": True, "verdict": "مفيش بقايا مؤقتة — التنظيف تم"}
    return {"ok": False, "remaining": rs,
            "verdict": f"{len(rs)} عنصر مؤقت لسه محتل مساحة بعد المزامنة"}


def sync_deferred_grades(grades) -> dict:
    """١١٠٨: مزامنة درجات الاختبارات الذاتية المؤجلة."""
    rows = [r for r in (grades or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": True, "count": 0, "verdict": "مفيش درجات مؤجلة"}
    bad = [i + 1 for i, r in enumerate(rows) if r.get("score") in (None, "")]
    if bad:
        return {"ok": False, "missing": bad,
                "verdict": f"{len(bad)} نتيجة بلا درجة — ما تترفعش كأنها صفر"}
    return {"ok": True, "count": len(rows),
            "verdict": f"{len(rows)} نتيجة أوفلاين هتتزامن"}


def related_questions_after_sync(rule_id: str, available) -> dict:
    """١١١٥: أسئلة جديدة على نفس القاعدة بعد عودة النت."""
    r = _w(rule_id)
    rows = [r_ for r_ in (available or []) if isinstance(r_, dict)]
    if not r:
        return {"ok": False, "verdict": "محتاج القاعدة"}
    hit = [x for x in rows if _w(x.get("rule")) == r]
    return {"ok": bool(hit), "questions": hit,
            "verdict": (f"{len(hit)} سؤال على نفس القاعدة" if hit
                        else "مفيش أسئلة جديدة على القاعدة دي")}


def network_switch_safe(transferring: bool, network_changed: bool) -> dict:
    """١١١٦: تبدّل الشبكة أثناء المزامنة."""
    if not transferring:
        return {"ok": True, "safe": True, "verdict": "مفيش نقل جاري"}
    if network_changed:
        return {"ok": False, "safe": False,
                "verdict": "الشبكة اتغيرت وسط النقل — النقل يتوقف ويستكمل من آخر جزء"}
    return {"ok": True, "safe": True, "verdict": "النقل مستمر على نفس الشبكة"}


def priority_updates(updates) -> dict:
    """١١١٧: تحديثات الدروس القريبة أولًا."""
    rows = [r for r in (updates or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش تحديثات"}
    ordered = sorted(rows, key=lambda r: r.get("days_until") if r.get("days_until") is not None else 999)
    return {"ok": True, "order": [_w(r.get("lesson")) for r in ordered],
            "verdict": f"الأقرب أولًا: {_w(ordered[0].get('lesson'))}"}


def pause_sync(requested: bool, urgent_use: bool = False) -> dict:
    """١١١٨: إيقاف المزامنة مؤقتًا عند الحاجة."""
    if requested or urgent_use:
        return {"ok": True, "paused": True,
                "verdict": "المزامنة اتوقفت مؤقتًا — الشغل محفوظ ويتستكمل بعدين"}
    return {"ok": True, "paused": False, "verdict": "المزامنة شغالة"}


def notify_schedule_changes(changes) -> dict:
    """١١٢٠: تنبيه تغييرات مواعيد المراجعة."""
    cs = [r for r in (changes or []) if isinstance(r, dict)]
    if not cs:
        return {"ok": True, "count": 0, "verdict": "مفيش تغييرات في المواعيد"}
    lines = [f"{_w(c.get('lesson'))}: {_w(c.get('from'))} → {_w(c.get('to'))}" for c in cs]
    return {"ok": True, "count": len(cs), "lines": lines,
            "verdict": f"{len(cs)} تغيير موعد اتبلّغ بيه"}


def prefer_complete(versions) -> dict:
    """١١٢٥: عند تساوي التوقيت، الأكثر اكتمالًا هي اللي تتحفظ."""
    rows = [r for r in (versions or []) if isinstance(r, dict)]
    if len(rows) < 2:
        return {"ok": False, "verdict": "محتاج نسختين على الأقل"}
    best = max(rows, key=lambda r: len(_w(r.get("text"))))
    drafts = [r for r in rows if r.get("draft")]
    return {"ok": True, "chosen": _w(best.get("id")), "drafts": len(drafts),
            "verdict": f"اتحفظت النسخة الأكمل ({_w(best.get('id'))}) مش المسودة"}


def protect_long_note(local: dict, remote: dict) -> dict:
    """١١٢٧: حماية الملاحظة الطويلة من الحذف عند التعارض."""
    if not isinstance(local, dict) or not isinstance(remote, dict):
        return {"ok": False, "verdict": "محتاج النسختين"}
    l, r = _w(local.get("text")), _w(remote.get("text"))
    if not l and not r:
        return {"ok": False, "verdict": "النسختين فاضيين"}
    keep, drop = (local, remote) if len(l) >= len(r) else (remote, local)
    return {"ok": True, "kept": _w(keep.get("text"))[:60], "dropped_len": len(_w(drop.get("text"))),
            "verdict": "الأطول اتحفظت — الشرح الطويل مش هيتحذف"}


def resolve_priority_conflict(lesson_a: dict, lesson_b: dict) -> dict:
    """١١٢٨: تعارض الأولويات — الأقرب موعدًا أولًا."""
    if not isinstance(lesson_a, dict) or not isinstance(lesson_b, dict):
        return {"ok": False, "verdict": "محتاج الدرسين"}
    try:
        da = float(lesson_a.get("days_until"))
        db = float(lesson_b.get("days_until"))
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأيام لازم أرقام"}
    first = lesson_a if da <= db else lesson_b
    return {"ok": True, "first": _w(first.get("lesson")),
            "verdict": f"يبدأ بـ{_w(first.get('lesson'))} لأنه الأقرب"}


def apply_to_similar(choice: str, similar_items) -> dict:
    """١١٣٠: تطبيق الاختيار على الأسئلة المشابهة."""
    c = _w(choice)
    items = _lst(similar_items)
    if not c:
        return {"ok": False, "verdict": "محتاج الاختيار"}
    if not items:
        return {"ok": True, "applied": 0, "verdict": "مفيش أسئلة مشابهة"}
    return {"ok": True, "applied": len(items), "choice": c,
            "verdict": f"«{c}» اتطبق على {len(items)} سؤال مشابه"}


def merge_conflict_notes(first: str, second: str) -> dict:
    """١١٣٤: دمج تعديلين متعارضين في بندين واضحين."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج التعديلين"}
    if a == b:
        return {"ok": True, "merged": a, "verdict": "التعديلين متطابقين"}
    return {"ok": True, "merged": f"{a} | {b}", "items": [a, b],
            "verdict": "التعديلين اتحفظوا كبندين منفصلين مش واحد اتلغى"}


def defer_non_urgent(conflict: dict, session_active: bool) -> dict:
    """١١٣٥: تأجيل التعارض غير العاجل لنهاية الجلسة."""
    if not isinstance(conflict, dict) or not conflict:
        return {"ok": False, "verdict": "مفيش تعارض"}
    urgent = bool(conflict.get("urgent"))
    if session_active and not urgent:
        return {"ok": True, "deferred": True,
                "verdict": "التعارض اتأجل لآخر الجلسة — ما يقطعش التركيز"}
    return {"ok": True, "deferred": False,
            "verdict": ("التعارض عاجل — يتعرض دلوقتي" if urgent else "مفيش جلسة شغالة")}


def protect_corrected(corrected: dict, newer_uncorrected: dict) -> dict:
    """١١٣٩: ما تتكتبش نسخة أوفلاين غير مصححة فوق نسخة مصححة."""
    if not corrected or not newer_uncorrected:
        return {"ok": False, "verdict": "محتاج النسختين"}
    if not corrected.get("corrected"):
        return {"ok": True, "blocked": False, "verdict": "مفيش نسخة مصححة — التحديث يمشي"}
    return {"ok": True, "blocked": True, "keep": _w(corrected.get("text")),
            "verdict": "النسخة المصححة محمية — النسخة الأحدث غير المصححة تتخزن للمراجعة"}


def match_connection_state(quality: str) -> dict:
    """١١٤٢: مطابقة التعارض مع حالة الاتصال."""
    q = _w(quality)
    if q not in ("قوي", "متوسط", "ضعيف"):
        return {"ok": False, "levels": ["قوي", "متوسط", "ضعيف"], "verdict": "حالة اتصال غير معروفة"}
    if q == "ضعيف":
        return {"ok": True, "show_now": False,
                "verdict": "الاتصال ضعيف — عرض التعارض يتأجل للتنفيذ"}
    return {"ok": True, "show_now": True, "verdict": f"الاتصال {q} — التعارض يتعرض عادي"}


def highlight_final_diff(first: str, second: str) -> dict:
    """١١٤٤: إبراز الفارق في الناتج النهائي فقط."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج الإجابتين"}
    if a == b:
        return {"ok": True, "same": True, "verdict": "الناتج واحد — مفيش فارق يعرض"}
    return {"ok": True, "same": False, "first": a, "second": b,
            "verdict": f"الفارق في الناتج: «{a}» مقابل «{b}»"}


def backup_before_resolve(text: str) -> dict:
    """١١٤٦: نسخة احتياطية نصية قبل تطبيق أي حل."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "مفيش نص يتحفظ"}
    return {"ok": True, "backup": t, "restorable": True,
            "verdict": "نسخة احتياطية اتحفظت قبل الحل — يمكن الرجوع"}


def register_difference(formal: str, colloquial: str) -> dict:
    """١١٤٧: اختلاف الصياغة بين الفصحى والعامية — مش تعارض."""
    f, c = _w(formal), _w(colloquial)
    if not f or not c:
        return {"ok": False, "verdict": "محتاج الصياغتين"}
    if f == c:
        return {"ok": True, "conflict": False, "verdict": "نفس الصياغة"}
    return {"ok": True, "conflict": False, "pair": [f, c],
            "verdict": "اختلاف أسلوب (فصحى/عامية) مش تعارض في المعنى"}


def batch_conflicts(conflicts) -> dict:
    """١١٤٩: تجميع تعارضات نفس الدرس في دفعة."""
    rows = [r for r in (conflicts or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": True, "batches": {}, "verdict": "مفيش تعارضات"}
    by_lesson = {}
    for r in rows:
        by_lesson.setdefault(_w(r.get("lesson")) or "غير محدد", []).append(_w(r.get("item")))
    return {"ok": True, "batches": by_lesson,
            "verdict": f"{len(rows)} تعارض في {len(by_lesson)} دفعة"}


def safe_default(no_reply: bool, default: str = "احتفظ بالنسختين") -> dict:
    """١١٥٠: افتراض آمن لو الطالب ما ردّش."""
    d = _w(default)
    if not d:
        return {"ok": False, "verdict": "محتاج الافتراض الآمن"}
    if not no_reply:
        return {"ok": True, "applied": False, "verdict": "الطالب ردّ — مفيش افتراض"}
    return {"ok": True, "applied": True, "default": d,
            "verdict": f"ما ردّش — الافتراض الآمن: {d} (بلا حذف)"}


def dedupe_prompts(shown, next_prompt: str) -> dict:
    """١١٦١: تقليل تكرار القوائم والتعليمات."""
    sh = {_w(x) for x in (shown or []) if _w(x)}
    n = _w(next_prompt)
    if not n:
        return {"ok": False, "verdict": "مفيش طلب"}
    return {"ok": n not in sh, "repeat": n in sh,
            "verdict": ("الطلب اتكرر — اختصره" if n in sh else "طلب جديد")}


def batch_requests(requests) -> dict:
    """١١٦٥: تجميع عدة أسئلة قصيرة في طلب واحد."""
    rs = _lst(requests)
    if not rs:
        return {"ok": False, "verdict": "مفيش طلبات"}
    if len(rs) == 1:
        return {"ok": True, "batch": rs, "saved": 0, "verdict": "طلب واحد"}
    return {"ok": True, "batch": rs, "saved": len(rs) - 1,
            "verdict": f"{len(rs)} طلبات اتجمعوا في واحد — وفرت {len(rs) - 1} رسالة"}


def savings_comparison(normal_bytes: int, saver_bytes: int) -> dict:
    """١١٦٧: مقارنة سريعة بين وضع التوفير والوضع العادي."""
    try:
        n, s = int(normal_bytes), int(saver_bytes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الحجوم لازم أرقام"}
    if n <= 0 or s < 0 or s > n:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    saved = n - s
    return {"ok": True, "saved_bytes": saved, "percent": round(saved / n * 100),
            "verdict": f"وضع التوفير بيوفر {round(saved / n * 100)}% من البيانات"}


def light_text_alternative(request: str, heavy: bool = True) -> dict:
    """١١٦٩: بديل نصي خفيف لأي طلب تقيل."""
    r = _w(request)
    if not r:
        return {"ok": False, "verdict": "محتاج الطلب"}
    if not heavy:
        return {"ok": True, "light": False, "verdict": "الطلب خفيف أصلًا"}
    return {"ok": True, "light": True, "alternative": f"ملخص نصي قصير لـ«{r}» بدل الملف الكامل",
            "verdict": "بديل خفيف معروض"}


def reset_counter(renewal: bool, used_bytes: int = 0) -> dict:
    """١١٧٠: تصفير عداد الاستهلاك عند تجديد الباقة."""
    if not renewal:
        return {"ok": True, "reset": False, "used": used_bytes,
                "verdict": "مفيش تجديد — العداد زي ما هو"}
    return {"ok": True, "reset": True, "used": 0, "previous": used_bytes,
            "verdict": "العداد اتصفّر مع تجديد الباقة"}


def avoid_repeat_explanation(topic: str, explained_topics) -> dict:
    """١١٧٧: تجنب تكرار شرح نفس القاعدة في الجلسة."""
    t = _w(topic)
    ex = {_w(x) for x in (explained_topics or []) if _w(x)}
    if not t:
        return {"ok": False, "verdict": "محتاج القاعدة"}
    if t in ex:
        return {"ok": True, "repeat": True,
                "verdict": f"«{t}» اتشرحت في الجلسة — نكتفي بتذكير سطر واحد"}
    return {"ok": True, "repeat": False, "verdict": "أول شرح للقاعدة في الجلسة"}


def avoid_heavy_visuals(device_class: str) -> dict:
    """١١٨٦: تجنب العناصر البصرية الثقيلة على جهاز ضعيف."""
    d = _w(device_class)
    if d not in ("ضعيف", "متوسط", "قوي"):
        return {"ok": False, "classes": ["ضعيف", "متوسط", "قوي"], "verdict": "فئة جهاز غير معروفة"}
    return {"ok": True, "avoid_visuals": d == "ضعيف", "class": d,
            "verdict": ("الجهاز ضعيف — نص بس بلا صور أو تأثيرات" if d == "ضعيف"
                        else f"الجهاز {d} — العناصر البصرية مسموحة")}


def split_messages(messages, delay_seconds: int = 2) -> dict:
    """١١٨٧: إرسال الردود المقسّمة بفاصل مريح للجهاز."""
    ms = _lst(messages)
    try:
        d = int(delay_seconds)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الفاصل لازم رقم"}
    if not ms:
        return {"ok": False, "verdict": "مفيش رسائل"}
    if d < 1:
        return {"ok": False, "verdict": "الفاصل لازم ثانية على الأقل"}
    return {"ok": True, "parts": len(ms), "delay": d,
            "verdict": f"{len(ms)} رسالة بفاصل {d} ثانية"}


def reminder_throttle(count: int, hours: float, limit: int = 2) -> dict:
    """١١٨٩: تجنب التذكيرات المتكررة لنفس المهمة."""
    try:
        c, h, l = int(count), float(hours), int(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if c < 0 or h <= 0 or l < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    rate = c / h
    return {"ok": rate <= l, "rate": round(rate, 2),
            "verdict": (f"{c} تنبيه في {h} ساعة — أكتر من {l}، يهدّي"
                        if rate > l else f"معدل التذكير مقبول ({c} في {h} ساعة)")}


def session_question_limit(count: int, limit: int = 30) -> dict:
    """١١٩٢: تحديد عدد الأسئلة في الجلسة لإجهاد الجهاز والذهن."""
    try:
        c, l = int(count), int(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if c < 0 or l < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    return {"ok": c <= l, "count": c, "limit": l,
            "verdict": (f"{c} سؤال في الجلسة — مناسب" if c <= l
                        else f"{c} سؤال تعدى حد {l} — اقفل الجلسة بخلاصة")}


def light_text_for_complex_rule(text: str, sentences: int, limit: int = 4) -> dict:
    """١٢٠٣: صياغة نصية خفيفة لقاعدة مركبة."""
    t = _w(text)
    try:
        s, l = int(sentences), int(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الجمل لازم رقم"}
    if not t:
        return {"ok": False, "verdict": "محتاج النص"}
    return {"ok": s <= l, "sentences": s,
            "verdict": (f"القاعدة في {s} جملة — مقروءة" if s <= l
                        else f"{s} جملة متشابكة — قسمها لخطوات مرقمة")}


def symbols_in_lists(items) -> dict:
    """١٢٠٨: أرقام ورموز واضحة في القوائم المحدودة."""
    its = _lst(items)
    if not its:
        return {"ok": False, "verdict": "مفيش عناصر"}
    long_items = [x for x in its if len(x.split()) > 8]
    return {"ok": not long_items, "numbered": [f"{i + 1}. {x}" for i, x in enumerate(its)],
            "long_items": long_items,
            "verdict": (f"{len(long_items)} عنصر طويل — اختصره" if long_items
                        else f"{len(its)} عنصر مرقّم قصير")}


def one_line_summary(session: str) -> dict:
    """١٢٠٩: ملخص ختامي من سطر واحد بعد جلسة طويلة."""
    s = _w(session)
    if not s:
        return {"ok": False, "verdict": "مفيش جلسة"}
    words = s.split()
    return {"ok": True, "summary": " ".join(words[:12]) + ("…" if len(words) > 12 else ""),
            "verdict": "خلاصة سطر واحد جاهزة"}

"""جلسة الامتحان المحاكي: تمهيد، مؤقت، وتيرة، مراجعة قبل التسليم، وسجل المحاولات.

بنود دفعة ٧ (medium): ٦١٦، ٦١٩، ٦٢١–٦٢٣، ٦٢٥، ٦٢٩، ٦٣٢، ٦٣٥–٦٣٧، ٦٤١، ٦٤٣، ٦٤٨، ٦٥١، ٦٥٢.
كل الدوال حتمية وبترجّع نص عربي جاهز للعرض.
"""
from __future__ import annotations

# ---------------------------------------------------------------- ٦١٦ التمهيد

def warmup_plan(question_count: int, total_marks: float, styles, seconds: int = 120) -> dict:
    """شاشة تمهيد دقيقتين قبل العداد، بزر بدء فوري (البند ٦١٦)."""
    styles = list(styles or [])
    return {"seconds": seconds, "skip_button": True,
            "lines": [f"عدد الأسئلة: {question_count}",
                      f"الدرجة الكلية: {total_marks:g}",
                      "نمط الأسئلة: " + ("، ".join(styles) if styles else "مش محدد")],
            "verdict": f"تمهيد {seconds} ثانية بعدد الأسئلة والدرجات والنمط، والبدء الفوري متاح"}


# ---------------------------------------------------------------- ٦١٩ ترتيب المراجعة

def review_order(items) -> dict:
    """المراجعة تبدأ بالأعلى درجة وبالفارق الأكبر عن النموذج (البند ٦١٩)."""
    rows = sorted(items or [],
                  key=lambda i: (-float(i.get("weight") or 0), -float(i.get("gap") or 0)))
    return {"order": [i.get("id") or i.get("question") for i in rows],
            "verdict": "الترتيب: " + "، ".join(str(i.get("id") or i.get("question"))
                                              for i in rows[:5]) if rows else "مفيش أسئلة"}


# ---------------------------------------------------------------- ٦٢١ سبب الترك

SKIP_REASONS = ("نسيان قاعدة", "صعوبة الصياغة", "نقص وقت", "مفيش فكرة")


def skip_reasons() -> dict:
    return {"reasons": list(SKIP_REASONS),
            "verdict": f"{len(SKIP_REASONS)} أسباب جاهزة للاختيار السريع"}


def tag_skipped(questions, tags: dict) -> dict:
    """كل سؤال متروك ليه سبب مخزّن لخطة المراجعة (البند ٦٢١)."""
    rows, missing, invalid = [], [], []
    for qid in questions or []:
        reason = tags.get(qid)
        if reason is None:
            missing.append(qid)
        elif reason not in SKIP_REASONS:
            invalid.append(qid)
        else:
            rows.append({"question": qid, "reason": reason})
    if missing or invalid:
        parts = []
        if missing:
            parts.append("من غير سبب: " + "، ".join(str(m) for m in missing))
        if invalid:
            parts.append("سبب غير معروف: " + "، ".join(str(i) for i in invalid))
        return {"ok": False, "rows": rows, "verdict": "؛ ".join(parts)}
    return {"ok": True, "rows": rows,
            "verdict": f"كل الأسئلة المتروكة ({len(rows)}) ليها سبب"}


# ---------------------------------------------------------------- ٦٢٢ سرعة الفروع

def branch_speed(records) -> dict:
    """متوسط زمن الإجابة لكل فرع، والأبطأ بيتحدد (البند ٦٢٢)."""
    buckets: dict[str, list[float]] = {}
    for row in records or []:
        branch = str(row.get("branch") or "غير محدد")
        buckets.setdefault(branch, []).append(float(row.get("seconds") or 0))
    table = {b: round(sum(v) / len(v), 1) for b, v in buckets.items() if v}
    if not table:
        return {"table": {}, "slowest": None, "verdict": "مفيش سجل كافي"}
    slowest = max(table, key=lambda b: table[b])
    return {"table": table, "slowest": slowest,
            "verdict": f"أبطأ فرع: {slowest} ({table[slowest]:g} ثانية في المتوسط)"}


# ---------------------------------------------------------------- ٦٢٣ مراجعة قبل التسليم

def review_window(total_seconds: int, minutes: int = 10) -> dict:
    """شارة بآخر عشر دقايق للمراجعة قبل التسليم (البند ٦٢٣)."""
    window = min(minutes * 60, int(total_seconds))
    if window < 60:
        return {"badge": False, "seconds": window,
                "verdict": "الوقت أقل من دقيقة — مفيش نافذة مراجعة، التسليم فوري"}
    return {"badge": True, "seconds": window,
            "verdict": f"خصّص آخر {window // 60} دقيقة لمراجعة الإجابات قبل التسليم"}


def recently_edited(edits) -> dict:
    """قائمة سريعة بالأسئلة اللي اتعدلت للتأكد منها (البند ٦٢٣)."""
    rows = sorted(edits or [], key=lambda e: -float(e.get("at") or 0))
    ids = [r.get("question") for r in rows]
    return {"questions": ids,
            "verdict": (f"{len(ids)} سؤال اتعدل — راجعه: " + "، ".join(str(i) for i in ids[:5]))
                       if ids else "مفيش تعديلات تستاهل مراجعة"}


# ---------------------------------------------------------------- ٦٢٥ الإيقاف المؤقت

def pause_on_blur(idle_seconds: float, threshold: float = 20.0,
                  pause_total: float = 0.0) -> dict:
    """فقدان التركيز بيوقف العداد، والعودة بترجع العد مع تسجيل مدة التوقف (البند ٦٢٥)."""
    if idle_seconds >= threshold:
        return {"state": "متوقف", "add_pause": round(idle_seconds, 1),
                "pause_total": round(pause_total + idle_seconds, 1),
                "verdict": f"النافذة مش نشطة {idle_seconds:g} ثانية — العداد وقف مؤقتًا"}
    return {"state": "شغال", "add_pause": 0.0, "pause_total": round(pause_total, 1),
            "verdict": "الطالب نشط — العداد ماشي"}


# ---------------------------------------------------------------- ٦٢٩–٦٣٢ الوقت

PER_QUESTION_MINUTES = {"اختيار": 1.0, "قصير": 3.0, "مقالي": 7.0, "مسألة": 6.0}


def estimate_duration(questions) -> dict:
    """الزمن التقديري قبل البدء حسب عدد الأسئلة ونوعها (البند ٦٢٩)."""
    total = 0.0
    unknown = []
    for q in questions or []:
        kind = str(q.get("kind") or "")
        minutes = PER_QUESTION_MINUTES.get(kind)
        if minutes is None:
            unknown.append(kind or "غير محدد")
            minutes = 4.0
        total += minutes
    return {"minutes": round(total, 1), "unknown_kinds": unknown,
            "verdict": f"الزمن التقديري {round(total, 1):g} دقيقة"}


def image_extra_time(questions, extra_seconds: int = 45) -> dict:
    """الأسئلة اللي فيها صورة أو رسم ليه هامش وقت إضافي معلن (البند ٦٣٢)."""
    extra = 0
    for q in questions or []:
        if q.get("has_figure"):
            extra += extra_seconds
    return {"extra_seconds": extra, "per_question": extra_seconds,
            "verdict": (f"هامش {extra} ثانية لأسئلة الصور والرسوم، وزمن قراءة الشكل محسوب "
                        f"ضمن زمن السؤال") if extra else "مفيش أسئلة برسوم"}


# ---------------------------------------------------------------- ٦٣٥–٦٣٧ المؤقت والترتيب

def final_countdown(remaining_seconds: int) -> dict:
    """آخر ٣٠ ثانية: عداد واضح وتنبيه بإغلاق الكلمة الحالية (البند ٦٣٥)."""
    if remaining_seconds <= 0:
        return {"show": False, "auto_submit": True, "verdict": "الوقت خلص — تسليم تلقائي"}
    if remaining_seconds <= 30:
        return {"show": True, "remaining": remaining_seconds, "auto_submit": False,
                "verdict": f"باقي {remaining_seconds} ثانية — اقفل الكلمة الحالية، التسليم التلقائي قريب"}
    return {"show": False, "remaining": remaining_seconds, "auto_submit": False,
            "verdict": f"باقي {remaining_seconds} ثانية — مفيش تنبيه لسه"}


DIFFICULTY = {"سهل": 1, "متوسط": 2, "صعب": 3}


def display_order(questions, mode: str = "أصلي") -> dict:
    """ترتيب العرض حسب الصعوبة مع الحفاظ على رقم السؤال الأصلي (البند ٦٣٦)."""
    rows = [dict(q, number=q.get("number") or i + 1) for i, q in enumerate(questions or [])]
    if mode == "تصاعدي":
        rows.sort(key=lambda q: DIFFICULTY.get(str(q.get("difficulty")), 2))
    elif mode != "أصلي":
        return {"rows": rows, "mode": "أصلي",
                "verdict": f"نمط ترتيب غير معروف ({mode}) — العرض بالترتيب الأصلي"}
    return {"rows": rows, "mode": mode,
            "numbers": [q["number"] for q in rows],
            "verdict": f"العرض {mode} وأرقام الأسئلة الأصلية ظاهرة"}


def pace_check(done_by_block, blocks: int, total_questions: int) -> dict:
    """مؤشر الوتيرة: لو الإنجاز أقل من اللازم للانتهاء في الوقت (البند ٦٣٧)."""
    done = list(done_by_block or [])
    if not done:
        return {"rate": 0.0, "needed": 0.0, "late": False, "verdict": "مفيش إنجاز لسه"}
    rate = sum(done) / len(done)
    elapsed_blocks = max(1, len(done))
    remaining_blocks = max(0, int(blocks) - elapsed_blocks)
    needed = (total_questions - sum(done)) / remaining_blocks if remaining_blocks else 0.0
    late = needed > rate and remaining_blocks > 0
    return {"rate": round(rate, 2), "needed": round(needed, 2), "late": late,
            "verdict": (f"وتيرتك {rate:.1f} سؤال/نصف ساعة والمطلوب {needed:.1f} — متأخر"
                        if late else f"وتيرتك {rate:.1f} سؤال/نصف ساعة — ماشي في الوقت")}


# ---------------------------------------------------------------- ٦٤١–٦٤٣ السجل

def progress_curve(attempts) -> dict:
    """منحنى الدرجات عبر المحاولات لنفس المادة والفارق عن المتوسط (البند ٦٤١)."""
    rows = sorted(attempts or [], key=lambda a: str(a.get("at") or ""))
    scores = [float(a.get("score") or 0) for a in rows]
    if not scores:
        return {"scores": [], "delta": None, "verdict": "مفيش محاولات"}
    average = sum(scores) / len(scores)
    delta = round(scores[-1] - average, 2)
    trend = "تحسّن" if delta > 0 else "نزل" if delta < 0 else "ثابت"
    return {"scores": scores, "average": round(average, 2), "delta": delta,
            "verdict": f"آخر محاولة {scores[-1]:g} مقابل متوسط {average:.2f} ({delta:+g}) — {trend}"}


def archive_attempt(attempt: dict) -> dict:
    """نسخة كاملة من أسئلة المحاولة وإجاباتها وزمن كل سؤال (البند ٦٤٣)."""
    questions = attempt.get("questions") or []
    rows = [{"number": q.get("number"), "answer": q.get("answer"),
             "seconds": q.get("seconds")} for q in questions]
    if not rows:
        return {"ok": False, "attempt": attempt.get("id"), "verdict": "مفيش أسئلة تتسجل"}
    return {"ok": True, "attempt": attempt.get("id"), "rows": rows,
            "verdict": f"اتسجلت محاولة {attempt.get('id')} بـ{len(rows)} سؤال وزمن كل واحد"}


def open_archive(archive, attempt_id: str) -> dict:
    """فتح محاولة قديمة من السجل لاستعراض إجاباتها (البند ٦٤٣)."""
    if not archive or archive.get("attempt") != attempt_id:
        return {"found": False, "verdict": f"المحاولة {attempt_id} مش في السجل"}
    return {"found": True, "rows": archive.get("rows", []),
            "verdict": f"المحاولة {attempt_id} متاحة بكامل إجاباتها"}


# ---------------------------------------------------------------- ٦٤٨–٦٥٢ المراجعة

def filter_by_time(items, minutes: float) -> dict:
    """ترشيح اللي يناسب الوقت المتاح فعلًا بدل خطة طويلة (البند ٦٤٨)."""
    budget = float(minutes)
    picked, spent = [], 0.0
    for item in sorted(items or [], key=lambda i: float(i.get("minutes") or 0)):
        cost = float(item.get("minutes") or 0)
        if spent + cost <= budget:
            picked.append(item.get("title") or item.get("id"))
            spent += cost
    return {"picked": picked, "spent": round(spent, 1), "budget": budget,
            "verdict": (f"خطة {spent:g} دقيقة من {budget:g}: " + "، ".join(str(p) for p in picked))
                       if picked else f"مفيش بند بيدخل في {budget:g} دقيقة"}


def stale_lessons(lessons, today: str, safe_days: int = 21) -> dict:
    """دروس عدّت مدة غياب آمنة من غير مراجعة (البند ٦٥١)."""
    from datetime import date

    def _days(text):
        try:
            y, m, d = (int(x) for x in str(text).split("-"))
            ty, tm, td = (int(x) for x in str(today).split("-"))
            return (date(ty, tm, td) - date(y, m, d)).days
        except (ValueError, TypeError):
            return None

    rows = []
    for lesson in lessons or []:
        days = _days(lesson.get("last_review"))
        if days is None:
            rows.append({"lesson": lesson.get("title"), "days": None,
                         "why": "تاريخ غير معروف"})
        elif days > safe_days:
            rows.append({"lesson": lesson.get("title"), "days": days, "why": "غياب طويل"})
    if rows:
        return {"stale": rows,
                "verdict": f"{len(rows)} درس محتاج مراجعة: " +
                           "، ".join(str(r["lesson"]) for r in rows[:5])}
    return {"stale": [], "verdict": "كل الدروس ات راجعت في المدة الآمنة"}


def split_lesson(lesson: dict, stations=None) -> dict:
    """تقسيم الدرس الطويل لمحطات مستقلة قابلة للمراجعة لوحدها (البند ٦٥٢)."""
    title = lesson.get("title") or "الدرس"
    parts = list(stations or lesson.get("headings") or [])
    if len(parts) < 2:
        return {"stations": [], "split": False,
                "verdict": f"{title} مش طويل كفاية للتقسيم أو مفيش عناوين"}
    rows = [{"station": f"{title} — {part}", "reviewable": True, "index": i + 1}
            for i, part in enumerate(parts)]
    return {"stations": rows, "split": True,
            "verdict": f"{title} اتقسم لـ{len(rows)} محطة، كل واحدة تتراجع وتتقاس لوحدها"}

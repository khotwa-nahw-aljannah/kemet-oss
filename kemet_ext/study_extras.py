"""إضافات صغيرة للدراسة: تنبيه صوتي، وزن الوقت للأسئلة المركبة، سجل الإتقان، هدف يومي،
إعادة ضبط الدورة، أرشيف الأخطاء المغلقة، بطاقة تسميع مشتركة، أفضل وقت، تحذير التخزين،
تقرير أوفلاين، نمط الأخطاء بالوقت والحالة، وتاريخ الاعتراض.

بنود دفعة ٧ (low): ٦٢٨، ٦٤٠، ٦٥٦، ٦٦٦، ٦٧٣، ٦٨٩، ٧١٤، ٧١٩، ٧٣٥، ٧٤٣، ٧٤٨، ٨٨٨.
"""
from __future__ import annotations

from datetime import date, timedelta

# ---------------------------------------------------------------- ٦٢٨ التنبيه الصوتي

def warning_sound(reached: bool, muted: bool = False, silent_room: bool = False) -> dict:
    """نغمة تحذير قصيرة اختيارية بمفتاح كتم فوري (البند ٦٢٨)."""
    play = bool(reached) and not muted and not silent_room
    if reached and not play:
        why = "مكتوم" if muted else "الوضع الصامت متفعّل"
        return {"play": False, "vibrate": True, "mute_available": True,
                "verdict": f"عتبة التحذير وصلت بس الصوت {why} — تنبيه بالاهتزاز بس"}
    return {"play": play, "vibrate": False, "mute_available": True,
            "verdict": "نغمة تحذير قصيرة" if play else "مفيش تحذير لسه"}


# ---------------------------------------------------------------- ٦٤٠ وزن الوقت

def composite_time(branches: int, base_minutes: float = 4.0) -> dict:
    """السؤال المركب بياخد وقت بعدد فروعه (البند ٦٤٠)."""
    count = max(1, int(branches))
    minutes = round(float(base_minutes) * (1 + (count - 1) * 0.6), 1)
    return {"branches": count, "minutes": minutes,
            "verdict": f"سؤال من {count} فروع = {minutes:g} دقيقة (بدل {float(base_minutes):g} لسؤال مفرد)"}


# ---------------------------------------------------------------- ٦٥٦ سجل الإتقان

def mastery_change_log(events) -> dict:
    """آخر حدث غيّر إتقان الدرس مع تاريخه وسببه (البند ٦٥٦)."""
    rows = sorted(events or [], key=lambda e: str(e.get("at") or ""))
    if not rows:
        return {"last": None, "verdict": "مفيش تغيّر مسجّل في الإتقان"}
    last = rows[-1]
    direction = "رفع" if float(last.get("delta") or 0) > 0 else "خفّض"
    return {"last": last, "history": rows[-5:],
            "verdict": f"{direction} الإتقان {last.get('delta'):+g} يوم {last.get('at')} "
                       f"بسبب {last.get('reason') or 'غير مذكور'}"}


# ---------------------------------------------------------------- ٦٦٦ الهدف اليومي

def daily_goal(target: int) -> dict:
    """هدف يومي لعدد الدروس، والطالب بيحدده (البند ٦٦٦)."""
    value = max(1, int(target))
    return {"target": value, "verdict": f"هدف اليوم: {value} درس"}


def goal_progress(done: int, target: int) -> dict:
    """شريط إنجاز يومي بالمتبقي (البند ٦٦٦)."""
    target = max(1, int(target))
    done = max(0, int(done))
    left = max(0, target - done)
    return {"done": done, "target": target, "left": left,
            "percent": min(100, round(done / target * 100)),
            "verdict": (f"خلصت هدف اليوم ({done}/{target})" if left == 0
                        else f"فاضل {left} من {target}")}


# ---------------------------------------------------------------- ٦٧٣ إعادة الضبط

def reset_cycle(lesson: dict, today: str) -> dict:
    """إعادة دورة التكرار المتباعد لدرس من تاريخ محدد (البند ٦٧٣)."""
    try:
        y, m, d = (int(x) for x in str(today).split("-"))
        start = date(y, m, d)
    except (ValueError, TypeError):
        return {"reset": False, "verdict": "تاريخ غير معروف"}
    days = [0, 1, 3, 7, 16, 35]
    return {"reset": True, "lesson": lesson.get("title"),
            "schedule": [(start + timedelta(days=n)).isoformat() for n in days],
            "verdict": f"دورة {lesson.get('title')} بدأت من جديد في {start.isoformat()}"}


# ---------------------------------------------------------------- ٦٨٩ أرشيف الأخطاء

def archive_closed(errors, min_successes: int = 2) -> dict:
    """الأخطاء اللي استوفت شروط الإغلاق بتتنقل لقسم مغلق قابل للاستعادة (البند ٦٨٩)."""
    active, closed = [], []
    for err in errors or []:
        if int(err.get("successes") or 0) >= min_successes and not err.get("reopened"):
            closed.append({"id": err.get("id"), "lesson": err.get("lesson"),
                           "restorable": True})
        else:
            active.append(err)
    return {"active": active, "closed": closed,
            "verdict": f"{len(closed)} خطأ اتقفل ({len(active)} نشط)، والكل قابل للاستعادة"}


def reopen_error(closed, error_id: str) -> dict:
    """إعادة أي خطأ مغلق للقائمة النشطة (البند ٦٨٩)."""
    hit = next((e for e in closed or [] if e.get("id") == error_id), None)
    if hit is None:
        return {"ok": False, "verdict": f"الخطأ {error_id} مش في القسم المغلق"}
    return {"ok": True, "error": hit, "verdict": f"{error_id} رجع للقائمة النشطة"}


# ---------------------------------------------------------------- ٧١٤ بطاقة مشتركة

def share_card(text: str, start_phrase: str = "", hide_answer: bool = True) -> dict:
    """بطاقة تسميع للطالبين: بداية المقطع أو السؤال من غير الإجابة (البند ٧١٤)."""
    body = str(text or "")
    prompt = start_phrase or (body[:40] + "…" if len(body) > 40 else body)
    if not hide_answer:
        return {"prompt": prompt, "answer": body, "shareable": True,
                "verdict": "بطاقة فيها الإجابة — للتصحيح بس مش للتسميع"}
    return {"prompt": prompt, "answer": None, "shareable": True, "mode": "تبادل أسئلة",
            "verdict": "بطاقة تسميع من غير إظهار الإجابة، تنفع بين طالبين"}


# ---------------------------------------------------------------- ٧١٩ أفضل وقت

def best_time_of_day(sessions) -> dict:
    """الفترة اللي فيها أعلى ثبات وأسرع حفظ (البند ٧١٩)."""
    buckets: dict[str, list[float]] = {}
    for row in sessions or []:
        period = str(row.get("period") or "غير محدد")
        buckets.setdefault(period, []).append(float(row.get("retention") or 0))
    if not buckets:
        return {"best": None, "table": {}, "verdict": "مفيش جلسات مسجلة"}
    table = {p: round(sum(v) / len(v), 2) for p, v in buckets.items()}
    best = max(table, key=lambda p: table[p])
    return {"best": best, "table": table,
            "verdict": f"أفضل فترة للحفظ: {best} (ثبات {table[best]:.0%})"}


# ---------------------------------------------------------------- ٧٣٥ التخزين

def storage_warning(used_mb: float, total_mb: float, next_pack_mb: float,
                    threshold: float = 0.85) -> dict:
    """تحذير قبل امتلاء المساحة المحلية مع اقتراح حذف حزم قديمة (البند ٧٣٥)."""
    used, total = float(used_mb), float(total_mb)
    if total <= 0:
        return {"warn": False, "verdict": "حجم التخزين غير معروف"}
    ratio = used / total
    after = (used + float(next_pack_mb)) / total
    if after >= 1 or ratio >= threshold:
        return {"warn": True, "ratio": round(ratio, 2), "after": round(after, 2),
                "free_mb": round(total - used, 1),
                "verdict": f"المساحة شبه ممتلئة ({ratio:.0%}) — احذف حزم قديمة قبل التنزيل"}
    return {"warn": False, "ratio": round(ratio, 2), "after": round(after, 2),
            "free_mb": round(total - used, 1), "verdict": "المساحة كافية للتنزيل"}


# ---------------------------------------------------------------- ٧٤٣ تقرير أوفلاين

def save_report(summary: dict, online: bool) -> dict:
    """ملخص الأداء بيتحفظ محليًا مع كل تحديث (البند ٧٤٣)."""
    if not summary:
        return {"saved": False, "verdict": "مفيش ملخص يتحفظ"}
    return {"saved": True, "online": online,
            "verdict": "ملخص الأداء محفوظ محليًا" +
                       (" (اتحدث من الشبكة)" if online else " (من غير شبكة)")}


def open_report(saved, online: bool = False) -> dict:
    """فتح تقارير الأداء السابقة بدون إنترنت (البند ٧٤٣)."""
    if not saved:
        return {"ok": False, "report": None,
                "verdict": "مفيش تقرير محفوظ — محتاج اتصال أول مرة"}
    return {"ok": True, "report": saved, "online": online,
            "verdict": "التقرير مفتوح من التخزين المحلي"}


# ---------------------------------------------------------------- ٧٤٨ نمط الأخطاء

def error_context_pattern(errors) -> dict:
    """الأوقات أو الحالات اللي ترتفع فيها نسبة الخطأ (البند ٧٤٨)."""
    by_time: dict[str, int] = {}
    by_state: dict[str, int] = {}
    for err in errors or []:
        by_time[str(err.get("period") or "غير محدد")] = by_time.get(
            str(err.get("period") or "غير محدد"), 0) + 1
        by_state[str(err.get("state") or "غير محددة")] = by_state.get(
            str(err.get("state") or "غير محددة"), 0) + 1
    if not by_time:
        return {"by_time": {}, "by_state": {}, "verdict": "مفيش أخطاء مسجلة"}
    worst_time = max(by_time, key=lambda k: by_time[k])
    worst_state = max(by_state, key=lambda k: by_state[k])
    return {"by_time": by_time, "by_state": by_state,
            "worst_time": worst_time, "worst_state": worst_state,
            "verdict": f"أكتر أخطاء في {worst_time} وحالتك {worst_state}"}


# ---------------------------------------------------------------- ٨٨٨ تاريخ الاعتراض

def appeal_timeline(appeal: dict) -> dict:
    """وقت تقديم الاعتراض وبدء المراجعة وانتهائها وحالته (البند ٨٨٨)."""
    submitted = appeal.get("submitted")
    if not submitted:
        return {"ok": False, "state": "غير معروف",
                "verdict": "مفيش وقت تقديم مسجّل للاعتراض"}
    started, finished = appeal.get("review_started"), appeal.get("review_finished")
    state = "مرفوض" if appeal.get("rejected") else ("انتهت" if finished else
                                                    ("قيد المراجعة" if started else "مستلم"))
    last = finished or started or submitted
    return {"ok": True, "submitted": submitted, "review_started": started,
            "review_finished": finished, "state": state, "last_update": last,
            "verdict": f"الاعتراض {state} — آخر تحديث {last}"}

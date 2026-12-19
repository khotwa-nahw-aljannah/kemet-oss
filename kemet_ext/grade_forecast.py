"""توقع الدرجة: نطاق لا رقم جامد، ثقة التوقع بحسب تغطية المنهج، صياغة متوازنة، حدود التقدير، معوّقات
التوقع، تحديثه بعد اختبار جديد، التدريب مقابل الامتحان، رسالة تشجيع واقعية، تقدير الذات مقابل البوت،
كفاية البيانات، التذبذب، المقارنة الأسبوعية، الأخطاء التي اختفت، قبل المراجعة وبعدها، الثبات بعد
فترة، الكم مقابل الكيف، والخلاصة الشهرية.

بنود دفعة ١٤ جيميناي (high): ١٧٠٨–١٧٥٨.
"""
from __future__ import annotations

import re

FORECAST_LIMITS = ("صعوبة الأسئلة الفعلية", "ظروف اليوم", "تغير المنهج", "الوقت المتاح للمراجعة")

MIN_SAMPLE = 20


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def _pct(value, label: str = "نسبة") -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} غير صالحة")
    if not 0 <= v <= 100:
        raise ValueError(f"{label} خارج النطاق")
    return v


def weekly_weakness_report(points: list, week: str = "") -> dict:
    """١٧٠٨: أبرز نقاط الضعف المدعومة بالأمثلة، واختيار نقطتين للتركيز."""
    clean = []
    for p in points or []:
        if not isinstance(p, dict):
            continue
        title = str(p.get("title", "")).strip()
        example = str(p.get("example", "")).strip()
        if title and example:
            clean.append({"title": title, "example": example})
    if not clean:
        return {"ok": False, "reason": "لا نقاط ضعف مدعومة بأمثلة"}
    return {"ok": True, "week": str(week or "").strip() or None, "points": clean,
            "focus": [p["title"] for p in clean[:2]]}


def grade_range(mastery: dict, error_rate) -> dict:
    """١٧٠٩: نطاق أدنى وأعلى بدل رقم واحد جامد."""
    try:
        e = _pct(error_rate, "نسبة الخطأ")
        vals = [_pct(v, "نسبة إتقان") for v in (mastery or {}).values()]
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    if not vals:
        return {"ok": False, "reason": "لا نسب إتقان للأبواب"}
    base = sum(vals) / len(vals) - e * 0.3
    low = max(0, round(base - 8))
    high = min(100, round(base + 8))
    return {"ok": True, "low": low, "high": high, "single_number": False}


def forecast_confidence(coverage) -> dict:
    """١٧١٠: الثقة بحسب نسبة المنهج المختبرة فعلًا."""
    try:
        c = _pct(coverage, "نسبة تغطية")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    level = "عالية" if c >= 75 else ("متوسطة" if c >= 45 else "منخفضة")
    return {"ok": True, "coverage": c, "level": level, "provisional": c < 45}


def balanced_wording(forecast: dict) -> dict:
    """١٧١١: تقدير هادئ مع خطوة عملية تالية، بلا قسوة ولا تهوين."""
    if not isinstance(forecast, dict) or "low" not in forecast or "high" not in forecast:
        return {"ok": False, "reason": "الصياغة تحتاج نطاقًا"}
    return {"ok": True,
            "text": (f"تقديرك الحالي بين {forecast['low']}% و{forecast['high']}%، "
                     "وده مساحة حركة مش حكم نهائي. الخطوة العملية الجاية: راجع أضعف باب أولًا."),
            "harsh": False, "minimising": False}


def forecast_limits() -> dict:
    """١٧١٦: حدود التقدير: عوامل خارج ما يقيسه البوت."""
    return {"ok": True, "limits": list(FORECAST_LIMITS), "is_guarantee": False}


def forecast_blockers(lessons: list) -> dict:
    """١٧١٨: أكثر الدروس تأثيرًا في خفض التوقع."""
    clean = []
    for l in lessons or []:
        if not isinstance(l, dict):
            continue
        name = str(l.get("lesson", "")).strip()
        try:
            impact = float(l.get("impact"))
        except (TypeError, ValueError):
            return {"ok": False, "reason": "أثر غير صالح"}
        if name:
            clean.append({"lesson": name, "impact": impact})
    if not clean:
        return {"ok": False, "reason": "لا دروس مسجلة"}
    clean.sort(key=lambda x: -x["impact"])
    return {"ok": True, "blockers": clean[:3]}


def update_forecast(old: dict, new_exam: dict) -> dict:
    """١٧٢٢: نتيجة اختبار جديد تُدمج، ويُوضح ما تغير وسببه."""
    if not isinstance(old, dict) or not isinstance(new_exam, dict):
        return {"ok": False, "reason": "التحديث يحتاج التقدير والنتيجة"}
    try:
        prev = _pct(old.get("score"), "تقدير سابق")
        now = _pct(new_exam.get("score"), "نتيجة جديدة")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    diff = round(now - prev, 1)
    return {"ok": True, "previous": prev, "updated": now, "change": diff,
            "reason": str(new_exam.get("topic", "")).strip() or None}


def training_vs_exam(training_score, exam_factor: float = 0.85) -> dict:
    """١٧٢٣: درجة التدريب ليست درجة الامتحان."""
    try:
        t = _pct(training_score, "درجة تدريب")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    return {"ok": True, "training": t, "expected_exam": round(t * exam_factor),
            "training_is_guarantee": False}


def encouragement(improve_items: list) -> dict:
    """١٧٢٥: عند تعثر التوقع: ما يمكن تحسينه هذا الأسبوع وخطوة واحدة اليوم."""
    clean = [str(x).strip() for x in (improve_items or []) if str(x).strip()]
    if not clean:
        return {"ok": False, "reason": "لا نقاط قابلة للتحسين"}
    return {"ok": True, "week_targets": clean, "today_step": clean[0],
            "whole_curriculum_pressure": False}


def self_estimate_gap(self_estimate, bot_estimate) -> dict:
    """١٧٣٤: الفجوة بين تقدير الطالب لنفسه وتقدير السجل."""
    try:
        s = _pct(self_estimate, "تقدير ذاتي")
        b = _pct(bot_estimate, "تقدير البوت")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    return {"ok": True, "self": s, "bot": b, "gap": round(s - b, 1),
            "direction": "أعلى" if s > b else ("أقل" if s < b else "متساوٍ")}


def data_sufficiency(attempts, spread=None) -> dict:
    """١٧٣٧: التقدير مبدئي جدًا عند قلة المحاولات أو تشتت النتائج الواسع.

    السلوك المدمج من `readiness_forecast.enough_data`: عبارة «مش كفاية أحكم» صريحة،
    وشرط تشتت لا يزيد على ٢٠ نقطة قبل اعتماد التقدير.
    """
    try:
        n = int(attempts)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد محاولات غير صالح"}
    if n < 0:
        return {"ok": False, "reason": "عدد محاولات غير صالح"}
    sp = None
    if spread is not None:
        try:
            sp = float(spread)
        except (TypeError, ValueError):
            return {"ok": False, "reason": "تشتت غير صالح"}
        if sp < 0:
            return {"ok": False, "reason": "تشتت غير صالح"}
    few = n < MIN_SAMPLE
    wide = sp is not None and sp > 20
    enough = not few and not wide
    reason = None
    if few:
        reason = "قلة المحاولات"
    elif wide:
        reason = "تشتت واسع"
    return {"ok": True, "attempts": n, "spread": sp, "enough": enough,
            "statement": None if enough else "مش كفاية أحكم",
            "reason": reason, "needed": max(0, MIN_SAMPLE - n),
            "spread_limit": 20}


def score_variance(scores: list) -> dict:
    """١٧١٥: التذبذب الكبير يجعل المتوسط مضللًا."""
    vals = []
    for s in scores or []:
        try:
            vals.append(_pct(s, "درجة"))
        except ValueError as exc:
            return {"ok": False, "reason": str(exc)}
    if len(vals) < 3:
        return {"ok": False, "reason": "التذبذب يحتاج ثلاث نتائج على الأقل"}
    mean = sum(vals) / len(vals)
    spread = max(vals) - min(vals)
    return {"ok": True, "mean": round(mean, 1), "spread": round(spread, 1),
            "unstable": spread >= 25, "average_misleading": spread >= 25}


def weekly_compare(this_week: dict, last_week: dict) -> dict:
    """١٧٣٩: الدقة هذا الأسبوع مقابل الأسبوع السابق في المادة نفسها."""
    try:
        a = _pct(this_week.get("accuracy"), "دقة هذا الأسبوع")
        b = _pct(last_week.get("accuracy"), "دقة الأسبوع السابق")
    except (AttributeError, ValueError):
        return {"ok": False, "reason": "المقارنة تحتاج دقة الأسبوعين"}
    if _norm(this_week.get("subject")) != _norm(last_week.get("subject")):
        return {"ok": False, "reason": "المقارنة تحتاج المادة نفسها"}
    try:
        n_now = int(this_week.get("count", 0))
        n_prev = int(last_week.get("count", 0))
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد أسئلة غير صالح"}
    return {"ok": True, "this_week": a, "last_week": b, "change": round(a - b, 1),
            "more_questions": n_now > n_prev}


def vanished_errors(previous_kinds: list, recent_kinds: list) -> dict:
    """١٧٤١: أنماط كانت تتكرر ولم تعد تظهر."""
    prev = {str(k).strip() for k in (previous_kinds or []) if str(k).strip()}
    recent = {str(k).strip() for k in (recent_kinds or []) if str(k).strip()}
    if not prev:
        return {"ok": False, "reason": "لا أنماط سابقة"}
    gone = sorted(prev - recent)
    return {"ok": True, "vanished": gone, "progress_signal": bool(gone)}


def before_after_review(topic: str, before, after) -> dict:
    """١٧٤٢: أثر المراجعة في الباب نفسه."""
    if not str(topic or "").strip():
        return {"ok": False, "reason": "المقارنة تحتاج اسم الباب"}
    try:
        b = _pct(before, "درجة قبل")
        a = _pct(after, "درجة بعد")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    return {"ok": True, "topic": str(topic).strip(), "before": b, "after": a,
            "change": round(a - b, 1), "no_effect": a - b < 5}


def retention(history: list, min_gap_days: int = 7) -> dict:
    """١٧٤٩: الدروس التي ثبتت دقتها بعد فاصل زمني أطول."""
    if not isinstance(history, list) or not history:
        return {"ok": False, "reason": "لا سجل للمحاولات"}
    stable = []
    for h in history:
        if not isinstance(h, dict):
            return {"ok": False, "reason": "سجل غير مفهوم"}
        lesson = str(h.get("lesson", "")).strip()
        try:
            gap = int(h.get("gap_days"))
            score = _pct(h.get("score"), "درجة")
        except (TypeError, ValueError):
            return {"ok": False, "reason": "بيانات غير صالحة"}
        if lesson and gap >= min_gap_days and score >= 70:
            stable.append(lesson)
    return {"ok": True, "stable": stable, "is_long_term": bool(stable)}


def quantity_vs_quality(solved: list) -> dict:
    """١٧٥٣: كثرة الحل مقابل تحسن الدقة."""
    if not isinstance(solved, list) or len(solved) < 2:
        return {"ok": False, "reason": "المقارنة تحتاج فترتين"}
    try:
        first = solved[0]
        last = solved[-1]
        n_first, n_last = int(first.get("count")), int(last.get("count"))
        a_first = _pct(first.get("accuracy"), "دقة")
        a_last = _pct(last.get("accuracy"), "دقة")
    except (AttributeError, TypeError, ValueError):
        return {"ok": False, "reason": "بيانات غير صالحة"}
    more = n_last > n_first
    better = a_last - a_first >= 5
    return {"ok": True, "more_questions": more, "accuracy_improved": better,
            "change_method": more and not better}


def monthly_summary(accuracy: dict, speed: dict, retention_rate) -> dict:
    """١٧٥٨: خلاصة شهر: ما تحسن فعلًا وأولوية واحدة للشهر القادم."""
    try:
        r = _pct(retention_rate, "نسبة الثبات")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    improved = []
    for label, container in (("الدقة", accuracy), ("السرعة", speed)):
        pair = container.get(label) if isinstance(container, dict) else container
        if isinstance(pair, (list, tuple)) and len(pair) == 2:
            try:
                before, after = _pct(pair[0], label), _pct(pair[1], label)
            except ValueError as exc:
                return {"ok": False, "reason": str(exc)}
            if after - before >= 5:
                improved.append(label)
    if r >= 70:
        improved.append("الثبات")
    priority = improved[0] if improved else "الدقة"
    return {"ok": True, "improved": improved,
            "next_month_priority": priority if improved else "ابدأ بالدقة"}

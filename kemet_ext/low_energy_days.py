"""أيام الفتور والملل والتعثر (gemini batch 08 medium): مراجعة خفيفة بلا اختبار، تشبيه يقرّب الفكرة،
مكافأة هادئة، مراجعة المحفوظ لرفع الثقة، استرجاع مشترك قصير، تبسيط المصطلحات، تأجيل الأسئلة المركبة،
الاستمرار الخفيف، فصل المراجعة الخفيفة عن الخطة الثقيلة، تبسيط السؤال الصعب، تعطل الجهاز، مراجعة خطأ
قديم، تأجيل غير العاجل، إعادة بناء الثقة، جلسة واحدة، سؤال ختام اليوم، تحقق قبل الانتقال، مقارنة الحل
بالنموذج، أسهل سؤال للبدء، وتأجيل التقييم الصارم.

بنود: ٨٦٧، ٨٦٩، ٨٧٠، ٨٧٢، ٨٧٤، ٨٧٥، ٨٧٧، ٨٧٩، ٨٨٠، ٨٨١، ٨٨٩، ٨٩٠، ٨٩١، ٨٩٤، ٨٩٧، ٨٩٨، ٩٠٣،
٩٠٤، ٩٠٧، ٩٠٩.
"""
from __future__ import annotations

import re

MOODS = ("فتور", "ملل", "تعب", "قلق")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def light_review(topic: str, mode: str = "قراءة موجهة") -> dict:
    """٨٦٧: مراجعة خفيفة بلا أسئلة اختبار أو ضغط درجات عند الفتور."""
    t = _w(topic)
    if not t:
        return {"ok": False, "reason": "المراجعة الخفيفة تحتاج موضوعًا"}
    m = _w(mode)
    if m not in ("قراءة موجهة", "تلخيص مبسط"):
        return {"ok": False, "reason": "نمط غير معروف", "known": ["قراءة موجهة", "تلخيص مبسط"]}
    return {"ok": True, "topic": t, "mode": m, "no_quiz": True,
            "no_grades": True, "keep_idea_present": True}


def everyday_analogy(idea: str, analogy: str = "") -> dict:
    """٨٦٩: تشبيه حياتي بسيط يوضح الفكرة بلا مصطلحات ثقيلة."""
    i = _w(idea)
    if not i:
        return {"ok": False, "reason": "التشبيه يحتاج الفكرة"}
    a = _w(analogy)
    return {"ok": True, "idea": i, "analogy": a or None,
            "no_heavy_terms": True, "link_back_to_rule": True,
            "one_point_only": True}


def quiet_reward(step: str = "") -> dict:
    """٨٧٠: نقطة نهاية واضحة بعد خطوة صغيرة، ثم توقف بلا مهمة إضافية."""
    s = _w(step)
    return {"ok": True, "step": s or None, "clear_end": True,
            "stop_after": True, "no_extra_task": True}


def mastered_list(items) -> dict:
    """٨٧٢: قائمة قصيرة بما أُتقن مؤخرًا لرفع الثقة."""
    its = _list(items)
    if not its:
        return {"ok": False, "reason": "القائمة تحتاج ما أُتقن"}
    return {"ok": True, "items": its[:5], "boost_confidence": True,
            "then_light_review": True}


def short_retrieval(questions, minutes: int = 5) -> dict:
    """٨٧٤: أسئلة قصيرة تُجاب في سطر أو شفهيًا لخمس دقائق ثم توقف."""
    qs = _list(questions)
    if not qs:
        return {"ok": False, "reason": "الاسترجاع يحتاج أسئلة"}
    try:
        m = int(minutes)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "الدقائق غير صالحة"}
    if m < 1 or m > 15:
        return {"ok": False, "reason": "مدة غير مناسبة للجلسة القصيرة"}
    return {"ok": True, "questions": qs, "minutes": m,
            "one_line_answers": True, "stop_if_tired": True}


def simplify_terms(terms) -> dict:
    """٨٧٥: شرح المصطلح بلغة يومية، وتأجيل التدقيق اللفظي."""
    ts = _list(terms)
    if not ts:
        return {"ok": False, "reason": "التبسيط يحتاج مصطلحات"}
    return {"ok": True, "terms": ts, "plain_language": True,
            "general_meaning_first": True, "defer_exact_wording": True}


def defer_compound(questions=None) -> dict:
    """٨٧٧: تأجيل المسائل المركبة والاكتفاء بأسئلة مباشرة قصيرة."""
    qs = _list(questions)
    return {"ok": True, "keep_now": qs, "defer_compound": True,
            "short_direct_only": True, "return_when_clear": True}


def continuity_nudge() -> dict:
    """٨٧٩: خطوة صغيرة مستمرة أفضل من انقطاع كامل."""
    return {"ok": True, "message": "خطوة صغيرة مستمرة أفضل من انقطاع كامل",
            "one_small_step": True, "count_as_done": True}


def light_session_label(label: str = "مراجعة خفيفة") -> dict:
    """٨٨٠: تسجيل الجلسة كاستمرارية دون انتظار إنجاز ثقيل."""
    l = _w(label)
    if not l:
        return {"ok": False, "reason": "التسجيل يحتاج نوع الجلسة"}
    return {"ok": True, "label": l, "counts_as_continuity": True,
            "no_heavy_expectation": True}


def soften_question(question: str, easy_part: str = "") -> dict:
    """٨٨١: تبسيط السؤال الصعب إلى سؤال فرعي سهل كبداية."""
    q = _w(question)
    if not q:
        return {"ok": False, "reason": "التبسيط يحتاج سؤالًا"}
    e = _w(easy_part)
    return {"ok": True, "question": q, "easy_part": e or None,
            "answer_easy_first": True, "small_win": True}


def device_fallback(device_down: bool = True, questions=None) -> dict:
    """٨٨٩: تحويل تعطل الجهاز إلى مراجعة ورقية أو ذهنية."""
    qs = _list(questions)
    if not device_down:
        return {"ok": True, "device_down": False, "continue_online": True}
    return {"ok": True, "device_down": True, "paper_or_mental": True,
            "questions": qs, "no_device_needed": True}


def old_error_review(old_point: str = "", error: str = "") -> dict:
    """٨٩٠: مراجعة نقطة سابقة مألوفة أو خطأ قديم بدل درس جديد معقد."""
    p = _w(old_point)
    e = _w(error)
    if not p and not e:
        return {"ok": False, "reason": "المراجعة تحتاج نقطة أو خطأ قديمًا"}
    return {"ok": True, "point": p or None, "error": e or None,
            "easy_win": True, "no_new_hard_lesson": True}


def defer_non_urgent(tasks) -> dict:
    """٨٩١: تأجيل المهام غير العاجلة بهدوء والتركيز على العاجل."""
    rows = []
    for t in tasks or []:
        if isinstance(t, dict):
            name = _w(t.get("task"))
            urgent = bool(t.get("urgent"))
        else:
            name, urgent = _w(t), False
        if name:
            rows.append({"task": name, "urgent": urgent})
    if not rows:
        return {"ok": False, "reason": "التأجيل يحتاج مهامًا"}
    deferred = [r["task"] for r in rows if not r["urgent"]]
    return {"ok": True, "deferred": deferred,
            "keep": [r["task"] for r in rows if r["urgent"]],
            "quiet_reschedule": True}


def rebuild_confidence(question: str = "", solved: bool = False) -> dict:
    """٨٩٤: سؤال واضح بمستوى مناسب لتثبيت الفكرة واستعادة الثقة."""
    q = _w(question)
    if not q:
        return {"ok": False, "reason": "إعادة البناء تحتاج سؤالًا"}
    return {"ok": True, "question": q, "solved": bool(solved),
            "no_complexity": True, "check_answer": True}


def single_thread(topic: str = "") -> dict:
    """٨٩٧: محادثة واحدة واضحة في يوم مضطرب."""
    t = _w(topic)
    if not t:
        return {"ok": False, "reason": "التنظيم يحتاج الموضوع الحالي"}
    return {"ok": True, "topic": t, "one_conversation": True,
            "define_goal_now": True, "close_scattered_attempts": True}


def close_day(question: str = "") -> dict:
    """٨٩٨: سؤال واحد فقط قبل إغلاق اليوم السيء."""
    q = _w(question)
    if not q:
        return {"ok": False, "reason": "الختام يحتاج سؤالًا واحدًا"}
    return {"ok": True, "question": q, "single_item": True,
            "no_pressure": True, "close_after": True}


def check_understanding(point: str = "", question: str = "") -> dict:
    """٩٠٣: سؤال تحقق واحد بعد كل نقطة قبل الانتقال."""
    p = _w(point)
    if not p:
        return {"ok": False, "reason": "التحقق يحتاج النقطة"}
    return {"ok": True, "point": p, "question": _w(question) or None,
            "one_check_per_point": True, "avoid_piling": True}


def compare_with_model(attempt: str, question: str = "") -> dict:
    """٩٠٤: تحديد موضع الاختلاف الدقيق بين محاولة الطالب والحل الصحيح."""
    a = _w(attempt)
    if not a:
        return {"ok": False, "reason": "المقارنة تحتاج محاولة الطالب"}
    return {"ok": True, "attempt": a, "question": _w(question) or None,
            "one_difference_only": True, "no_full_redo": True}


def easiest_first(items) -> dict:
    """٩٠٧: البدء بأسهل سؤال لفتح المسار ثم التدرج."""
    its = []
    for i in items or []:
        if isinstance(i, dict):
            q = _w(i.get("question"))
            try:
                d = float(i.get("difficulty", 0))
            except (TypeError, ValueError):
                return {"ok": False, "reason": "صعوبة غير صالحة"}
        else:
            q, d = _w(i), 0.0
        if q:
            its.append({"question": q, "difficulty": d})
    if not its:
        return {"ok": False, "reason": "الترتيب يحتاج أسئلة"}
    its.sort(key=lambda r: r["difficulty"])
    return {"ok": True, "start_with": its[0]["question"],
            "order": [r["question"] for r in its], "gradual": True}


def defer_strict_grading(now: str = "شرح وإرشاد") -> dict:
    """٩٠٩: تأجيل التقييم الصارم إلى يوم أكثر استقرارًا."""
    n = _w(now)
    if n not in ("شرح وإرشاد", "توضيح فقط"):
        return {"ok": False, "reason": "نمط غير معروف",
                "known": ["شرح وإرشاد", "توضيح فقط"]}
    return {"ok": True, "mode": n, "defer_grades": True,
            "no_immediate_frustration": True}

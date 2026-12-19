"""يوم الامتحان واللجنة: كشف المغالطة، توزيع الوقت لكل سؤال، أولويات الوقت الضيق،
التعامل مع نتيجة ضعيفة، المستلزمات، الوصول للجنة، الدقائق الخمس الأولى، هامش
المراجعة، خطأ البيانات أو الترقيم، نوبة التوتر، السؤال الغامض، المقارنة بعد اللجنة،
فصل المواد، النوم، الأسئلة المؤجلة، تغيير الإجابة، نسيان معلومة، مراجعة بعين
المصحح، السؤال الطويل، السؤال الصعب أول الورقة، حصر الأرقام، وأخطاء السهو.

بنود دفعة ٩ (high): ٩٩٨–١٠٥٩.
"""
from __future__ import annotations

import difflib
import re

KIT_ITEMS = ("أقلام حبر احتياطية", "قلم رصاص وممحاة", "المستند المطلوب (بطاقة/إثبات)",
             "رقم الجلوس محفوظ", "ماء", "ساعة يد أو وسيلة وقت مسموحة")

FORM_ERROR_STEPS = ("لا تشطب ولا تمزّق الورقة", "ارفع يدك للمراقب المختص بهدوء",
                    "وضّح الخطأ في البيانات أو الترقيم بدقة",
                    "اتبع الإجراء النظامي اللي يقوله المراقب")

FIRST_FIVE = ("اقرأ الورقة قراءة سريعة كاملة", "علّم الأسئلة المباشرة اللي تعرفها",
              "قدّر وقت كل سؤال", "ابدأ بالسؤال الأقرب للحل، مش بالأصعب")

CALM_STEPS = ("شهيق بطيء ٤ ثواني وحبسه ثانيتين ثم زفير ٤ ثواني، مرتين",
              "انتقل لسؤال سهل تعرفه، وارجع للسؤال المتعثر بعد ما تهدى")

AFTER_EXAM = ("ما تقارنش إجاباتك مع زمايلك بعد الخروج",
              "ما تعيدش مراجعة المادة المنتهية قبل ما ترتاح",
              "المادة اللي بعدها محتاجة ذهن صافي مش حساب")

CHANGE_RULE = ("غيّر الإجابة بس لو اكتشفت خطأ صريحًا في المعلومة أو في قراءة السؤال",
               "التردد أو مقارنة إجابة زميل مش سبب للتغيير")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def detect_fallacy(statement: str, bank) -> dict:
    """كشف الكلمة المحرَّفة في عبارة صح/خطأ وتصويبها (البند ٩٩٨)."""
    said = _norm(statement).split()
    if not said:
        return {"ok": False, "verdict": "مفيش عبارة"}
    best = None
    for row in bank or []:
        correct = _norm(row.get("correct", "")).split()
        if not correct:
            continue
        ratio = difflib.SequenceMatcher(a=said, b=correct).ratio()
        if best is None or ratio > best[0]:
            best = (ratio, correct, row)
    if best is None:
        return {"ok": False, "blocked": True, "state": "blocked",
                "reason": "مفيش نص صحيح مخزون للمقارنة",
                "verdict": "blocked: مفيش نص من المنهج للمقارنة"}
    ratio, correct, row = best
    if ratio >= 0.999:
        return {"ok": True, "false": False, "verdict": "العبارة مطابقة للمقرر — صح"}
    if ratio < 0.5:
        return {"ok": False, "blocked": True, "state": "blocked",
                "reason": "العبارة بعيدة عن أي نص مخزون — مش هحكم عليها",
                "verdict": "blocked: العبارة مش من المقرر المخزون"}
    diff = [{"wrong": s, "right": c}
            for s, c in zip(said, correct) if s != c]
    return {"ok": True, "false": True, "ratio": round(ratio, 2), "diff": diff,
            "correct": row.get("correct", ""),
            "verdict": ("العبارة غلط — الكلمة اللي غيّرت المعنى: "
                        + "، ".join(f"«{d['wrong']}» بدل «{d['right']}»" for d in diff)
                        if diff else "العبارة غلط — في كلمة ناقصة أو زايدة")}


def time_per_question(total_min: float, questions) -> dict:
    """توزيع وقت النموذج على الأسئلة حسب جهد كل سؤال (البند ٩٩٩)."""
    rows = [q for q in (questions or []) if float(q.get("weight", 0)) > 0]
    if not rows:
        return {"ok": False, "verdict": "مفيش أسئلة بوزن جهد"}
    total_min = float(total_min)
    if total_min <= 0:
        return {"ok": False, "verdict": "الوقت الكلي لازم يكون أكبر من صفر"}
    wsum = sum(float(q["weight"]) for q in rows)
    plan = [{"q": q.get("n", i + 1), "minutes": round(total_min * float(q["weight"]) / wsum, 1)}
            for i, q in enumerate(rows)]
    checkpoints = [{"at_percent": p, "at_minute": round(total_min * p / 100.0, 1)}
                   for p in (25, 50, 75)]
    return {"ok": True, "plan": plan, "checkpoints": checkpoints,
            "verdict": (f"{len(plan)} سؤال في {total_min:g} دقيقة — "
                        f"أطول سؤال {max(p['minutes'] for p in plan):g} دقيقة")}


def overdue(plan, spent_min: dict, elapsed_min: float) -> dict:
    """تنبيه لو الطالب استهلك وقت أكبر من حصة الأسئلة المجابة (البند ٩٩٩)."""
    if not plan:
        return {"ok": False, "verdict": "مفيش خطة وقت"}
    allowed = 0.0
    for row in plan:
        if str(row["q"]) in {str(k) for k in (spent_min or {})}:
            allowed += float(row["minutes"])
    over = round(float(elapsed_min) - allowed, 1)
    if over > 0:
        return {"ok": True, "over": over, "alert": True,
                "verdict": f"سبقت الخطة بـ{over:g} دقيقة — سرّع أو سيب السؤال ده وارجعله"}
    return {"ok": True, "over": over, "alert": False,
            "verdict": f"ماشي في الخطة (فاضل {-over:g} دقيقة عن الحصة)"}


def priority_list(tasks, days_left: int) -> dict:
    """أولويات الوقت الضيق: ثقل الدرجة × نقص الإتقان (البند ١٠٢٣)."""
    rows = []
    for t in tasks or []:
        name = str(t.get("name") or "").strip()
        if not name:
            continue
        weight = float(t.get("weight", 1))
        mastery = float(t.get("mastery", 0))
        rows.append({"name": name, "impact": round(weight * (100.0 - mastery) / 100.0, 2)})
    if not rows:
        return {"ok": False, "verdict": "مفيش مهام محددة"}
    rows.sort(key=lambda r: (-r["impact"], r["name"]))
    days = max(1, int(days_left))
    plan = []
    for i, r in enumerate(rows):
        plan.append({"day": (i % days) + 1, "task": r["name"], "impact": r["impact"]})
    return {"ok": True, "order": [r["name"] for r in rows], "plan": plan, "days": days,
            "verdict": f"ابدأ بـ{rows[0]['name']} — أعلى أثر في المجموع، خطة على {days} يوم"}


def low_result_reply(percent: float, weak_points) -> dict:
    """ردّ هادي على نتيجة ضعيفة + خطوتين النهاردة بس (البند ١٠٢٦)."""
    points = [str(p) for p in (weak_points or []) if str(p).strip()][:2]
    if not points:
        return {"ok": False, "verdict": "محتاج نقطتين ضعف محددين عشان الخطة تبقى عملية"}
    tone = "النتيجة مش حكم عليك، هي صورة للمكان اللي محتاج شغل"
    return {"ok": True, "percent": float(percent), "tone": tone, "today": points,
            "rule": "مفيش لوم ومفيش مبالغة — خطوتين بس النهاردة",
            "verdict": f"خطوتين النهاردة: {' ثم '.join(points)}"}


def kit_checklist() -> dict:
    """قائمة مستلزمات يوم الامتحان (البند ١٠٣٣)."""
    return {"ok": True, "items": list(KIT_ITEMS),
            "verdict": f"{len(KIT_ITEMS)} مستلزم — راجعها ليلة الامتحان وصباحه"}


def kit_ready(confirmed) -> dict:
    """تأكيد جاهزية المستلزمات خطوة بخطوة (البند ١٠٣٣)."""
    done = {_norm(c) for c in (confirmed or [])}
    missing = [i for i in KIT_ITEMS if _norm(i) not in done]
    return {"ok": not missing, "missing": missing,
            "verdict": ("كل المستلزمات جاهزة" if not missing
                        else "ناقص: " + "، ".join(missing))}


def arrival_plan(exam_time: str, travel_min: int, buffer_min: int = 30) -> dict:
    """موعد الخروج من البيت للوصول قبل اللجنة (البند ١٠٣٤)."""
    m = re.match(r"^(\d{1,2}):(\d{2})$", str(exam_time or "").strip())
    if not m:
        return {"ok": False, "verdict": "وقت الامتحان لازم يكون بالشكل HH:MM"}
    hh, mm = int(m.group(1)), int(m.group(2))
    if not (0 <= hh < 24 and 0 <= mm < 60):
        return {"ok": False, "verdict": "وقت الامتحان غير صالح"}
    if travel_min < 0 or buffer_min < 0:
        return {"ok": False, "verdict": "زمن الطريق والهامش لازم يكونوا موجبين"}
    arrive = hh * 60 + mm - buffer_min
    leave = arrive - int(travel_min)
    if leave < 0:
        return {"ok": False, "verdict": "الحساب بيرجع لليوم اللي قبله — راجع الأرقام"}
    fmt = lambda x: f"{x // 60:02d}:{x % 60:02d}"
    return {"ok": True, "leave_home": fmt(leave), "arrive_by": fmt(arrive),
            "steps": ("خروج في الميعاد", "وصول قبل اللجنة بالهامش",
                      "جلوس هادي ومراجعة سريعة لأخطاء السهو"),
            "verdict": f"اخرج {fmt(leave)} وتوصل {fmt(arrive)} — قبل الامتحان {buffer_min} دقيقة"}


def first_five_plan() -> dict:
    """خطة الدقائق الخمس الأولى بعد استلام الورقة (البند ١٠٣٥)."""
    return {"ok": True, "steps": list(FIRST_FIVE),
            "verdict": "٥ دقايق قراءة وتوزيع قبل أي كتابة — ممنوع البدء بالحل فورًا"}


def first_five_check(done) -> dict:
    """هل الطالب طبّق خطوات الدقائق الخمس (البند ١٠٣٥)."""
    have = {_norm(d) for d in (done or [])}
    missing = [s for s in FIRST_FIVE if _norm(s) not in have]
    return {"ok": not missing, "missing": missing,
            "verdict": ("طبّقت الخطوات الأربعة" if not missing
                        else "ناقص: " + "، ".join(missing))}


def time_plan(exam_min: int, review_min: int = 10) -> dict:
    """تقسيم زمن الامتحان لحل ومراجعة (البند ١٠٣٦)."""
    exam_min, review_min = int(exam_min), int(review_min)
    if exam_min <= 0:
        return {"ok": False, "verdict": "زمن الامتحان لازم يكون أكبر من صفر"}
    if review_min <= 0:
        return {"ok": False, "verdict": "لازم وقت مراجعة أكبر من صفر — الحل من غير مراجعة بيضيع درجات"}
    if review_min >= exam_min:
        return {"ok": False, "verdict": "وقت المراجعة أكبر من زمن الامتحان نفسه"}
    if exam_min >= 60 and review_min < 5:
        return {"ok": False, "verdict": "المراجعة أقل من ٥ دقايق في امتحان ساعة أو أكتر — قليل"}
    return {"ok": True, "solve_min": exam_min - review_min, "review_min": review_min,
            "rule": "آخر دقايق للمراجعة بس، ومتبدأش سؤال جديد معقد فيها",
            "verdict": f"حل {exam_min - review_min} دقيقة ومراجعة {review_min} دقيقة"}


def form_error_protocol() -> dict:
    """التصرف عند خطأ في بيانات الكراسة أو الترقيم (البند ١٠٣٧)."""
    return {"ok": True, "steps": list(FORM_ERROR_STEPS),
            "verdict": "بلّغ المراقب بهدوء واتبع الإجراء — ممنوع الشطب أو التمزيق"}


def calm_down_plan() -> dict:
    """تمرين تهدئة من خطوتين وسط اللجنة (البند ١٠٣٨)."""
    return {"ok": True, "steps": list(CALM_STEPS),
            "verdict": "تهدئة سريعة على المقعد ثم سؤال سهل لاستعادة الثقة"}


def ambiguous_question_protocol() -> dict:
    """التعامل مع سؤال غامض الصياغة (البند ١٠٣٩)."""
    return {"ok": True,
            "steps": ("اقرأ الجملة مرتين بهدوء", "فكّك الكلمات الأساسية والمطلوب",
                      "علّم على السؤال وانتقل لغيره", "ارجع له بذهن أهدأ وبوقت محدد"),
            "rule": "ممنوع تقف أكتر من حصة السؤال على عبارة واحدة",
            "verdict": "قراءة مرتين ثم تعليم وانتقال — مش وقوف طويل"}


def after_exam_protocol() -> dict:
    """تجنب المقارنة والنقاش بعد الخروج من اللجنة (البند ١٠٤١)."""
    return {"ok": True, "steps": list(AFTER_EXAM),
            "verdict": "ما تقارنش إجابات — المادة اللي بعدها أهم"}


def close_previous_subject(subject: str, next_subject: str = "") -> dict:
    """إغلاق ملف مادة انتهت والانتقال لمادة قادمة (البند ١٠٤٢)."""
    if not str(subject or "").strip():
        return {"ok": False, "verdict": "مفيش مادة منتهية محددة"}
    steps = [f"اقفل ملف {subject} — وقتها خلص", "خد راحة قصيرة",
             "خطوة بداية صغيرة للمادة الجاية بدل مراجعة اللي فات"]
    if str(next_subject or "").strip():
        steps.append(f"ابدأ {next_subject} بأسهل درس تعرفه")
    return {"ok": True, "steps": steps,
            "verdict": f"إغلاق {subject}" + (f" ثم بداية {next_subject}" if next_subject else "")}


def sleep_plan(exam_time: str, wake_before_min: int = 120, min_sleep_hours: float = 7.0) -> dict:
    """خطة النوم ليلة الامتحان (البند ١٠٤٣)."""
    m = re.match(r"^(\d{1,2}):(\d{2})$", str(exam_time or "").strip())
    if not m:
        return {"ok": False, "verdict": "وقت الامتحان لازم يكون بالشكل HH:MM"}
    exam = int(m.group(1)) * 60 + int(m.group(2))
    wake = exam - int(wake_before_min)
    if wake < 0:
        return {"ok": False, "verdict": "وقت الاستيقاظ بيرجع لليوم اللي قبله — راجع الأرقام"}
    latest_sleep = wake - int(round(float(min_sleep_hours) * 60))
    latest_study = latest_sleep - 30
    fmt = lambda x: f"{(x // 60) % 24:02d}:{x % 60:02d}"
    return {"ok": True, "wake": fmt(wake), "sleep_by": fmt(latest_sleep),
            "stop_studying": fmt(latest_study),
            "verdict": (f"اقفل المذاكرة {fmt(latest_study)} ونام {fmt(latest_sleep)} "
                        f"تصحى {fmt(wake)} — {min_sleep_hours:g} ساعات نوم على الأقل")}


def deferred_plan(deferred) -> dict:
    """ترتيب الأسئلة المؤجلة في الجولة الثانية (البند ١٠٤٥)."""
    rows = []
    for d in deferred or []:
        reason = str(d.get("reason") or "").strip()
        if reason not in ("صعب", "طويل", "يحتاج تفكير"):
            return {"ok": False, "verdict": f"سبب تأجيل غير معروف: {reason or 'فاضي'}"}
        rows.append({"q": d.get("q"), "reason": reason})
    if not rows:
        return {"ok": False, "verdict": "مفيش أسئلة مؤجلة"}
    order = {"طويل": 0, "يحتاج تفكير": 1, "صعب": 2}
    rows.sort(key=lambda r: (order[r["reason"]], str(r["q"])))
    return {"ok": True, "order": rows,
            "rule": "ابدأ بالأسهل أو الأقرب للحل في الجولة التانية",
            "verdict": "ترتيب الجولة الثانية: " + "، ".join(str(r["q"]) for r in rows)}


def answer_change_verdict(reason: str) -> dict:
    """هل يجوز تغيير الإجابة في آخر دقيقة (البند ١٠٤٦)."""
    text = _norm(reason)
    if not text:
        return {"ok": False, "allowed": False, "verdict": "مفيش سبب — سيب إجابتك زي ما هي"}
    explicit = re.search(r"(خطأ صريح|غلط في المعلومة|قرأت السؤال غلط|معلومة غلط|نسيت شرط)", text)
    vague = re.search(r"(تردد|شك|قلق|زميلي|مقارنة|حاسس)", text)
    if explicit:
        return {"ok": True, "allowed": True, "rules": list(CHANGE_RULE),
                "verdict": "التغيير مسموح — السبب واضح ومحدد"}
    if vague:
        return {"ok": True, "allowed": False, "rules": list(CHANGE_RULE),
                "verdict": "ما تغيّرش — ده تردد مش سبب"}
    return {"ok": False, "allowed": False, "verdict": "السبب مش واضح — الأصل الثبات على الإجابة"}


def recall_fallback(topic: str, lesson_elements) -> dict:
    """خطة استدعاء معلومة ناسية من عناصر الدرس (البند ١٠٤٧)."""
    elements = [str(e) for e in (lesson_elements or []) if str(e).strip()]
    if not elements:
        return {"ok": False, "verdict": "مفيش عناصر درس مخزنة تنشّط الذاكرة"}
    return {"ok": True, "topic": topic, "elements": elements,
            "steps": ("استدعِ عناصر الدرس المرتبطة", "اكتب اللي فاكره بدقة",
                      "كمّل باقي الورقة وارجع بعدين"),
            "verdict": f"{len(elements)} عنصر مرتبط بـ{topic} — اكتب اللي فاكره وكمّل"}


def marker_eye_check(answers) -> dict:
    """مراجعة الورقة بعين المصحح قبل التسليم (البند ١٠٤٨)."""
    rows = []
    for a in answers or []:
        q = a.get("q")
        text = str(a.get("answer") or "").strip()
        required = [str(r) for r in (a.get("required") or []) if str(r).strip()]
        if not text:
            rows.append({"q": q, "issue": "فاضي"})
            continue
        missing = [r for r in required if _norm(r) not in _norm(text)]
        if missing:
            rows.append({"q": q, "issue": "ناقص: " + "، ".join(missing)})
    if not answers:
        return {"ok": False, "verdict": "مفيش إجابات للمراجعة"}
    return {"ok": not rows, "issues": rows,
            "rule": "كل نقطة مكتوبة لازم تجاوب عن السؤال، مش كلام عام",
            "verdict": ("كل إجابة فيها المطلوب المباشر" if not rows
                        else f"{len(rows)} إجابة محتاجة مراجعة")}


def long_question_decision(estimated_min: float, remaining_min: float, left: int) -> dict:
    """قرار في سؤال طويل وسط زمن محدود (البند ١٠٥٣)."""
    if remaining_min <= 0:
        return {"ok": False, "verdict": "مفيش وقت فاضل"}
    fair = round(float(remaining_min) / max(1, int(left)), 1)
    if float(estimated_min) <= fair:
        return {"ok": True, "decision": "ابدأ", "fair_share": fair,
                "verdict": f"السؤال يستاهل {estimated_min:g} دقيقة وحصته {fair:g} — ابدأ"}
    return {"ok": True, "decision": "خطوتين أو أجّل", "fair_share": fair,
            "steps": ("اكتب الخطوتين الأساسيتين بسرعة", "لو لسه طويل، علّمه وارجعله"),
            "verdict": f"السؤال محتاج {estimated_min:g} دقيقة وحصته {fair:g} — متغرقش فيه"}


def hard_first_question() -> dict:
    """التعامل مع سؤال صعب في أول الورقة (البند ١٠٥٤)."""
    return {"ok": True,
            "steps": ("صعوبة سؤال واحد مش معناها إن الورقة كلها صعبة",
                      "انتقل فورًا للأسئلة اللي تعرفها",
                      "ارجع للسؤال الصعب بعد ما تطمن على اللي فاهمه"),
            "verdict": "متوقفش عند أول سؤال صعب — كمّل وارجع"}


def number_audit(required, answered) -> dict:
    """حصر أرقام الأسئلة المجابة مقابل المطلوبة قبل التسليم (البند ١٠٥٥)."""
    req = [str(r) for r in (required or [])]
    got = {str(a) for a in (answered or [])}
    if not req:
        return {"ok": False, "verdict": "مفيش قائمة أسئلة مطلوبة"}
    missing = [r for r in req if r not in got]
    return {"ok": not missing, "missing": missing,
            "verdict": ("كل الأسئلة متجابة" if not missing
                        else "لسه فاضل: " + "، ".join(missing))}


def careless_errors_top(history, limit: int = 3) -> dict:
    """أكثر أخطاء السهو تكرارًا قبل دخول اللجنة (البند ١٠٥٩)."""
    counts = {}
    for h in history or []:
        key = str(h.get("error") or "").strip()
        if key:
            counts[key] = counts.get(key, 0) + 1
    if not counts:
        return {"ok": False, "verdict": "مفيش أخطاء سهو مسجلة"}
    top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
    return {"ok": True, "top": [{"error": e, "count": c} for e, c in top],
            "verdict": "اقرا القائمة قبل اللجنة: " + "، ".join(e for e, _ in top)}


MAX_FOCUS_POINTS = 3


def revision_pack(points, extra_materials=None) -> dict:
    """١٠٥٦: حصر مراجعة صباح الامتحان في ملخص مركّز، والمراجع الثقيلة تفضل في البيت."""
    focus = [str(p).strip() for p in (points or []) if str(p).strip()]
    if not focus:
        return {"ok": False, "verdict": "محتاج نقاط الملخص المركّز الأول — مش هرتّب حقيبة فاضية"}
    over = focus[MAX_FOCUS_POINTS:]
    keep = focus[:MAX_FOCUS_POINTS]
    extra = [str(m).strip() for m in (extra_materials or []) if str(m).strip()]
    return {"ok": True, "carry": keep, "leave_home": over + extra,
            "limit": MAX_FOCUS_POINTS,
            "rule": "ملخص واحد مركّز فقط — مفيش تكديس ورقي ولا ذهني صباح الامتحان",
            "verdict": (f"هتحمل {len(keep)} نقطة في ملخص واحد"
                        + (f" وتسيب {len(over) + len(extra)} حاجة في البيت"
                           if over or extra else ""))}

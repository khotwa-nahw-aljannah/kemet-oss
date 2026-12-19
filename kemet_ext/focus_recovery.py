"""خريطة الضعف والتركيز والتسويف (gemini 15، ٣٨ بندًا): خريطة الفروع الأضعف، أثر العلة،
مقارنة الأسبوع وبداية/نهاية الجلسة، الدروس المتأثرة بالانقطاع، أسباب خارج البيانات،
توزيع الدقائق بالأوزان، تعديل الخطة عند التأخر، مكافأة هادئة، نشاط خفيف عند الفتور،
اختبار ٣ دقائق، زاوية واحدة، سبب النفور، أوقات هدوء البيت، المقاطعات، مقاومة الضوضاء،
إعادة ضبط الذهن، قياس الإنجاز والكفاءة، التضخيم الوهمي، المهام المؤجلة، سؤال واحد
بدل المماطلة، تجنب المزاج المثالي، تقصير الجلسة، عقبة السؤال الأول، التسويف بين المواد،
سبب التأجيل بكلمة، المهام المفتوحة، خطوة ختامية، كثرة الخيارات، الملل من التكرار،
وقت نهاية واضح، من التفكير للكتابة، بداية بلا كمالية، المشتتات الصغيرة، الجمود،
ووقت قصير للخروج من المماطلة.

القاعدة: خطوة واحدة صغيرة قابلة للتنفيذ، والسبب يتقال قبل الحل.
"""
from __future__ import annotations

import re


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def _lst(v) -> list:
    return [_w(x) for x in (v or []) if _w(x)]


def weak_branches_map(branches) -> dict:
    """١٨٠١: خريطة الفروع الأضعف في المادة."""
    rows = [r for r in (branches or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش فروع"}
    ordered = sorted(rows, key=lambda r: float(r.get("score") or 0))
    return {"ok": True, "weakest": [_w(r.get("branch")) for r in ordered[:3]],
            "map": {_w(r.get("branch")): r.get("score") for r in rows},
            "verdict": "أضعف الفروع: " + "، ".join(_w(r.get("branch")) for r in ordered[:3])}


def reasoning_trace(question: str, answer: str, reason: str = "", valid: bool = False) -> dict:
    """١٨٠٣: تتبع أثر العلة النحوية أو البلاغية في التعليل."""
    q, a = _w(question), _w(answer)
    if not q or not a:
        return {"ok": False, "verdict": "محتاج السؤال والإجابة"}
    r = _w(reason)
    if not r:
        return {"ok": False, "verdict": "إجابة بلا تعليل — العلة مش ظاهرة"}
    if not valid:
        return {"ok": False, "reason": r,
                "verdict": f"التعليل «{r}» مش صحيح رغم إن الإجابة سليمة ظاهريًا"}
    return {"ok": True, "reason": r, "verdict": f"التعليل «{r}» صحيح"}


def week_comparison(this_week: float, last_week: float) -> dict:
    """١٨١٢: مقارنة الأداء بالأسبوع الماضي."""
    try:
        a, b = float(this_week), float(last_week)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "النسب لازم أرقام"}
    if not (0 <= a <= 1 and 0 <= b <= 1):
        return {"ok": False, "verdict": "النسب بين ٠ و١"}
    diff = a - b
    trend = "تحسن" if diff > 0.02 else ("تراجع" if diff < -0.02 else "ثابت")
    return {"ok": True, "trend": trend, "diff": round(diff, 2),
            "verdict": f"مقارنة الأسبوع: {trend} ({round(diff * 100)}%)"}


def session_drift(start_accuracy: float, end_accuracy: float) -> dict:
    """١٨١٥: مقارنة بداية الجلسة بنهايتها."""
    try:
        s, e = float(start_accuracy), float(end_accuracy)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "النسب لازم أرقام"}
    if not (0 <= s <= 1 and 0 <= e <= 1):
        return {"ok": False, "verdict": "النسب بين ٠ و١"}
    drop = s - e
    return {"ok": True, "drop": round(drop, 2), "fatigue": drop > 0.15,
            "verdict": (f"الدقة نزلت {round(drop * 100)}% في آخر الجلسة — إرهاق، اقفل بمراجعة قصيرة"
                        if drop > 0.15 else "الدقة ثابتة طول الجلسة")}


def interruption_effect(lessons, gap_days: int, subject: str = "") -> dict:
    """١٨٢٣: الدروس الأكثر تأثرًا بالانقطاع."""
    ls = _lst(lessons)
    try:
        g = int(gap_days)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الأيام لازم رقم"}
    if not ls or g < 0:
        return {"ok": False, "verdict": "محتاج الدروس وأيامًا موجبة"}
    affected = ls[-3:] if g >= 7 else ls[-1:]
    return {"ok": True, "affected": affected, "gap": g,
            "verdict": f"بعد انقطاع {g} يوم — أول مراجعة: {'، '.join(affected)}"}


def outside_data_cause(performance_drop: float, signals) -> dict:
    """١٨٢٥: هبوط سببه خارج البيانات (إرهاق، نوم، ظروف)."""
    try:
        d = float(performance_drop)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "نسبة الهبوط لازم رقم"}
    sg = _lst(signals)
    if d < 0:
        return {"ok": False, "verdict": "قيمة غير صالحة"}
    if d > 0.2 and sg:
        return {"ok": True, "outside": True, "signals": sg,
                "verdict": "الهبوط مرتبط بإشارات خارجية — ما نحكمش على المستوى من الجلسة دي"}
    return {"ok": True, "outside": False, "verdict": "الهبوط جوه نطاق التذبذب العادي"}


def minutes_by_weight(branches, total_minutes: int) -> dict:
    """١٨٣٤: توزيع الدقائق حسب وزن الفروع."""
    rows = [r for r in (branches or []) if isinstance(r, dict)]
    try:
        total = int(total_minutes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الدقايق لازم رقم"}
    if not rows or total < 1:
        return {"ok": False, "verdict": "محتاج فروع ودقايق موجبة"}
    weights = [float(r.get("weight") or 0) for r in rows]
    s = sum(weights)
    if s <= 0:
        return {"ok": False, "verdict": "الأوزان صفر — مفيش توزيع"}
    plan = {_w(r.get("branch")): round(total * float(r.get("weight") or 0) / s) for r in rows}
    return {"ok": True, "plan": plan, "total": total,
            "verdict": f"توزيع {total} دقيقة على {len(rows)} فرع بالأوزان"}


def adjust_daily_plan(delayed_minutes: int, planned) -> dict:
    """١٨٣٦: تعديل الخطة اليومية عند تأخر المواعيد."""
    try:
        d = int(delayed_minutes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الدقايق لازم رقم"}
    items = _lst(planned)
    if d < 0 or not items:
        return {"ok": False, "verdict": "محتاج تأخيرًا موجبًا وخطة"}
    keep = items[: max(1, len(items) - 1)] if d >= 30 else items
    dropped = [x for x in items if x not in keep]
    return {"ok": True, "keep": keep, "dropped": dropped,
            "verdict": (f"تأخير {d} دقيقة — اتشال {len(dropped)} بند والخطة اتصغرت"
                        if dropped else f"تأخير {d} دقيقة — الخطة زي ما هي")}


def quiet_reward(step: str) -> dict:
    """١٨٥٥: مكافأة هادئة بعد إنجاز خطوة صغيرة."""
    s = _w(step)
    if not s:
        return {"ok": False, "verdict": "محتاج الخطوة"}
    return {"ok": True, "reward": "وقفة قصيرة و«خلصت خطوة» — بلا احتفال كبير",
            "verdict": f"مكافأة هادئة بعد «{s}»"}


def low_energy_activity(mood: str) -> dict:
    """١٨٥٨: نشاط خفيف عند فتور النفس."""
    m = _w(mood)
    if not m:
        return {"ok": False, "verdict": "محتاج الحالة"}
    return {"ok": True, "activity": "قراءة سريعة أو سماع شرح ٥ دقايق",
            "verdict": "نشاط خفيف بلا كتابة أو حل ثقيل"}


def three_minute_test(rule: str) -> dict:
    """١٨٦٠: اختبار قاعدة أو خطوة في ٣ دقايق."""
    r = _w(rule)
    if not r:
        return {"ok": False, "verdict": "محتاج القاعدة"}
    return {"ok": True, "task": f"اختبر «{r}» بسؤال واحد في ٣ دقايق",
            "verdict": "مهمة ٣ دقايق جاهزة"}


def single_angle(lesson: str, angles) -> dict:
    """١٨٦٣: زاوية واحدة فقط من الدرس الكبير."""
    l = _w(lesson)
    as_ = _lst(angles)
    if not l or not as_:
        return {"ok": False, "verdict": "محتاج الدرس وزواياه"}
    return {"ok": True, "angle": as_[0],
            "verdict": f"ابدأ بزاوية واحدة من «{l}»: {as_[0]}"}


def aversion_cause(cause: str) -> dict:
    """١٨٦٧: سبب النفور قبل محاولة كسره."""
    c = _w(cause)
    table = {"صعوبة": "قسّم لأصغر خطوة",
             "ملل": "غيّر شكل النشاط",
             "خوف من الفشل": "ابدأ بسؤال تعرفه",
             "إرهاق": "نشاط خفيف أو راحة"}
    if not c:
        return {"ok": False, "verdict": "محتاج السبب — ما نبدأش قبل ما نعرفه"}
    if c not in table:
        return {"ok": False, "causes": list(table), "verdict": "سبب غير معروف"}
    return {"ok": True, "cause": c, "fix": table[c], "verdict": f"النفور من {c} → {table[c]}"}


def quiet_hours_tasks(tasks, quiet: bool) -> dict:
    """١٨٧٧: استثمار أوقات هدوء البيت للمهام الأدق."""
    its = _lst(tasks)
    if not its:
        return {"ok": False, "verdict": "مفيش مهام"}
    if quiet:
        return {"ok": True, "task": its[0],
                "verdict": f"وقت هدوء — ابدأ بالمهمة الأدق: «{its[0]}»"}
    return {"ok": True, "task": its[-1],
            "verdict": f"وقت صخب — ابدأ بمهمة أخف: «{its[-1]}»"}


def family_call_handling() -> dict:
    """١٨٧٩: التعامل مع النداء الأسري السريع."""
    return {"ok": True, "step": "قوم للطلب، وارجع بنفس السؤال اللي وقفت عنده",
            "verdict": "مقاطعة أسري ة قصيرة مش نهاية الجلسة"}


def noise_resistant_tasks(tasks) -> dict:
    """١٨٨٣: مهام مقاومة للتشتت وقت الضوضاء."""
    its = _lst(tasks)
    if not its:
        return {"ok": False, "verdict": "مفيش مهام"}
    light = [x for x in its if "حفظ" not in x and "تسميع" not in x]
    return {"ok": bool(light), "tasks": light or its[:1],
            "verdict": "مهام كتابة/مراجعة بدل الحفظ وقت الضوضاء"}


def reset_after_noise() -> dict:
    """١٨٨٨: إعادة ضبط الذهن بعد ضوضاء مفاجئة."""
    return {"ok": True, "steps": ["اقفل الصوت", "اكتب السطر اللي وقفت عنده", "ارجع من نفس النقطة"],
            "verdict": "خطوات إعادة الضبط جاهزة"}


def repeated_interruptions(count: int, limit: int = 3) -> dict:
    """١٨٩٣: تهدئة أثر المقاطعات المتتابعة."""
    try:
        c, l = int(count), int(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if c < 0 or l < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    if c >= l:
        return {"ok": True, "pause": True,
                "verdict": f"{c} مقاطعة — اقفل الجلسة بمراجعة دقيقة وابدأ بعدين"}
    return {"ok": True, "pause": False, "verdict": "المقاطعات في الحد الطبيعي"}


def completion_vs_time(done_items: int, planned_items: int, minutes_used: int) -> dict:
    """١٩٠٢: نسبة الإنجاز مقابل الوقت المخطط."""
    try:
        d, p, m = int(done_items), int(planned_items), int(minutes_used)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if min(d, p, m) < 0 or p < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    rate = d / p
    return {"ok": rate >= 0.5, "rate": round(rate, 2), "minutes": m,
            "verdict": (f"{round(rate * 100)}% إنجاز في {m} دقيقة" if rate >= 0.5
                        else f"{round(rate * 100)}% إنجاز في {m} دقيقة — الوقت مش مستغل")}


def study_hour_efficiency(minutes_focused: int, minutes_total: int) -> dict:
    """١٩٠٩: كفاءة الساعة الدراسية."""
    try:
        f, t = int(minutes_focused), int(minutes_total)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الدقايق مطلوبة"}
    if t < 1 or f < 0 or f > t:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    eff = f / t
    return {"ok": eff >= 0.6, "efficiency": round(eff, 2),
            "verdict": (f"كفاءة {round(eff * 100)}% — ساعة {t} دقيقة مش كلها مذاكرة"
                        if eff < 0.6 else f"كفاءة {round(eff * 100)}%")}


def inflation_check(claimed_minutes: int, actual_focused: int) -> dict:
    """١٩١٠: التضخيم الوهمي لحجم المذاكرة."""
    try:
        c, a = int(claimed_minutes), int(actual_focused)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الدقايق مطلوبة"}
    if c < 1 or a < 0:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    share = a / c
    return {"ok": share >= 0.6, "share": round(share, 2),
            "verdict": (f"قال {c} دقيقة وفعليًا {a} مركّزة — تضخيم" if share < 0.6
                        else f"{a} من {c} دقيقة مركّزة")}


def deferred_reminder(deferred) -> dict:
    """١٩٢٤: تذكير هادئ بما اتأجل."""
    ds = _lst(deferred)
    if not ds:
        return {"ok": True, "count": 0, "verdict": "مفيش مهام مؤجلة"}
    return {"ok": True, "count": len(ds), "first": ds[0],
            "verdict": f"{len(ds)} مهمة مؤجلة — نبدأ بـ«{ds[0]}» في ٥ دقايق"}


def one_question_start(question: str) -> dict:
    """١٩٢٦: استبدال المماطلة بسؤال واحد مباشر."""
    q = _w(question)
    if not q:
        return {"ok": False, "verdict": "محتاج سؤالًا واحدًا"}
    return {"ok": True, "question": q, "verdict": f"ابدأ بسؤال واحد: «{q}»"}


def no_perfect_mood(mood: str) -> dict:
    """١٩٢٩: تجنب ربط المذاكرة بمزاج مثالي."""
    m = _w(mood)
    if not m:
        return {"ok": False, "verdict": "محتاج الحالة"}
    perfect = ("مزاجي مش رايق", "لازم أكون فايق", "مش مركز خالص")
    hit = any(p in m for p in perfect)
    if hit:
        return {"ok": False, "verdict": "انتظار مزاج مثالي = تأجيل دائم — ابدأ ٥ دقايق بس"}
    return {"ok": True, "verdict": "الحالة مش عائق"}


def shorter_session_test(planned_minutes: int, committed: bool) -> dict:
    """١٩٣٣: أثر تقصير مدة الجلسة على الالتزام."""
    try:
        p = int(planned_minutes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الدقايق لازم رقم"}
    if p < 1:
        return {"ok": False, "verdict": "قيمة غير صالحة"}
    return {"ok": bool(committed), "planned": p,
            "verdict": (f"جلسة {p} دقيقة والالتزام متحقق" if committed
                        else f"{p} دقيقة طويلة على الالتزام — قصّرها لـ١٠")}


def first_question_block() -> dict:
    """١٩٣٤: تجاوز عقبة السؤال الأول."""
    return {"ok": True, "step": "اكتب أول سطر من الحل ولو غلط",
            "verdict": "عقبة السؤال الأول بتتكسر بالكتابة مش بالتفكير"}


def subject_transition_delay(delay_minutes: int, limit: int = 10) -> dict:
    """١٩٣٥: التسويف عند الانتقال بين مادتين."""
    try:
        d, l = int(delay_minutes), int(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if d < 0 or l < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    return {"ok": d <= l, "delay": d,
            "verdict": (f"وقفة {d} دقيقة قبل المادة التانية — طويلة" if d > l
                        else "الانتقال سريع")}


def delay_reason_one_word(reason: str) -> dict:
    """١٩٤٠: سبب التأجيل في كلمة واحدة صادقة."""
    r = _w(reason)
    if not r:
        return {"ok": False, "verdict": "محتاج كلمة واحدة: تعبان؟ خايف؟ مش فاهم؟ مش عايز؟"}
    word = r.split()[0]
    return {"ok": True, "reason": word, "verdict": f"سبب التأجيل: {word}"}


def open_tasks_lightening(tasks) -> dict:
    """١٩٥٢: تخفيف ثقل المهام المفتوحة غير المحددة."""
    its = _lst(tasks)
    if not its:
        return {"ok": False, "verdict": "مفيش مهام مفتوحة"}
    bounded = [f"{t} — ١٥ دقيقة" for t in its[:3]]
    return {"ok": True, "bounded": bounded,
            "verdict": f"{len(its)} مهمة مفتوحة اتحددت بوقت (أول ٣)"}


def closing_step(step: str = "اكتب سطر: وقفت هنا") -> dict:
    """١٩٥٤: خطوة ختامية صغيرة لإنهاء حالة التوقف."""
    s = _w(step)
    if not s:
        return {"ok": False, "verdict": "محتاج خطوة ختامية"}
    return {"ok": True, "step": s, "verdict": f"خطوة الخروج: {s}"}


def too_many_options(options) -> dict:
    """١٩٥٧: التسويف عند كثرة الخيارات."""
    opts = _lst(options)
    if not opts:
        return {"ok": False, "verdict": "مفيش خيارات"}
    if len(opts) <= 2:
        return {"ok": True, "chosen": opts, "verdict": "الخيارات محدودة"}
    return {"ok": True, "chosen": opts[:1],
            "verdict": f"{len(opts)} خيار — اختار واحد بس: «{opts[0]}»"}


def repetition_boredom(repeats: int, limit: int = 3) -> dict:
    """١٩٥٨: التسويف المرتبط بالملل من التكرار."""
    try:
        r, l = int(repeats), int(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if r < 0 or l < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    if r >= l:
        return {"ok": True, "bored": True,
                "verdict": f"{r} تكرار لنفس النشاط — غيّر الشكل (بطاقات/سؤال شفهي)"}
    return {"ok": True, "bored": False, "verdict": "التكرار لسه مقبول"}


def clear_end_time(minutes: int, has_end: bool) -> dict:
    """١٩٥٩: وقت نهاية واضح لتفادي المماطلة."""
    try:
        m = int(minutes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الدقايق لازم رقم"}
    if m < 1:
        return {"ok": False, "verdict": "قيمة غير صالحة"}
    return {"ok": bool(has_end), "minutes": m,
            "verdict": (f"جلسة {m} دقيقة بوقت نهاية واضح" if has_end
                        else "مفيش وقت نهاية — المذاكرة هتبان بلا آخر")}


def thinking_to_writing() -> dict:
    """١٩٦٣: كسر التسويف بالانتقال من التفكير للكتابة."""
    return {"ok": True, "step": "اكتب أول ٣ كلمات من الحل دلوقتي",
            "verdict": "الكتابة بتكسر التفكير الدائري"}


def imperfect_start() -> dict:
    """١٩٦٤: خطوة بداية خالية من الكمال."""
    return {"ok": True, "step": "اكتب مسودة وحشة وقصّرها بعدين",
            "verdict": "بداية بلا كمالية"}


def small_distractions(minutes_lost: int, limit: int = 15) -> dict:
    """١٩٦٨: أثر المشتتات الصغيرة على المماطلة."""
    try:
        m, l = int(minutes_lost), int(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الدقايق مطلوبة"}
    if m < 0 or l < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    return {"ok": m <= l, "lost": m,
            "verdict": (f"ضاع {m} دقيقة في مشتتات صغيرة — يتراكم" if m > l
                        else f"{m} دقيقة مشتتات — مقبول")}


def freeze_action() -> dict:
    """١٩٦٩: إجراء بسيط عند الشعور بالجمود."""
    return {"ok": True, "action": "افتح الكتاب على الصفحة واقرأ أول سطرين بصوت",
            "verdict": "إجراء خروج من الجمود"}


def short_exit(minutes: int = 5) -> dict:
    """١٩٧٤: وقت قصير للخروج من المماطلة."""
    try:
        m = int(minutes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الدقايق لازم رقم"}
    if not 1 <= m <= 15:
        return {"ok": False, "verdict": "الوقت بين ١ و١٥ دقيقة"}
    return {"ok": True, "minutes": m, "verdict": f"جلسة خروج {m} دقايق بس"}

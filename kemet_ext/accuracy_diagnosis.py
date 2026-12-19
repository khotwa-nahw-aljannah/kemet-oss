"""تشخيص الدقة والتوقع (gemini 14، ١٧ بندًا): التسرع في قراءة المطلوب، الفروع المنسية،
أخطاء الخطوات الانتقالية، تمييز الحالات المتشابهة، قراءة شهرية للتوقع وخطوة تأكيد،
ومقارنات عبر الزمن (المركبة، الاختبارات القصيرة، جودة التعليل)، وربط أولوية المذاكرة
بنوع الخطأ، وترتيب الأسئلة من السدادة للتوسع، ونقاط المراجعة قبل درس جديد، والفجوة
الزمنية لمعالجة ضعف، وقائمة «أول ما أبدأ به»، وأولوية الدروس المتشابهة، وتنبيه المحاولات
المتقاربة، وأثر نقص بيانات الاختبار المحاكي.

القاعدة: الخطأ بيتشخّص من نوعه مش من عدده، والتوقع بيتقال بثقة صريحة وحدوده.
"""
from __future__ import annotations

import re


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def _lst(v) -> list:
    return [_w(x) for x in (v or []) if _w(x)]


def rushed_reading(question: str, answer: str, addresses_task: bool) -> dict:
    """١٦٨١: إجابة صحيحة علميًا لكنها مش بتحل المطلوب."""
    q, a = _w(question), _w(answer)
    if not q or not a:
        return {"ok": False, "verdict": "محتاج السؤال والإجابة"}
    if addresses_task:
        return {"ok": True, "off_task": False, "verdict": "الإجابة بتحل المطلوب"}
    return {"ok": True, "off_task": True,
            "verdict": "الإجابة صحيحة علميًا بس مش بترد على المطلوب — اقرأ المطلوب الأول"}


def forgotten_branches(subject: str, branches, studied) -> dict:
    """١٦٩٠: الفروع المنسية داخل المادة."""
    bs = _lst(branches)
    st = {_w(x) for x in (studied or []) if _w(x)}
    if not bs:
        return {"ok": False, "verdict": "محتاج فروع المادة"}
    missing = [b for b in bs if b not in st]
    return {"ok": not missing, "subject": _w(subject), "missing": missing,
            "verdict": (f"{len(missing)} فرع مش متذاكر: {'، '.join(missing)}" if missing
                        else "كل الفروع متغطية")}


def transition_steps_error(steps, error_index: int = 0) -> dict:
    """١٧٠٢: الخطأ في خطوة انتقالية بين أول الحل وآخره."""
    ss = _lst(steps)
    try:
        i = int(error_index)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "موضع الخطأ لازم رقم"}
    if len(ss) < 3:
        return {"ok": False, "verdict": "محتاج ٣ خطوات على الأقل"}
    if not 2 <= i <= len(ss) - 1:
        return {"ok": True, "transition_error": False,
                "verdict": "الخطأ مش في خطوة انتقالية (أول أو آخر خطوة)"}
    return {"ok": True, "transition_error": True, "step": ss[i - 1],
            "verdict": f"الخطأ في خطوة انتقالية: «{ss[i - 1]}» — تدرب على الخطوات الوسطى"}


def similar_cases(student_case: str, question_case: str, matches: bool) -> dict:
    """١٧٠٣: تمييز الحالات المتشابهة."""
    a, b = _w(student_case), _w(question_case)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج الحالتين"}
    return {"ok": bool(matches), "student": a, "question": b,
            "verdict": ("القاعدة تنطبق على الحالة" if matches
                        else f"الطالب طبّق قاعدة «{a}» على حالة «{b}» — لازم تمييز الحالات")}


def monthly_forecast_readings(readings) -> dict:
    """١٧٣٦: قراءة شهرية مبسطة لتطور التوقع."""
    rows = [r for r in (readings or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش قراءات"}
    vals = [float(r.get("value") or 0) for r in rows]
    trend = "تحسن" if vals[-1] > vals[0] else ("تراجع" if vals[-1] < vals[0] else "ثابت")
    return {"ok": True, "trend": trend, "from": vals[0], "to": vals[-1], "months": len(vals),
            "verdict": f"القراءة الشهرية: {trend} من {vals[0]} لـ{vals[-1]}"}


def forecast_confirm_step(step: str = "") -> dict:
    """١٧٣٨: إغلاق قراءة التوقع بخطوة تأكيد واحدة."""
    s = _w(step)
    if not s:
        return {"ok": False, "verdict": "قراءة بلا خطوة تأكيد — محتاج خطوة واحدة واضحة"}
    return {"ok": True, "step": s, "verdict": f"خطوة التأكيد: {s}"}


def compound_accuracy_over_time(periods) -> dict:
    """١٧٤٤: الدقة في الأسئلة المركبة عبر الزمن."""
    rows = [r for r in (periods or []) if isinstance(r, dict)]
    if len(rows) < 2:
        return {"ok": False, "verdict": "محتاج فترتين على الأقل"}
    direct = [float(r.get("direct") or 0) for r in rows]
    compound = [float(r.get("compound") or 0) for r in rows]
    gap = (direct[-1] - direct[0]) - (compound[-1] - compound[0])
    return {"ok": True, "compound_lagging": gap > 0.1,
            "verdict": ("التحسن في المباشر أسرع من المركب — يحتاج تدريب ربط" if gap > 0.1
                        else "المركب بيتحسن زي المباشر")}


def quiz_series_over_time(scores) -> dict:
    """١٧٥٢: أداء الاختبارات القصيرة عبر الزمن."""
    vals = []
    for s in (scores or []):
        try:
            vals.append(float(s))
        except (TypeError, ValueError):
            return {"ok": False, "verdict": "الدرجات لازم أرقام"}
    if len(vals) < 2:
        return {"ok": False, "verdict": "محتاج اختبارين على الأقل"}
    trend = "تحسن" if vals[-1] > vals[0] else ("تراجع" if vals[-1] < vals[0] else "ثابت")
    return {"ok": True, "trend": trend, "first": vals[0], "last": vals[-1],
            "verdict": f"سلسلة الاختبارات: {trend}"}


def reasoning_quality_over_time(samples) -> dict:
    """١٧٥٤: جودة التعليل عبر الفترات."""
    vals = []
    for s in (samples or []):
        try:
            vals.append(float(s))
        except (TypeError, ValueError):
            return {"ok": False, "verdict": "الجودة لازم أرقام"}
    if len(vals) < 2:
        return {"ok": False, "verdict": "محتاج قياسين على الأقل"}
    improved = vals[-1] > vals[0]
    return {"ok": True, "improved": improved, "from": vals[0], "to": vals[-1],
            "verdict": ("التعليل بيتحسن — انتقال من الحفظ للفهم" if improved
                        else "التعليل مش بيتحسن — يتراجع بالشرح لا بالحفظ")}


def priority_by_error_kind(lesson: str, error_kind: str) -> dict:
    """١٧٦٤: ربط أولوية المذاكرة بنوع الخطأ الغالب."""
    l, k = _w(lesson), _w(error_kind)
    table = {"حفظ": "مراجعة متباعدة وتسميع",
             "فهم": "شرح من جديد بأمثلة",
             "تطبيق": "تمارين متدرجة",
             "قراءة سؤال": "تدريب على تحليل المطلوب",
             "سرعة": "جلسات مؤقتة"}
    if not l or not k:
        return {"ok": False, "verdict": "محتاج الدرس ونوع الخطأ"}
    if k not in table:
        return {"ok": False, "kinds": list(table), "verdict": "نوع خطأ غير معروف"}
    return {"ok": True, "lesson": l, "approach": table[k],
            "verdict": f"{l}: الخطأ من نوع {k} → {table[k]}"}


def practice_order(level: str) -> dict:
    """١٧٦٥: ترتيب الأسئلة من السدادة للتوسع."""
    lv = _w(level)
    if lv not in ("متعثر", "متوسط", "متقدم"):
        return {"ok": False, "levels": ["متعثر", "متوسط", "متقدم"], "verdict": "مستوى غير معروف"}
    order = (["سؤال مباشر", "سؤال بخطوتين", "سؤال ربط"] if lv == "متعثر"
             else ["سؤال بخطوتين", "سؤال ربط", "سؤال استنتاج"] if lv == "متوسط"
             else ["سؤال ربط", "سؤال استنتاج", "سؤال مقارنة"])
    return {"ok": True, "level": lv, "order": order,
            "verdict": f"ترتيب {lv}: {' → '.join(order)}"}


def pre_lesson_review(prerequisites) -> dict:
    """١٧٦٧: نقاط المراجعة السريعة قبل درس جديد."""
    ps = _lst(prerequisites)
    if not ps:
        return {"ok": True, "review": [], "verdict": "مفيش متطلبات سابقة معلنة"}
    return {"ok": True, "review": ps[:3],
            "verdict": f"{min(len(ps), 3)} نقطة مراجعة سريعة قبل الدرس"}


def weakness_time_gap(weakness: str, days_needed: int = 0) -> dict:
    """١٧٦٩: الفجوة الزمنية اللازمة لمعالجة نقطة ضعف."""
    w = _w(weakness)
    if not w:
        return {"ok": False, "verdict": "محتاج نقطة الضعف"}
    try:
        d = int(days_needed)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الأيام لازم رقم"}
    if d < 0:
        return {"ok": False, "verdict": "قيمة غير صالحة"}
    if d == 0:
        return {"ok": False, "estimate": "٣ أيام كحد أدنى",
                "verdict": "«تتحل بكرة» تقدير غير واقعي — محتاج أيام مش ساعات"}
    return {"ok": True, "weakness": w, "days": d, "verdict": f"{w}: {d} يوم بمراجعتين"}


def comeback_list(items) -> dict:
    """١٧٧٤: قائمة «أول ما أبدأ به بعد العودة»."""
    its = _lst(items)
    if not its:
        return {"ok": False, "verdict": "مفيش عناصر"}
    return {"ok": True, "first": its[0], "rest": its[1:3],
            "verdict": f"ابدأ بـ«{its[0]}» وبعدها {min(len(its) - 1, 2)} عنصر بس"}


def similar_lessons_priority(first: dict, second: dict) -> dict:
    """١٧٧٥: الأولوية بين درسين متشابهين."""
    if not isinstance(first, dict) or not isinstance(second, dict):
        return {"ok": False, "verdict": "محتاج الدرسين"}
    a = float(first.get("exam_weight") or 0)
    b = float(second.get("exam_weight") or 0)
    if a == b:
        return {"ok": True, "tie": True,
                "verdict": "الوزن متساوي — ابدأ بالأقرب موعدًا أو بالأسهل تأسيسًا"}
    chosen = first if a > b else second
    return {"ok": True, "tie": False, "first_choice": _w(chosen.get("lesson")),
            "verdict": f"يبدأ بـ{_w(chosen.get('lesson'))} لأنه أعلى وزنًا في الامتحان"}


def recent_attempts_warning(attempts: int, minutes: float, limit: int = 10) -> dict:
    """١٧٨٥: تنبيه إن المحاولات حديثة أو متقاربة جدًا."""
    try:
        n, m, l = int(attempts), float(minutes), int(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if n < 0 or m <= 0 or l < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    if n >= l and m <= 2:
        return {"ok": True, "unreliable": True,
                "verdict": f"{n} محاولة في {m} دقيقة — مش كافية لتوقع موثوق"}
    return {"ok": True, "unreliable": False, "verdict": "المحاولات موزعة بشكل معقول"}


def mock_test_gap(mock_tests: int, needed: int = 3) -> dict:
    """١٧٨٧: أثر نقص الاختبارات المحاكية على التوقع."""
    try:
        n, k = int(mock_tests), int(needed)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if n < 0 or k < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    if n < k:
        return {"ok": True, "reliable": False, "gap": k - n,
                "verdict": f"{n} اختبار محاكي بس — التوقع يتراجع بثقة أقل"}
    return {"ok": True, "reliable": True, "verdict": f"{n} اختبار محاكي — التوقع موثوق"}

"""ثبات الاسترجاع (chatgpt 15b، ٣٠ بندًا): استرجاع بعد تشتيت أو راحة أو تبديل مادة أو
بيئة، اعتماد على مفاتيح لفظية، ترابط عبر الوحدات، تصحيح قديم بيلزق، ازدحام الذاكرة،
إعادة الشرح، التشبع، الاختبار التجريبي، الحفظ الصوتي، والمقارنة بين التمثيلات.

القاعدة: الحكم على الحفظ من استرجاع حر بلا تلميح، مش من إحساس «أنا فاهم».
"""
from __future__ import annotations

import re


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def _rate(v, name: str = "النسبة"):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None, {"ok": False, "verdict": f"{name} لازم رقم"}
    if not 0 <= f <= 1:
        return None, {"ok": False, "verdict": f"{name} بين ٠ و١"}
    return f, None


def verbal_cue_dependence(cue_word: str, answer: str, recalled_without: bool = False) -> dict:
    """٢٠٣٤: الاعتماد على مفاتيح لفظية — التذكر بكلمة في السؤال الأصلي."""
    c, a = _w(cue_word), _w(answer)
    if not c or not a:
        return {"ok": False, "verdict": "محتاج الكلمة المفتاحية والإجابة"}
    if recalled_without:
        return {"ok": True, "dependent": False, "verdict": "بيسترجع بلا الكلمة المفتاحية"}
    return {"ok": True, "dependent": True,
            "drill": f"اسأله بلا كلمة «{c}» وبصيغة مختلفة",
            "verdict": f"التذكر مربوط بـ«{c}» — محتاج استرجاع بلا تلميح"}


def retrieval_after_distraction(quiet: float, distracted: float) -> dict:
    """٢٠٣٧: الاسترجاع بعد التشتيت."""
    q, err = _rate(quiet, "نسبة الأداء الهادئ")
    if err:
        return err
    d, err = _rate(distracted, "نسبة الأداء بعد التشتيت")
    if err:
        return err
    drop = q - d
    return {"ok": True, "drop": round(drop, 2), "fragile": drop > 0.2,
            "verdict": (f"نزل {round(drop * 100)}% بعد التشتيت — الحفظ مش ثابت"
                        if drop > 0.2 else "الحفظ صمد بعد التشتيت")}


def cue_variation(cue_used: str, new_cue: str, recalled: bool) -> dict:
    """٢٠٤١: الاسترجاع بقرينة مختلفة عن المعتادة."""
    a, b = _w(cue_used), _w(new_cue)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج القرينتين"}
    if recalled:
        return {"ok": True, "flexible": True, "verdict": "بيسترجع بقرينة مختلفة — مرن"}
    return {"ok": True, "flexible": False,
            "verdict": f"اتذكر بـ«{a}» وما اتذكرش بـ«{b}» — مربوط بقرينة واحدة"}


def mid_unit_recall(unit: str, start_index: int, recalled: bool) -> dict:
    """٢٠٤٣: الاسترجاع من منتصف الوحدة."""
    u = _w(unit)
    try:
        i = int(start_index)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الموضع لازم رقم"}
    if not u or i < 1:
        return {"ok": False, "verdict": "محتاج الوحدة وموضعًا موجبًا"}
    if recalled:
        return {"ok": True, "pass": True, "verdict": f"بيسترجع من منتصف {u} (موضع {i})"}
    return {"ok": True, "pass": False,
            "drill": "اسأله يكمّل من نص الوحدة بلا رجوع للبداية",
            "verdict": f"الاسترجاع مربوط ببداية {u}"}


def order_effect(order_a, order_b, recall_a: float, recall_b: float) -> dict:
    """٢٠٤٤: أثر ترتيب المذاكرة على الاستدعاء."""
    ra, err = _rate(recall_a, "استدعاء الترتيب الأول")
    if err:
        return err
    rb, err = _rate(recall_b, "استدعاء الترتيب الثاني")
    if err:
        return err
    gap = abs(ra - rb)
    return {"ok": True, "gap": round(gap, 2), "order_bound": gap > 0.2,
            "verdict": (f"فرق {round(gap * 100)}% بين الترتيبين — الحفظ مرتبط بالترتيب"
                        if gap > 0.2 else "الترتيب مش مؤثر")}


def subject_switch(subject: str, previous_subject: str, recall: float) -> dict:
    """٢٠٤٩: التذكر بعد تبديل المادة."""
    s, p = _w(subject), _w(previous_subject)
    r, err = _rate(recall, "نسبة الاستدعاء")
    if err:
        return err
    if not s or not p:
        return {"ok": False, "verdict": "محتاج المادتين"}
    if s == p:
        return {"ok": True, "switched": False, "verdict": "نفس المادة — مفيش تبديل"}
    return {"ok": True, "switched": True, "recall": r, "penalty": r < 0.6,
            "verdict": (f"الأداء نزل بعد الانتقال لـ{s} — ابدأ بـ٥ دقايق تذكير"
                        if r < 0.6 else f"الانتقال لـ{s} مش مؤثر")}


def isolated_info(item: str, links) -> dict:
    """٢٠٥٠: المعلومات المنفردة بلا ارتباطات."""
    i = _w(item)
    ls = [_w(x) for x in (links or []) if _w(x)]
    if not i:
        return {"ok": False, "verdict": "محتاج المعلومة"}
    if not ls:
        return {"ok": True, "fragile": True,
                "drill": f"اربط «{i}» بمثال أو سبب أو معلومة سابقة",
                "verdict": "معلومة منفردة — محتاجة ارتباط"}
    return {"ok": True, "fragile": False, "links": ls,
            "verdict": f"«{i}» مربوطة بـ{len(ls)} معلومة"}


def no_warmup_recall(warmup_seconds: float, limit: float = 20) -> dict:
    """٢٠٥٢: الاستدعاء بلا تهيئة طويلة."""
    try:
        w, l = float(warmup_seconds), float(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الثواني لازم رقم"}
    if w < 0 or l < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    return {"ok": w <= l, "warmup": w,
            "verdict": (f"بيسترجع بعد {w} ثانية تهيئة" if w <= l
                        else f"محتاج {w} ثانية تهيئة — الحفظ مش جاهز للاستدعاء المباشر")}


def after_break(break_minutes: int, recall: float, need_review: float = 0.6) -> dict:
    """٢٠٥٣: الاستدعاء بعد راحة قصيرة."""
    try:
        m = int(break_minutes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الدقايق لازم رقم"}
    r, err = _rate(recall, "نسبة الاستدعاء")
    if err:
        return err
    if m < 0:
        return {"ok": False, "verdict": "الراحة مش بالسالب"}
    return {"ok": True, "need_review": r < need_review, "recall": r,
            "verdict": (f"بعد {m} دقيقة راحة الأداء {r} — محتاج مراجعة"
                        if r < need_review else f"بعد {m} دقيقة راحة المحفوظ ثابت")}


def silent_reading_illusion(recalled: bool, felt_mastered: bool = True) -> dict:
    """٢٠٥٩: وهم القراءة الصامتة."""
    if recalled:
        return {"ok": True, "illusion": False, "verdict": "الاسترجاع الفعلي أثبت الحفظ"}
    if felt_mastered:
        return {"ok": True, "illusion": True,
                "verdict": "حاسس إنك أتقنت بس مش بتسترجع — القراءة الصامتة مضللة"}
    return {"ok": True, "illusion": False, "verdict": "الحفظ محتاج شغل"}


def environment_change(place_a: str, place_b: str, recalled: bool) -> dict:
    """٢٠٦٠: مقاومة تغيير البيئة."""
    a, b = _w(place_a), _w(place_b)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج المكانين"}
    if a == b:
        return {"ok": True, "changed": False, "verdict": "نفس المكان"}
    return {"ok": True, "changed": True, "pass": recalled,
            "verdict": ("بيسترجع في مكان مختلف — الحفظ مش مربوط بالمكان" if recalled
                        else f"بيسترجع في {a} وما اتذكرش في {b} — اربط المعلومة بمعناها")}


def cross_unit_links(unit_a: str, unit_b: str, linked: bool) -> dict:
    """٢٠٦١: ترابط المعلومات عبر الوحدات."""
    a, b = _w(unit_a), _w(unit_b)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج الوحدتين"}
    return {"ok": True, "pass": linked,
            "verdict": (f"فيه رابط بين {a} و{b}" if linked
                        else f"مفيش رابط مسجّل بين {a} و{b} — يتسأل عليه")}


def corrected_info(old: str, new: str, still_old: bool) -> dict:
    """٢٠٦٢: الاحتفاظ بالإجابة القديمة بعد التصحيح."""
    o, n = _w(old), _w(new)
    if not o or not n:
        return {"ok": False, "verdict": "محتاج القديم والجديد"}
    if still_old:
        return {"ok": False, "stuck": True,
                "drill": f"اكتب «{n}» في بطاقة، والقديم «{o}» في بطاقة (خطأ سابق)",
                "verdict": "الإجابة القديمة لسه بتطلع — محتاج تدريب تداخل"}
    return {"ok": True, "stuck": False, "verdict": f"التصحيح «{n}» ثبت"}


def memory_crowding(items) -> dict:
    """٢٠٦٣: ازدحام الذاكرة الدراسية."""
    rows = [_w(x) for x in (items or []) if _w(x)]
    if not rows:
        return {"ok": False, "verdict": "مفيش عناصر"}
    stems = {}
    for r in rows:
        stems.setdefault(r[:3], []).append(r)
    crowded = {k: v for k, v in stems.items() if len(v) > 3}
    return {"ok": True, "crowded": crowded, "count": len(rows),
            "verdict": (f"{len(crowded)} مجموعة متشابهة — تحتاج تفريق" if crowded
                        else "الذاكرة مش مزحومة")}


def after_reexplain(explained: bool, recalled: bool) -> dict:
    """٢٠٦٤: الاسترجاع بعد إعادة الشرح."""
    if not explained:
        return {"ok": True, "verdict": "مفيش إعادة شرح"}
    if recalled:
        return {"ok": True, "pass": True, "verdict": "إعادة الشرح رجّعت الاسترجاع"}
    return {"ok": True, "pass": False,
            "verdict": "إعادة القراءة مش كفاية — لازم استرجاع فعلي"}


def saturation(reviews: int, improvement: float) -> dict:
    """٢٠٦٧: التشبع من مراجعة نفس المحتوى."""
    try:
        r = int(reviews)
        i = float(improvement)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if r < 0:
        return {"ok": False, "verdict": "عدد المراجعات مش بالسالب"}
    if r >= 3 and i <= 0.05:
        return {"ok": True, "saturated": True,
                "verdict": f"{r} مراجعة بتحسن {round(i * 100)}% — تشبع، غيّر نوع التدريب"}
    return {"ok": True, "saturated": False, "verdict": "المراجعة لسه بتحقق تحسن"}


def mock_test_reveals(results) -> dict:
    """٢٠٦٩: الاختبار التجريبي بيكشف اللي محتاج تثبيت."""
    rows = [r for r in (results or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش نتائج اختبار تجريبي"}
    weak = [_w(r.get("topic")) for r in rows if not r.get("correct")]
    return {"ok": True, "weak": weak, "count": len(weak),
            "verdict": (f"{len(weak)} موضوع محتاج تثبيت من الاختبار التجريبي" if weak
                        else "مفيش مواضيع ضعيفة في الاختبار التجريبي")}


def audio_repetition(recites: bool, understands: bool) -> dict:
    """٢٠٧١: الحفظ الصوتي بلا فهم."""
    if recites and understands:
        return {"ok": True, "pass": True, "verdict": "بيردد وبيفهم"}
    if recites and not understands:
        return {"ok": True, "pass": False,
                "drill": "اسأله معنى النص وهو مش بيردد",
                "verdict": "ترديد بلا مضمون — يتوقف الترديد ويسأل عن المعنى"}
    return {"ok": True, "pass": False, "verdict": "مش بيردد — يبدأ بالترديد البسيط"}


def secondary_info(primary: bool, secondary_recall: float) -> dict:
    """٢٠٧٢: المعلومات الثانوية المطلوبة للإجابة الكاملة."""
    r, err = _rate(secondary_recall, "نسبة استرجاع الثانوي")
    if err:
        return err
    if primary and r < 0.5:
        return {"ok": True, "gap": True,
                "verdict": "الأساسي محفوظ والتفاصيل ضايعة — الإجابة مش كاملة"}
    return {"ok": True, "gap": False, "recall": r, "verdict": "التفاصيل موجودة"}


def session_stability(results) -> dict:
    """٢٠٧٣: استقرار الحفظ بين الجلسات."""
    rs = []
    for v in (results or []):
        r, err = _rate(v, "نتيجة جلسة")
        if err:
            return err
        rs.append(r)
    if len(rs) < 2:
        return {"ok": False, "verdict": "محتاج جلستين على الأقل"}
    spread = max(rs) - min(rs)
    return {"ok": True, "stable": spread <= 0.2, "spread": round(spread, 2),
            "verdict": (f"فرق {round(spread * 100)}% بين الجلسات — الحفظ مش مستقر"
                        if spread > 0.2 else "الحفظ مستقر بين الجلسات")}


def multitask_recall(tasks: int, recall: float) -> dict:
    """٢٠٧٤: الاستدعاء بعد تعدد المهام."""
    try:
        t = int(tasks)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الأنشطة لازم رقم"}
    r, err = _rate(recall, "نسبة الاستدعاء")
    if err:
        return err
    if t < 1:
        return {"ok": False, "verdict": "عدد الأنشطة لازم موجب"}
    return {"ok": True, "penalty": t >= 3 and r < 0.6, "recall": r,
            "verdict": (f"{t} أنشطة والأداء {r} — قلّل التبديل"
                        if t >= 3 and r < 0.6 else "تعدد المهام مش مؤثر")}


def summary_completeness(original: str, summary: str) -> dict:
    """٢٠٧٥: اكتمال المعنى بعد الاختصار."""
    o, s = _w(original), _w(summary)
    if not o or not s:
        return {"ok": False, "verdict": "محتاج الأصل والملخص"}
    key = [w for w in o.split() if len(w) > 4]
    lost = [w for w in key if w not in s]
    return {"ok": not lost, "lost": lost[:10],
            "verdict": (f"{len(lost)} كلمة أساسية ضاعت في الاختصار" if lost
                        else "الاختصار حافظ على المعنى")}


def mindmap_recall(map_items, recalled) -> dict:
    """٢٠٧٦: استدعاء المحتوى من الخريطة الذهنية."""
    m = {_w(x) for x in (map_items or []) if _w(x)}
    r = {_w(x) for x in (recalled or []) if _w(x)}
    if not m:
        return {"ok": False, "verdict": "محتاج عناصر الخريطة"}
    missing = sorted(m - r)
    return {"ok": not missing, "missing": missing,
            "verdict": (f"{len(missing)} فرع في الخريطة مش بيسترجع من الذاكرة" if missing
                        else "كل فروع الخريطة بتسترجع")}


def reorder_stability(original_order, new_order, recalled: bool) -> dict:
    """٢٠٧٨: ثبات المحفوظ بعد إعادة تنظيمه."""
    a = [_w(x) for x in (original_order or []) if _w(x)]
    b = [_w(x) for x in (new_order or []) if _w(x)]
    if not a or not b:
        return {"ok": False, "verdict": "محتاج الترتيبين"}
    if set(a) != set(b):
        return {"ok": False, "verdict": "الترتيبين مش لنفس العناصر"}
    return {"ok": True, "pass": recalled,
            "verdict": ("بيسترجع بترتيب مختلف — الحفظ معنوي" if recalled
                        else "بيسترجع بترتيب الكتاب بس — اربط بالمعنى")}


def comparison_confusion(pairs) -> dict:
    """٢٠٨١: خلط المعلومات المتقابلة عند مراجعتها جنب بعض."""
    rows = [r for r in (pairs or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش أزواج للمقارنة"}
    confused = [_w(r.get("topic")) for r in rows if r.get("confused")]
    return {"ok": not confused, "confused": confused,
            "verdict": (f"{len(confused)} زوج مختلط — راجعهم منفصلين" if confused
                        else "المتقابلات مش مختلطة")}


def old_knowledge_speed(seconds: float, limit: float = 10) -> dict:
    """٢٠٨٤: سرعة استعادة المعرفة القديمة."""
    try:
        s, l = float(seconds), float(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الثواني لازم رقم"}
    if s < 0 or l < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    return {"ok": s <= l, "seconds": s,
            "verdict": (f"استعادة في {s} ثانية — سريعة" if s <= l
                        else f"{s} ثانية لاستعادة معرفة قديمة — محتاجة تنشيط")}


def after_teaching(taught: bool, verified: bool) -> dict:
    """٢٠٨٨: الاستدعاء بعد شرح الموضوع لغيره."""
    if not taught:
        return {"ok": True, "verdict": "مفيش شرح لغيره"}
    if verified:
        return {"ok": True, "pass": True, "verdict": "شرح وبعده استرجاع متحقق"}
    return {"ok": True, "pass": False,
            "verdict": "شرح مرة واحدة مش دليل إتقان — اختبره بعد يوم"}


def interdependent(items) -> dict:
    """٢٠٩٠: محفوظات مترابطة — ضعف واحدة يأثر على التانية."""
    rows = [r for r in (items or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش عناصر"}
    weak = [_w(r.get("item")) for r in rows if not r.get("solid")]
    return {"ok": not weak, "weak": weak,
            "rule": "المترابطات تتراجع كوحدة واحدة لو عنصر منها ضعيف",
            "verdict": (f"{len(weak)} عنصر ضعيف في سلسلة مترابطة" if weak
                        else "كل عناصر السلسلة قوية")}


def correction_durability(first_session: bool, second_session: bool) -> dict:
    """٢٠٩١: استدامة أثر التصحيح بين الجلسات."""
    if first_session and second_session:
        return {"ok": True, "durable": True, "verdict": "التصحيح ثبت في جلستين"}
    if first_session and not second_session:
        return {"ok": False, "durable": False,
                "verdict": "التصحيح رجع للخطأ القديم في الجلسة التانية — محتاج تدريب تداخل"}
    return {"ok": True, "durable": False, "verdict": "التصحيح لسه ما اتأسسش"}


def representation_change(representation: str, new_representation: str, recalled: bool) -> dict:
    """٢٠٩٢: تغيير طريقة التمثيل (رسم/جدول/نص)."""
    a, b = _w(representation), _w(new_representation)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج التمثيلين"}
    return {"ok": True, "pass": recalled,
            "verdict": (f"بيسترجع بـ{b} كمان — التمثيل مش قيد" if recalled
                        else f"المعلومة مربوطة بـ{a} بس — اسأله بـ{b}")}

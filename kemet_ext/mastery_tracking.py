"""تتبّع الإتقان والأخطاء (gemini batch 07 medium): خريطة الإتقان لكل درس، فواصل التكرار
حسب الصعوبة، استرجاع قبل فتح الملخص، أضعف نقطة داخل درس متقن، إتقان كل باب، تنبيه تكرار
الخطأ، اختبار قبل الامتحان الشامل، الدروس غير المختبرة، إعادة الترتيب قبل الموعد الحاسم،
جهد الاستدعاء، تصنيف سبب الخطأ، تنبيه قبل سؤال مشابه، تجميع الأخطاء المتماثلة، تصحيح قبل
الحل، عمر الخطأ، إغلاق الخطأ بثلاث محاولات، سؤال جديد على نفس الفكرة، السهو مقابل الجهل،
عتبة التكرار، الأخطاء المترابطة، مراجعة الأخطاء قبل اختبار جديد، جولة سريعة، الخلط بين
مذهبين، التمييز بين حكمين، وتجميع الأخطاء حسب الدرس.

بنود: ٦٤٥، ٦٤٦، ٦٥٣، ٦٥٤، ٦٦١، ٦٦٢، ٦٦٤، ٦٦٧، ٦٦٩، ٦٧٠، ٦٧٤، ٦٧٥، ٦٧٦، ٦٧٧،
٦٧٨، ٦٨٠، ٦٨١، ٦٨٣، ٦٨٤، ٦٨٦، ٦٨٧، ٦٩٢، ٦٩٣، ٧٤٩، ٧٦٢.
"""
from __future__ import annotations

import re

CAUSES = {"نسيان": "مراجعة متباعدة", "فهم": "إعادة شرح بمثال جديد",
          "سهو": "تدريب انتباه قبل التسليم", "خلط": "جدول فروق بين الحكمين",
          "قراءة": "قراءة السؤال مرتين قبل الحل"}


def _w(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _num(value, label: str = "رقم") -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} لازم رقم")
    if n < 0:
        raise ValueError(f"{label} مش سالب")
    return n


def _level(ratio: float) -> str:
    if ratio >= 0.85:
        return "متقن"
    if ratio >= 0.6:
        return "متوسط"
    return "ضعيف"


def mastery_map(lessons) -> dict:
    """٦٤٥: خريطة إتقان لكل درس — نسبة ومستوى، مش إحساس."""
    rows = []
    for l in lessons or []:
        if not isinstance(l, dict):
            continue
        name = _w(l.get("name") or l.get("lesson"))
        if not name:
            continue
        try:
            total = _num(l.get("total"), "عدد المحاولات")
            correct = _num(l.get("correct") or 0, "الصح")
        except ValueError as e:
            return {"ok": False, "verdict": str(e)}
        if total == 0:
            rows.append({"lesson": name, "ratio": 0.0, "level": "غير مختبر"})
            continue
        ratio = round(correct / total, 2)
        rows.append({"lesson": name, "ratio": ratio, "level": _level(ratio)})
    if not rows:
        return {"ok": False, "verdict": "محتاج دروس بمحاولاتها"}
    weak = [r["lesson"] for r in rows if r["level"] == "ضعيف"]
    return {"ok": True, "lessons": rows, "weak": weak,
            "verdict": (f"{len(rows)} درس، فيهم {len(weak)} ضعيف" if weak
                        else f"{len(rows)} درس بمستوياتهم")}


def spacing_by_difficulty(lesson: str, difficulty: str) -> dict:
    """٦٤٦: فترات التكرار المتباعد حسب صعوبة الدرس، مش فاصل واحد للكل."""
    l = _w(lesson)
    d = _w(difficulty)
    if not l:
        return {"ok": False, "verdict": "محتاج الدرس"}
    table = {"صعب": (1, 2, 4), "متوسط": (2, 4, 8), "سهل": (3, 7, 14)}
    if d not in table:
        return {"ok": False, "verdict": "الصعوبة لازم: صعب أو متوسط أو سهل"}
    return {"ok": True, "lesson": l, "difficulty": d, "review_in_days": list(table[d]),
            "verdict": f"{l} ({d}) مراجعة بعد {table[d][0]} ثم {table[d][1]} ثم {table[d][2]} يوم"}


def retrieve_before_summary(topic: str, recalled, must_include) -> dict:
    """٦٥٣: استرجاع قبل فتح الملخص — وضوح الكلام مش دليل حفظ."""
    t = _w(topic)
    if not t:
        return {"ok": False, "verdict": "محتاج الموضوع"}
    got = _w(recalled)
    need = [_w(x) for x in (must_include or []) if _w(x)]
    if not got:
        return {"ok": True, "can_open": False,
                "verdict": "اكتب اللي فاكره الأول قبل ما تفتح الملخص"}
    missing = [n for n in need if n not in got]
    return {"ok": True, "can_open": bool(not missing), "missing": missing,
            "verdict": ("الاسترجاع كافي — افتح الملخص" if not missing
                        else "ناقص: " + "، ".join(missing))}


def weakest_detail(details) -> dict:
    """٦٥٤: أضعف نقطة داخل درس متقن ظاهريًا."""
    rows = []
    for d in details or []:
        if not isinstance(d, dict):
            continue
        name = _w(d.get("name"))
        if not name:
            continue
        try:
            total = _num(d.get("total"))
            correct = _num(d.get("correct"))
        except ValueError as e:
            return {"ok": False, "verdict": str(e)}
        rows.append({"detail": name, "ratio": round(correct / total, 2) if total else 0.0})
    if not rows:
        return {"ok": False, "verdict": "محتاج تفصيلات الدرس بنتائجها"}
    worst = min(rows, key=lambda r: r["ratio"])
    return {"ok": True, "weakest": worst, "details": rows,
            "verdict": f"أضعف تفصيلة: {worst['detail']} ({worst['ratio']})"}


def chapter_mastery(chapters) -> dict:
    """٦٦١: نسبة إتقان كل باب، وأضعف باب في المادة."""
    rows = []
    for c in chapters or []:
        if not isinstance(c, dict):
            continue
        name = _w(c.get("name") or c.get("chapter"))
        if not name:
            continue
        try:
            total = _num(c.get("total"))
            correct = _num(c.get("correct"))
        except ValueError as e:
            return {"ok": False, "verdict": str(e)}
        rows.append({"chapter": name, "percent": round(100 * correct / total) if total else 0})
    if not rows:
        return {"ok": False, "verdict": "محتاج أبواب المادة بنتائجها"}
    worst = min(rows, key=lambda r: r["percent"])
    return {"ok": True, "chapters": rows, "weakest": worst,
            "verdict": f"أضعف باب: {worst['chapter']} ({worst['percent']}٪)"}


def repeat_error_alert(lesson: str, errors_after_review: int) -> dict:
    """٦٦٢: تنبيه لما الخطأ يتكرر في نفس الدرس بعد المراجعة."""
    l = _w(lesson)
    if not l:
        return {"ok": False, "verdict": "محتاج الدرس"}
    try:
        n = _num(errors_after_review, "عدد الأخطاء")
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    return {"ok": True, "lesson": l, "alert": n >= 1, "errors": n,
            "verdict": (f"{l}: الخطأ اتكرر {n} مرة بعد المراجعة — الطريقة محتاجة تغيير"
                        if n else f"{l}: مفيش تكرار بعد المراجعة")}


def long_gap_retrieval(days_since: int, correct: bool, must_recall: bool = True) -> dict:
    """٦٦٤: استرجاع بعد فترة تباعد طويلة قبل الامتحان الشامل."""
    try:
        d = _num(days_since, "عدد الأيام")
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    if d < 7:
        return {"ok": True, "enough_gap": False,
                "verdict": "الفترة قصيرة — الاسترجاع مش دليل على الجاهزية"}
    return {"ok": True, "enough_gap": True, "ready": bool(correct or not must_recall),
            "verdict": ("جاهز للشامل" if correct else "مش جاهز — راجع قبل الشامل")}


def never_tested(lessons) -> dict:
    """٦٦٧: الدروس اللي اتقرت ولسه ما اتاختبرتش عمليًا."""
    rows = []
    for l in lessons or []:
        if isinstance(l, dict):
            name = _w(l.get("name") or l.get("lesson"))
            try:
                attempts = _num(l.get("attempts", 0), "المحاولات")
            except ValueError as e:
                return {"ok": False, "verdict": str(e)}
        else:
            name, attempts = _w(l), 0
        if name and attempts == 0:
            rows.append(name)
    return {"ok": True, "untested": rows,
            "verdict": (f"{len(rows)} درس لسه ما اتاختبرش" if rows
                        else "كل الدروس اتاختبرت")}


def reprioritise_near_deadline(items, days_left: int) -> dict:
    """٦٦٩: إعادة ترتيب أولويات المراجعة عند اقتراب موعد حاسم."""
    rows = []
    for it in items or []:
        if isinstance(it, dict):
            name = _w(it.get("name") or it.get("lesson"))
            try:
                weight = _num(it.get("weight", 1), "الوزن")
            except ValueError as e:
                return {"ok": False, "verdict": str(e)}
        else:
            name, weight = _w(it), 1
        if name:
            rows.append({"lesson": name, "weight": weight})
    if not rows:
        return {"ok": False, "verdict": "محتاج عناصر المراجعة"}
    try:
        d = _num(days_left, "الأيام المتبقية")
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    rows.sort(key=lambda r: (-r["weight"], r["lesson"]))
    cap = 3 if d <= 7 else len(rows)
    return {"ok": True, "order": rows[:cap], "days_left": d,
            "verdict": f"أول {min(cap, len(rows))} عنصر بالأولوية قبل {d} يوم"}


def recall_effort(correct: bool, effort: str = "سهل") -> dict:
    """٦٧٠: تسجيل جهد الاستدعاء — صح بجهد شاق مش زي صح بسهولة."""
    e = _w(effort)
    if e not in ("سهل", "متوسط", "شاق"):
        return {"ok": False, "verdict": "الجهد لازم: سهل أو متوسط أو شاق"}
    shaky = bool(correct) and e == "شاق"
    return {"ok": True, "correct": bool(correct), "effort": e, "shaky": shaky,
            "verdict": ("صح بس بجهد شاق — يتحسب مشكوك فيه" if shaky
                        else f"{'صح' if correct else 'غلط'} بجهد {e}")}


def classify_error_cause(cause: str) -> dict:
    """٦٧٤: تصنيف الخطأ حسب السبب المعرفي، والعلاج يتبع السبب."""
    c = _w(cause)
    if c not in CAUSES:
        return {"ok": False, "verdict": "السبب لازم: " + "، ".join(CAUSES)}
    return {"ok": True, "cause": c, "fix": CAUSES[c],
            "verdict": f"{c} — العلاج: {CAUSES[c]}"}


def pre_question_warning(question: str, past_errors) -> dict:
    """٦٧٥: تنبيه قبل سؤال مشابه لخطأ سابق، بلا كشف الإجابة."""
    q = _w(question)
    if not q:
        return {"ok": False, "verdict": "محتاج السؤال الحالي"}
    qt = set(q.split())
    hits = []
    for e in past_errors or []:
        if isinstance(e, dict):
            text = _w(e.get("rule") or e.get("error"))
        else:
            text = _w(e)
        if text and len(qt & set(text.split())) >= 2:
            hits.append(text)
    return {"ok": True, "warnings": hits,
            "verdict": ("قبل ما تحل: ده شبيه بخطأ سابق — راجع القاعدة الأول"
                        if hits else "مفيش خطأ سابق مشابه")}


def merge_similar_errors(errors) -> dict:
    """٦٧٦: تجميع الأخطاء المتماثلة في ملف خطأ واحد لكل قاعدة."""
    groups = {}
    for e in errors or []:
        if isinstance(e, dict):
            rule = _w(e.get("rule"))
            item = _w(e.get("error") or e.get("text"))
        else:
            rule, item = _w(e), _w(e)
        if not rule or not item:
            continue
        groups.setdefault(rule, []).append(item)
    if not groups:
        return {"ok": False, "verdict": "محتاج أخطاء بقواعدها"}
    return {"ok": True, "files": [{"rule": k, "errors": v} for k, v in groups.items()],
            "verdict": f"{sum(len(v) for v in groups.values())} خطأ في {len(groups)} ملف"}


def fix_before_solution(attempt: str) -> dict:
    """٦٧٧: تدريب تصحيح الخطأ قبل عرض الحل الكامل."""
    a = _w(attempt)
    if not a:
        return {"ok": True, "show_solution": False,
                "verdict": "حاول تصحح بنفسك الأول — الحل بيتعرض بعد المحاولة"}
    return {"ok": True, "show_solution": True,
            "verdict": "بعد محاولتك: نعرض الحل الكامل ونقارن"}


def error_age(errors, today: str) -> dict:
    """٦٧٨: عمر الخطأ — الأخطاء المزمنة اللي عدّت أسابيع من غير إغلاق."""
    import re as _re
    if not _re.fullmatch(r"\d{4}-\d{2}-\d{2}", _w(today)):
        return {"ok": False, "verdict": "تاريخ النهاردة لازم YYYY-MM-DD"}
    from datetime import date
    y, m, d = (int(x) for x in _w(today).split("-"))
    base = date(y, m, d)
    rows = []
    for e in errors or []:
        if not isinstance(e, dict):
            continue
        text = _w(e.get("error") or e.get("text"))
        since = _w(e.get("since"))
        if not text or not _re.fullmatch(r"\d{4}-\d{2}-\d{2}", since):
            continue
        yy, mm, dd = (int(x) for x in since.split("-"))
        age = (base - date(yy, mm, dd)).days
        rows.append({"error": text, "age_days": age, "chronic": age >= 21})
    if not rows:
        return {"ok": False, "verdict": "محتاج أخطاء بتاريخ بدايتها"}
    chronic = [r["error"] for r in rows if r["chronic"]]
    return {"ok": True, "errors": rows, "chronic": chronic,
            "verdict": (f"{len(chronic)} خطأ مزمن" if chronic else "مفيش خطأ مزمن")}


def close_error(attempts) -> dict:
    """٦٨٠: إغلاق الخطأ بثلاث محاولات صحيحة متتالية، والصدفة مش إغلاق."""
    seq = [bool(x) for x in (attempts or [])]
    if not seq:
        return {"ok": False, "verdict": "محتاج محاولات على الخطأ"}
    streak = best = 0
    for ok in seq:
        streak = streak + 1 if ok else 0
        best = max(best, streak)
    return {"ok": True, "closed": best >= 3, "best_streak": best,
            "verdict": ("الخطأ اتقفل ب٣ صح متتاليين" if best >= 3
                        else f"أطول سلسلة {best} — محتاج ٣ عشان يتقفل")}


def new_question_same_idea(error: str, new_question: str) -> dict:
    """٦٨١: سؤال تدريبي جديد على نفس فكرة الخطأ، مش نفس السؤال."""
    e, n = _w(error), _w(new_question)
    if not e or not n:
        return {"ok": False, "verdict": "محتاج الخطأ والسؤال الجديد"}
    if e == n:
        return {"ok": False, "verdict": "ده نفس السؤال — محتاج صياغة جديدة على نفس الفكرة"}
    shared = len(set(e.split()) & set(n.split()))
    return {"ok": True, "shared_words": shared,
            "verdict": "سؤال جديد على نفس الفكرة" if shared else "السؤال الجديد بعيد عن الفكرة"}


def slip_vs_ignorance(cause: str) -> dict:
    """٦٨٣: تفريق خطأ السهو عن خطأ الجهل — العلاج مختلف تمامًا."""
    c = _w(cause)
    if c in ("سهو", "تسرع", "قراءة"):
        return {"ok": True, "kind": "سهو", "fix": "مراجعة سريعة قبل التسليم",
                "verdict": "خطأ سهو — مش محتاج إعادة شرح"}
    if c in ("جهل", "نسيان", "فهم", "خلط"):
        return {"ok": True, "kind": "جهل", "fix": CAUSES.get(c, "مراجعة القاعدة"),
                "verdict": "خطأ معرفة — محتاج مراجعة القاعدة"}
    return {"ok": False, "verdict": "السبب لازم سهو/تسرع/قراءة أو جهل/نسيان/فهم/خلط"}


def repeat_threshold(count: int, threshold: int = 3) -> dict:
    """٦٨٤: تنبيه عند وصول خطأ معين لعتبة التكرار."""
    try:
        n = _num(count, "عدد التكرار")
        th = _num(threshold, "العتبة")
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    if th < 1:
        return {"ok": False, "verdict": "العتبة لازم ١ على الأقل"}
    return {"ok": True, "count": n, "threshold": th, "alert": n >= th,
            "verdict": (f"الخطأ وصل {n} مرة — وقت خطة علاجية" if n >= th
                        else f"{n} من {th} — لسه تحت العتبة")}


def linked_errors(steps) -> dict:
    """٦٨٦: كشف الأخطاء المترابطة — خطأ أول بيجر خطأ تاني في نفس المسألة."""
    st = [_w(s) for s in (steps or []) if _w(s)]
    if not st:
        return {"ok": False, "verdict": "محتاج خطوات المسألة"}
    return {"ok": True, "chain": st,
            "rule": "الخصم على أول خطأ، واللي جره مش خطأ مستقل",
            "verdict": f"سلسلة من {len(st)} خطوة تبعية"}


def review_errors_before_test(lesson: str, errors, opened_test: bool = True) -> dict:
    """٦٨٧: مراجعة أخطاء الدرس قبل فتح أي اختبار جديد عليه."""
    l = _w(lesson)
    es = [_w(e.get("error") if isinstance(e, dict) else e) for e in (errors or [])]
    es = [e for e in es if e]
    if not l:
        return {"ok": False, "verdict": "محتاج الدرس"}
    if es and opened_test:
        return {"ok": True, "blocked": True, "errors": es,
                "verdict": f"فيه {len(es)} خطأ قديم في {l} — راجعه قبل الاختبار"}
    return {"ok": True, "blocked": False,
            "verdict": "مفيش أخطاء قديمة تمنع الاختبار"}


def quick_round(errors, count: int = 5) -> dict:
    """٦٩٢: جولة سريعة من خمسة أخطاء سابقة في دقايق قليلة."""
    es = [_w(e.get("error") if isinstance(e, dict) else e) for e in (errors or [])]
    es = [e for e in es if e]
    if not es:
        return {"ok": False, "verdict": "محتاج أخطاء سابقة"}
    try:
        n = _num(count, "عدد الأسئلة")
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    if n < 1:
        return {"ok": False, "verdict": "عدد الأسئلة لازم ١ على الأقل"}
    return {"ok": True, "round": es[:n], "size": min(n, len(es)),
            "verdict": f"جولة من {min(n, len(es))} خطأ سابق"}


def madhhab_confusion(error: str, madhhab: str = "") -> dict:
    """٦٩٣: كشف الخلط بين مذهبين — والرأي لازم يتحسب للمذهب المقرر."""
    e = _w(error)
    if not e:
        return {"ok": False, "verdict": "محتاج الخطأ"}
    m = _w(madhhab)
    if not m:
        return {"ok": True, "needs_madhhab": True,
                "verdict": "محتاج تحديد المذهب المقرر قبل الحكم على الخلط"}
    return {"ok": True, "madhhab": m, "needs_madhhab": False,
            "verdict": f"الحكم يتحسب على مذهب {m} المقرر"}


def distinguish_two_rulings(first: str, second: str, points) -> dict:
    """٧٤٩: التمييز بين حكمين متشابهين بنقطتين فرق على الأقل."""
    a, b = _w(first), _w(second)
    ps = [_w(p) for p in (points or []) if _w(p)]
    if not a or not b:
        return {"ok": False, "verdict": "محتاج الحكمين"}
    if len(ps) < 2:
        return {"ok": False, "verdict": "محتاج نقطتين فرق على الأقل"}
    return {"ok": True, "first": a, "second": b, "points": ps,
            "verdict": f"فرق بين {a} و{b} في {len(ps)} نقطة"}


def group_errors_by_lesson(errors) -> dict:
    """٧٦٢: تجميع الأخطاء حسب الدرس لإصدار تمرين علاجي موحد."""
    groups = {}
    for e in errors or []:
        if isinstance(e, dict):
            lesson = _w(e.get("lesson"))
            item = _w(e.get("error") or e.get("text"))
        else:
            continue
        if lesson and item:
            groups.setdefault(lesson, []).append(item)
    if not groups:
        return {"ok": False, "verdict": "محتاج أخطاء بدروسها"}
    plan = [{"lesson": k, "errors": v, "drill": f"تمرين علاجي على {k}"} for k, v in groups.items()]
    return {"ok": True, "groups": plan,
            "verdict": f"{len(plan)} درس فيهم أخطاء محتاجة تمرين علاجي"}

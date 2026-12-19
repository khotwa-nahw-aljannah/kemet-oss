"""حساب الدرجات الأزهرية: المجموع والنسبة، وزن كل مادة، فجوة الهدف، أثر الفروع،
فقدان الدرجات التراكمي، التراجع المفاجئ، ترتيب المراجعة بالفجوة، أثر الأسئلة
الاختيارية، تثبيت مقابل بناء، الدرجات المفقودة لنقص التعليل أو الدليل، تذبذب
المستوى، وأثر ترك سؤال كامل.

كل الأرقام محسوبة في الكود، مش تقديرية: الطالب كان بيغلط في القسمة والجمع.

بنود دفعة ٩ (high): ١٠٠٣–١٠٣١.
"""
from __future__ import annotations

import statistics

FIX = "تثبيت"
BUILD = "بناء"


def _r(x: float, n: int = 2) -> float:
    return round(float(x) + 0.0, n)


def total_and_percent(marks) -> dict:
    """المجموع والنسبة المئوية وتفصيل كل مادة (البند ١٠٠٣)."""
    rows = []
    for m in marks or []:
        name = str(m.get("subject") or "").strip()
        got = float(m.get("mark", 0))
        out_of = float(m.get("out_of", 0))
        if not name or out_of <= 0:
            return {"ok": False, "verdict": f"بيانات ناقصة أو غلط في المادة: {name or 'بدون اسم'}"}
        if got < 0 or got > out_of:
            return {"ok": False, "verdict": f"درجة {name} ({got:g}) خارج المدى ٠–{out_of:g}"}
        rows.append({"subject": name, "mark": got, "out_of": out_of,
                     "percent": _r(100.0 * got / out_of, 1)})
    if not rows:
        return {"ok": False, "verdict": "مفيش درجات مدخلة"}
    got_total = _r(sum(r["mark"] for r in rows), 2)
    max_total = _r(sum(r["out_of"] for r in rows), 2)
    return {"ok": True, "rows": rows, "total": got_total, "out_of": max_total,
            "percent": _r(100.0 * got_total / max_total, 2),
            "verdict": f"المجموع {got_total:g} من {max_total:g} — النسبة {_r(100.0 * got_total / max_total, 2)}%"}


def subject_weights(marks) -> dict:
    """وزن كل مادة من المجموع الكلي (البند ١٠٠٤)."""
    base = total_and_percent(marks)
    if not base["ok"]:
        return base
    max_total = base["out_of"]
    rows = [{"subject": r["subject"], "out_of": r["out_of"],
             "weight": _r(100.0 * r["out_of"] / max_total, 1)} for r in base["rows"]]
    rows.sort(key=lambda r: (-r["weight"], r["subject"]))
    return {"ok": True, "rows": rows, "total": max_total,
            "verdict": "أثقل مادة: " + rows[0]["subject"] + f" ({rows[0]['weight']}% من المجموع)"}


def gap_to_target(current_total: float, target_percent: float, marks) -> dict:
    """الفجوة للهدف وتوزيعها على المواد الأضعف (البند ١٠٠٦)."""
    base = total_and_percent(marks)
    if not base["ok"]:
        return base
    target_percent = float(target_percent)
    if not 0 <= target_percent <= 100:
        return {"ok": False, "verdict": "النسبة المستهدفة لازم تكون بين ٠ و١٠٠"}
    needed_marks = _r(float(target_percent) / 100.0 * base["out_of"], 2)
    gap = _r(needed_marks - float(current_total), 2)
    if gap <= 0:
        return {"ok": True, "gap": 0.0, "verdict": f"الهدف متحقق — فاضل {-gap:g} درجة عن المطلوب"}
    weak = sorted(base["rows"], key=lambda r: (r["percent"], r["subject"]))[:3]
    weights = {r["subject"]: r["out_of"] for r in base["rows"]}
    wsum = sum(weights[r["subject"]] for r in weak) or 1.0
    plan = [{"subject": r["subject"],
             "add": _r(gap * weights[r["subject"]] / wsum, 2)} for r in weak]
    return {"ok": True, "gap": gap, "needed_marks": needed_marks, "plan": plan,
            "verdict": f"محتاج {gap:g} درجة زيادة، موزّعة على {len(plan)} مادة أضعف"}


def branch_impact(subject: str, branches) -> dict:
    """توزيع درجة المادة على فروعها وأثر ضعف فرع واحد (البند ١٠٠٧)."""
    rows = [b for b in (branches or []) if str(b.get("name") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش فروع مخزنة للمادة"}
    total = sum(float(b.get("mark", 0)) for b in rows)
    if total <= 0:
        return {"ok": False, "verdict": "درجات الفروع غير محددة"}
    out = []
    for b in rows:
        mark = float(b.get("mark", 0))
        lost = float(b.get("lost", 0))
        out.append({"name": b["name"], "mark": mark, "share": _r(100.0 * mark / total, 1),
                    "lost": lost, "of_subject": _r(100.0 * lost / total, 1)})
    worst = max(out, key=lambda r: r["lost"])
    return {"ok": True, "subject": subject, "branches": out, "total": _r(total, 2),
            "verdict": (f"ضعف {worst['name']} بيخصم {worst['lost']:g} درجة "
                        f"({worst['of_subject']}% من المادة) مهما تفوقت في باقي الفروع"
                        if worst["lost"] else "مفيش فروع خاسرة مسجلة")}


def cumulative_loss(losses) -> dict:
    """أثر الأخطاء الصغيرة التراكمي على المجموع (البند ١٠٠٨)."""
    rows = [l for l in (losses or []) if float(l.get("lost", 0)) > 0]
    if not rows:
        return {"ok": False, "verdict": "مفيش درجات مفقودة مسجلة"}
    total = _r(sum(float(l["lost"]) for l in rows), 2)
    by_reason = {}
    for l in rows:
        key = str(l.get("reason") or "غير محدد")
        by_reason[key] = _r(by_reason.get(key, 0) + float(l["lost"]), 2)
    top = max(by_reason.items(), key=lambda kv: kv[1])
    return {"ok": True, "count": len(rows), "total_lost": total, "by_reason": by_reason,
            "verdict": f"{len(rows)} خطأ صغير = {total:g} درجة ضايعة، أكبرها: {top[0]} ({top[1]:g})"}


def detect_drop(history, drop_points: float = 10.0) -> dict:
    """كشف التراجع المفاجئ في مادة مقارنة بمتوسطها السابق (البند ١٠١٢)."""
    rows = [h for h in (history or []) if float(h.get("percent", -1)) >= 0]
    if len(rows) < 3:
        return {"ok": False, "verdict": "محتاج ٣ نتائج على الأقل عشان أتكلم عن تراجع"}
    latest = rows[-1]
    previous = rows[:-1]
    avg = _r(statistics.fmean(float(p["percent"]) for p in previous), 2)
    drop = _r(avg - float(latest["percent"]), 2)
    if drop < drop_points:
        return {"ok": True, "drop": drop, "average": avg, "latest": float(latest["percent"]),
                "alert": False, "verdict": f"مفيش تراجع ملحوظ (فرق {drop:g} نقطة فقط)"}
    lessons = [str(x) for x in (latest.get("lessons") or [])]
    return {"ok": True, "drop": drop, "average": avg, "latest": float(latest["percent"]),
            "alert": True, "lessons": lessons,
            "verdict": (f"تراجع {drop:g} نقطة عن المتوسط {avg:g}%"
                        + (" — الدروس: " + "، ".join(lessons) if lessons else ""))}


def review_order(subjects) -> dict:
    """ترتيب المواد للمراجعة من الأقل إتقانًا للأعلى (البند ١٠١٣)."""
    rows = [s for s in (subjects or []) if str(s.get("subject") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش مواد"}
    ordered = sorted(rows, key=lambda s: (float(s.get("percent", 0)), str(s["subject"])))
    plan = [{"order": i + 1, "subject": s["subject"], "percent": float(s.get("percent", 0))}
            for i, s in enumerate(ordered)]
    return {"ok": True, "plan": plan,
            "verdict": f"ابدأ بـ{plan[0]['subject']} ({plan[0]['percent']:g}%) وسيب الأقوى لآخر الجولة"}


def choice_vs_essay(choice: dict, essay: dict) -> dict:
    """نسبة الخطأ في الاختياري مقابل المقالي (البند ١٠١٦)."""
    def rate(b):
        items = int(b.get("items", 0))
        wrong = int(b.get("wrong", 0))
        if items <= 0:
            return None
        return _r(100.0 * wrong / items, 1)

    cr, er = rate(choice or {}), rate(essay or {})
    if cr is None or er is None:
        return {"ok": False, "verdict": "محتاج عدد أسئلة وأخطاء للنوعين"}
    worse = "الاختياري" if cr > er else ("المقالي" if er > cr else "متساوي")
    return {"ok": True, "choice_rate": cr, "essay_rate": er, "worse": worse,
            "drill": ("جولة مركزة اختياري بس، ٢٠ سؤال بوقت قصير" if cr > er
                      else "تدريب مقالي بعناصر الإجابة الكاملة"),
            "verdict": (f"نسبة الخطأ في الاختياري {cr}% وفي المقالي {er}% — الأضعف: {worse}")}


def fix_vs_build(subjects, threshold: float = 75.0) -> dict:
    """تقسيم المواد إلى تثبيت وبناء وتوزيع الوقت (البند ١٠١٩)."""
    rows = [s for s in (subjects or []) if str(s.get("subject") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش مواد"}
    fix = [s["subject"] for s in rows if float(s.get("percent", 0)) >= threshold]
    build = [s["subject"] for s in rows if float(s.get("percent", 0)) < threshold]
    if fix and build:
        split = {"تثبيت": 35.0, "بناء": 65.0}
    elif build:
        split = {"تثبيت": 0.0, "بناء": 100.0}
    else:
        split = {"تثبيت": 100.0, "بناء": 0.0}
    return {"ok": True, "fix": fix, "build": build, "time_split": split,
            "verdict": (f"{len(fix)} مادة تثبيت و{len(build)} مادة بناء — "
                        f"الوقت الأكبر للبناء ({split['بناء']:g}%)")}


def reasoning_losses(items) -> dict:
    """الدرجات المفقودة لنقص التعليل أو الدليل (البند ١٠٢٠)."""
    rows = [i for i in (items or []) if str(i.get("reason") or "") in ("نقص التعليل", "نقص الدليل")]
    if not rows:
        return {"ok": False, "verdict": "مفيش إجابات مفقودة لنقص تعليل أو دليل"}
    lost = _r(sum(float(i.get("lost", 0)) for i in rows), 2)
    full = _r(sum(float(i.get("full_mark", i.get("lost", 0))) for i in rows), 2)
    by_reason = {}
    for i in rows:
        by_reason[i["reason"]] = _r(by_reason.get(i["reason"], 0) + float(i.get("lost", 0)), 2)
    return {"ok": True, "count": len(rows), "lost": lost, "full_marks": full, "by_reason": by_reason,
            "verdict": (f"{len(rows)} إجابة ناقصة الأركان = {lost:g} درجة من {full:g} "
                        f"— الإجابة الكاملة كانت هتاخد الدرجة كلها")}


def volatility(history) -> dict:
    """المواد ذات التذبذب العالي في الدرجات (البند ١٠٣٠)."""
    by_subject = {}
    for h in history or []:
        name = str(h.get("subject") or "").strip()
        if not name:
            continue
        by_subject.setdefault(name, []).append(float(h.get("percent", 0)))
    if not by_subject:
        return {"ok": False, "verdict": "مفيش سجل درجات"}
    rows = []
    for name, vals in by_subject.items():
        if len(vals) < 2:
            continue
        rows.append({"subject": name, "range": _r(max(vals) - min(vals), 1),
                     "stdev": _r(statistics.pstdev(vals), 1), "samples": len(vals)})
    if not rows:
        return {"ok": False, "verdict": "محتاج نتيجتين على الأقل لكل مادة"}
    rows.sort(key=lambda r: (-r["stdev"], r["subject"]))
    high = [r for r in rows if r["stdev"] >= 8.0]
    return {"ok": True, "rows": rows, "high": high,
            "drill": "جولة أسئلة متنوعة تغطي جوانب الدرس كلها، مش نوع واحد",
            "verdict": (f"{len(high)} مادة متذبذبة: " + "، ".join(r["subject"] for r in high)
                        if high else "المستوى ثابت في كل المواد")}


def skipped_impact(skipped_mark: float, subject_total: float, written_mark: float = 0.0) -> dict:
    """أثر ترك سؤال كامل على درجة المادة (البند ١٠٣١)."""
    if subject_total <= 0:
        return {"ok": False, "verdict": "درجة المادة لازم تكون أكبر من صفر"}
    if skipped_mark <= 0:
        return {"ok": False, "verdict": "درجة السؤال المتروك لازم تكون أكبر من صفر"}
    if skipped_mark > subject_total:
        return {"ok": False, "verdict": "درجة السؤال أكبر من درجة المادة"}
    share = _r(100.0 * skipped_mark / subject_total, 1)
    partial = _r(min(float(written_mark), skipped_mark), 2)
    return {"ok": True, "share": share, "max_recoverable": skipped_mark,
            "written_back": partial,
            "guide": "اكتب اللي تعرفه من خطوات أو عناصر صحيحة — الفاضي بياخد صفر",
            "verdict": (f"السؤال المتروك = {share}% من درجة المادة "
                        f"({skipped_mark:g} من {subject_total:g})"
                        + (f" — لو كتبت {partial:g} درجة هترجع للمجموع" if partial else ""))}

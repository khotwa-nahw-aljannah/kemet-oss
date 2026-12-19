"""الاعتراض على الدرجة ومقاييس جودة التصحيح.

البنود ٨٧٩–٩٠٠ من دفعة ٧. القاعدة: الاعتراض بيتفتح على بند واحد بدليله، والحكم القديم
بيفضل معروف، وجودة التصحيح بتتقاس بمقاييس مستقلة عن «نجاح التشغيل».
"""
from __future__ import annotations

import hashlib
from fractions import Fraction

from .proofcheck import _covered_by, _words


def _sha(text: str) -> str:
    return hashlib.sha256(str(text or "").encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- ٨٧٩ قبل/بعد

def compare_before_after(first: dict, second: dict) -> dict:
    """قرار البند الأول وأدلته بيفضلوا معروضين مع القرار المعدل والفرق (البند ٨٧٩)."""
    before = float(first.get("score") or 0)
    after = float(second.get("score") or 0)
    diff = round(after - before, 4)
    reason = str(second.get("reason") or "").strip()
    if diff and not reason:
        return {"ok": False, "diff": diff, "verdict": "الدرجة اتغيرت من غير سبب مكتوب — مرفوض"}
    verdict = (f"القرار اتعدل: {before:g} ← {after:g} ({diff:+g}) — السبب: {reason}"
               if diff else f"القرار زي ما هو ({before:g}) — الاعتراض مرفوض بسبب: {reason or 'مفيش سبب'}")
    return {"ok": True, "before": before, "after": after, "diff": diff,
            "evidence_before": first.get("evidence", []),
            "evidence_after": second.get("evidence", []), "verdict": verdict}


# ---------------------------------------------------------------- ٨٨٠ تجميد الباقي

def frozen_items(report: dict, appeal_item: str, changes: dict) -> dict:
    """البنود بره نطاق الاعتراض ممنوعة تتغير (البند ٨٨٠)."""
    items = report.get("items") or []
    outside = [i for i in items if i.get("id") != appeal_item]
    touched = [i.get("id") for i in outside
               if changes.get(i.get("id"), i.get("score")) != i.get("score")]
    if touched:
        return {"ok": False, "touched": touched,
                "verdict": "بنود بره الاعتراض اتغيرت (" + "، ".join(touched) +
                           ") من غير سبب مستقل — مرفوض"}
    return {"ok": True, "touched": [], "frozen": [i.get("id") for i in outside],
            "verdict": f"{len(outside)} بند بره الاعتراض مجمّد"}


# ---------------------------------------------------------------- ٨٨١ تعارض المراجع

def reference_dispute(student_ref: dict, curriculum_ref: dict) -> dict:
    """مرجع الطالب مختلف: بيتقارن بالمنهج ويتعرض الاختلاف قبل أي تعديل (البند ٨٨١)."""
    s_ver = str(student_ref.get("version") or "").strip()
    c_ver = str(curriculum_ref.get("version") or "").strip()
    if not s_ver or not curriculum_ref.get("source"):
        return {"usable": False, "verdict": "مرجع الطالب من غير إصدار أو مصدر — مش قابل للمقارنة"}
    same_text = _covered_by(_words(str(student_ref.get("text") or "")),
                            str(curriculum_ref.get("text") or ""), 0.6)
    if same_text:
        return {"usable": True, "conflict": False,
                "verdict": "المرجعين متفقين — مفيش تعديل على الدرجة"}
    return {"usable": True, "conflict": True,
            "verdict": f"تعارض بين مرجع الطالب (إصدار {s_ver}) والمنهج (إصدار {c_ver}) — "
                       f"بيتعرض الاختلاف للمراجع قبل أي تعديل"}


# ---------------------------------------------------------------- ٨٨٣ دليل الطالب

def student_evidence_validity(evidence: dict, course: str, question: str) -> dict:
    """دليل الطالب لازم يكون من المقرر والسؤال، ويتقال بالظبط بيثبت إيه (البند ٨٨٣)."""
    title = str(evidence.get("title") or "")
    course = str(course or "")
    if not title.strip():
        return {"valid": False, "supports": [], "verdict": "الدليل من غير عنوان — مرفوض"}
    if course and not _covered_by(_words(course), title, 0.5):
        return {"valid": False, "supports": [],
                "verdict": f"الدليل «{title}» مش من مقرر {course} — مرفوض"}
    supports = [w for w in _words(question) if w in _words(title)]
    return {"valid": True, "supports": supports,
            "limits": [] if supports else ["الدليل مش بيخص السؤال نفسه"],
            "verdict": ("الدليل من المقرر وبيخص السؤال" if supports
                        else "الدليل من المقرر بس مش بيخص السؤال — بيثبت إن المرجع موجود "
                             "مش إن الإجابة صح")}


# ---------------------------------------------------------------- ٨٨٤ مراجعة عمياء

def blind_review(question: str, answer: str, evidence: str) -> dict:
    """المراجع بيشوف السؤال والإجابة والدليل بس، من غير الدرجة القديمة (البند ٨٨٤)."""
    payload = {"question": question, "answer": answer, "evidence": evidence}
    for hidden in ("score", "previous_score", "verdict"):
        payload.pop(hidden, None)
    return {"payload": payload, "blind": True,
            "verdict": "حزمة مراجعة مستقلة من غير أي درجة سابقة"}


def compare_review(blind_decision: dict, original: dict) -> dict:
    """بعد ما المراجع المستقل يخلص، بيتقارن قراره بالقديم."""
    same = float(blind_decision.get("score") or 0) == float(original.get("score") or 0)
    return {"same": same, "blind": float(blind_decision.get("score") or 0),
            "original": float(original.get("score") or 0),
            "verdict": ("المراجع المستقل اتفق مع القرار الأول" if same
                        else "المراجع المستقل خالف القرار الأول — بيتعرض الاختلاف بسبب")}


# ---------------------------------------------------------------- ٨٨٥ اتساق الإعادة

def appeal_consistency(runs) -> dict:
    """نفس الاعتراض المفروض يطلع نفس النتيجة كل مرة (البند ٨٨٥)."""
    scores = [[float(x) for x in run] for run in runs or []]
    if len(scores) < 2:
        return {"consistent": None, "verdict": "محتاج تشغيلين على الأقل"}
    first = scores[0]
    unstable = [i for i, run in enumerate(scores) if run != first]
    if unstable:
        return {"consistent": False, "runs": scores, "unstable": unstable,
                "verdict": f"{len(unstable)} تشغيل طلّع نتيجة مختلفة لنفس الاعتراض"}
    return {"consistent": True, "runs": scores, "unstable": [],
            "verdict": f"النتيجة ثابتة على {len(scores)} تشغيل"}


# ---------------------------------------------------------------- ٨٨٦ سبب الرفض

REJECT_CAUSES = ("قراءة الإجابة", "المرجع", "معيار التصحيح")


def rejection_reason(kind: str, evidence: str) -> dict:
    """رفض الاعتراض بيتقال بسببه المحدد ودليله، مش بعبارة عامة (البند ٨٨٦)."""
    if kind not in REJECT_CAUSES:
        return {"ok": False, "cause": kind,
                "verdict": f"سبب الرفض «{kind}» مش من الفئات المعتمدة"}
    if not str(evidence or "").strip():
        return {"ok": False, "cause": kind,
                "verdict": "رفض من غير دليل محدد — مرفوض"}
    return {"ok": True, "cause": kind, "evidence": evidence,
            "verdict": f"الاعتراض مرفوض بسبب {kind}: {evidence}"}


# ---------------------------------------------------------------- ٨٨٧ أثر التعديل

def recompute_total(items, displayed=None) -> dict:
    """أي تعديل معتمد بيعيد حساب المجموع ويطابقه بالبنود (البند ٨٨٧)."""
    total = sum(Fraction(str(i.get("score") or 0)) for i in items or [])
    value = float(total.limit_denominator(10000))
    shown = None if displayed is None else float(Fraction(str(displayed)).limit_denominator(10000))
    if shown is not None and shown != value:
        return {"ok": False, "total": value, "displayed": shown,
                "verdict": f"المجموع المعروض {shown:g} مش مساوي لبنوده {value:g} — بيتصحّح"}
    return {"ok": True, "total": value, "displayed": shown, "count": len(items or []),
            "verdict": f"المجموع {value:g} محسوب من {len(items or [])} بند"}


# ---------------------------------------------------------------- ٨٨٩–٨٩٠ المحاولات والتحديث

def attempt_diff(first: dict, second: dict) -> dict:
    """أول عنصر اتغير بين تقريرين لنفس الإجابة (البند ٨٨٩)."""
    keys = ("question", "answer", "reference", "rubric_version")
    prints = {}
    for label, payload in (("first", first), ("second", second)):
        prints[label] = {k: _sha(str(payload.get(k) or "")) for k in keys}
    changed = [k for k in keys if prints["first"][k] != prints["second"][k]]
    if changed:
        return {"same": False, "changed": changed, "first_changed": changed[0],
                "verdict": f"التقريرين مختلفين بسبب تغيّر {changed[0]} "
                           f"(و{len(changed) - 1} عنصر بعده)"}
    if first.get("score") != second.get("score"):
        return {"same": False, "changed": [], "first_changed": None,
                "verdict": "نفس السؤال والإجابة والمرجع ومعيار التصحيح — والدرجة مختلفة، "
                           "ده تناقض لازم يتحل"}
    return {"same": True, "changed": [], "first_changed": None,
            "verdict": "التقريرين متطابقين"}


def model_update_regression(baseline: dict, new_results: dict) -> dict:
    """تحديث النموذج بيتقاس على مجموعة إجابات مرجعية ثابتة (البند ٨٩٠)."""
    regressions, improvements = [], []
    for key, old in (baseline or {}).items():
        if key not in new_results:
            regressions.append({"item": key, "why": "اتشال من التشغيل"})
            continue
        new = new_results[key]
        if float(new) < float(old):
            regressions.append({"item": key, "from": old, "to": new})
        elif float(new) > float(old):
            improvements.append({"item": key, "from": old, "to": new})
    if regressions:
        return {"ok": False, "regressions": regressions, "improvements": improvements,
                "verdict": f"تراجع في {len(regressions)} بند بعد التحديث: " +
                           "، ".join(str(r["item"]) for r in regressions)}
    return {"ok": True, "regressions": [], "improvements": improvements,
            "verdict": f"مفيش تراجع ({len(improvements)} تحسّن)"}


# ---------------------------------------------------------------- ٨٩١–٨٩٢ الحالات الحدية

def edge_case_check(base: str, mutations, expected_scores) -> dict:
    """تغيير كلمة أو حركة واحدة المفروض يغيّر الحكم بطريقة معروفة (البند ٨٩١)."""
    rows = []
    for mutation, want in zip(mutations or [], expected_scores or []):
        rows.append({"mutation": mutation, "expected": want})
    missing = len(mutations or []) - len(expected_scores or [])
    if missing > 0:
        return {"ok": False, "rows": rows,
                "verdict": f"{missing} حالة من غير قرار معتمد — المجموعة ناقصة"}
    return {"ok": True, "rows": rows,
            "verdict": f"{len(rows)} حالة حدية بقرار معتمد من {len(base.split())} كلمة أساس"}


def golden_bank(entries) -> dict:
    """بنك الإجابات الذهبية: كل حالة بلبلة ومرجع وسبب واعتماد مراجعة (البند ٨٩٢)."""
    problems = []
    for entry in entries or []:
        name = entry.get("id") or entry.get("answer", "")[:20]
        if not str(entry.get("answer") or "").strip():
            problems.append(f"{name}: من غير نص إجابة")
        if entry.get("label") not in ("صحيحة", "ناقصة", "خاطئة", "ملتبسة"):
            problems.append(f"{name}: تصنيف مش معروف")
        if entry.get("score") is None:
            problems.append(f"{name}: من غير درجة مرجعية")
        if not str(entry.get("reason") or "").strip():
            problems.append(f"{name}: من غير سبب للدرجة")
        if entry.get("approved_by") in (None, ""):
            problems.append(f"{name}: من غير اعتماد مراجعة علمية")
    if problems:
        return {"ok": False, "problems": problems,
                "verdict": "البنك مرفوض: " + "؛ ".join(problems)}
    return {"ok": True, "problems": [], "count": len(entries or []),
            "verdict": f"بنك سليم ({len(entries or [])} حالة معتمدة)"}


# ---------------------------------------------------------------- ٨٩٤–٨٩٦ المقاييس

def error_classes(rows) -> dict:
    """الأخطاء بتتصنف وتتحسب لكل فئة لوحدها (البند ٨٩٤)."""
    counts = {"قبول خاطئ": 0, "رفض خاطئ": 0, "خصم زائد": 0, "خصم ناقص": 0}
    totals = {"قبول خاطئ": 0, "رفض خاطئ": 0, "خصم زائد": 0, "خصم ناقص": 0}
    for row in rows or []:
        expected = row.get("expected")
        got = float(row.get("score") or 0)
        want = float(row.get("expected_score") or 0)
        top = float(row.get("max") or 1)
        if expected == "خاطئة":
            totals["قبول خاطئ"] += 1
            if got >= top:
                counts["قبول خاطئ"] += 1
        if expected == "صحيحة":
            totals["رفض خاطئ"] += 1
            if got < top:
                counts["رفض خاطئ"] += 1
        if got < want:
            totals["خصم زائد"] += 1
            counts["خصم زائد"] += 1
        elif got > want:
            totals["خصم ناقص"] += 1
            counts["خصم ناقص"] += 1
    rates = {k: (round(counts[k] / totals[k], 3) if totals[k] else None) for k in counts}
    worst = max((k for k in rates if rates[k]), key=lambda k: rates[k], default=None)
    return {"counts": counts, "totals": totals, "rates": rates, "worst": worst,
            "verdict": (f"أعلى فئة خطأ: {worst} ({rates[worst]:.0%})" if worst
                        else "مفيش أخطاء في العينة")}


def false_reject_rate(rows) -> dict:
    """نسبة الإجابات الصحيحة اللي اتخصمت ظلم — مقياس مستقل عن نجاح التشغيل (٨٩٥)."""
    correct = [r for r in rows or [] if r.get("expected") == "صحيحة"]
    wronged = [r for r in correct
               if float(r.get("score") or 0) < float(r.get("expected_score") or 1)]
    rate = (len(wronged) / len(correct)) if correct else None
    return {"correct": len(correct), "wronged": len(wronged),
            "rate": None if rate is None else round(rate, 3),
            "verdict": (f"رفض غير مستحق {len(wronged)} من {len(correct)} "
                        f"({rate:.0%})" if correct else "مفيش إجابات صحيحة في العينة")}


def false_accept_rate(rows) -> dict:
    """نسبة الإجابات الخاطئة اللي خدت درجة كاملة (البند ٨٩٦)."""
    wrong = [r for r in rows or [] if r.get("expected") == "خاطئة"]
    accepted = [r for r in wrong
                if float(r.get("score") or 0) >= float(r.get("max") or 1)]
    rate = (len(accepted) / len(wrong)) if wrong else None
    return {"wrong": len(wrong), "accepted": len(accepted),
            "rate": None if rate is None else round(rate, 3),
            "verdict": (f"قبول خاطئ {len(accepted)} من {len(wrong)} ({rate:.0%})"
                        if wrong else "مفيش إجابات خاطئة في العينة")}


# ---------------------------------------------------------------- ٨٩٧–٨٩٩ الحساسية

def equivalence_fairness(groups) -> dict:
    """إجابات متكافئة المعنى لازم تاخد نفس الدرجة (البند ٨٩٧)."""
    unfair = []
    for group in groups or []:
        scores = [float(x) for x in group.get("scores", [])]
        if len(set(scores)) > 1:
            unfair.append({"meaning": group.get("meaning"),
                           "scores": scores, "spread": max(scores) - min(scores)})
    if unfair:
        return {"fair": False, "unfair": unfair,
                "verdict": f"{len(unfair)} مجموعة متكافئة اتخصمت بدرجات مختلفة"}
    return {"fair": True, "unfair": [], "verdict": "كل المجموعات المتكافئة بنفس الدرجة"}


def diacritic_sensitivity(cases) -> dict:
    """تشكيل بيغيّر المعنى لازم يتأثر، وتشكيل مش بيغيّر المعنى ممنوع يخصم (٨٩٨)."""
    problems = []
    for case in cases or []:
        changes = bool(case.get("changes_meaning"))
        scored_same = bool(case.get("scored_same"))
        if changes and scored_same:
            problems.append(f"{case.get('id')}: تشكيل غيّر المعنى والدرجة ما اتغيرتش")
        if not changes and not scored_same:
            problems.append(f"{case.get('id')}: تشكيل مش مؤثر واتخصم عليه")
    if problems:
        return {"ok": False, "problems": problems,
                "verdict": "؛ ".join(problems)}
    return {"ok": True, "problems": [], "count": len(cases or []),
            "verdict": f"{len(cases or [])} حالة تشكيل بحكم صحيح"}


def spelling_sensitivity(cases) -> dict:
    """الخطأ الإملائي غير المؤثر مش بيترفض، والمؤثر بيتخصم بقدر أثره (البند ٨٩٩)."""
    problems = []
    for case in cases or []:
        changes = bool(case.get("changes_meaning"))
        rejected = bool(case.get("rejected"))
        if not changes and rejected:
            problems.append(f"{case.get('id')}: خطأ إملائي غير مؤثر رفض الإجابة")
        if changes and not rejected:
            problems.append(f"{case.get('id')}: خطأ إملائي غيّر المعنى وعدّى")
    if problems:
        return {"ok": False, "problems": problems, "verdict": "؛ ".join(problems)}
    return {"ok": True, "problems": [], "count": len(cases or []),
            "verdict": f"{len(cases or [])} حالة إملائية بحكم صحيح"}


# ---------------------------------------------------------------- ٩٠٠ مؤشر الإثبات

def grounded_score_ratio(items) -> dict:
    """نسبة البنود اللي ليها اقتباس ومرجع ومعيار وسبب قرار (البند ٩٠٠)."""
    total = len(items or [])
    full = [i for i in items or []
            if i.get("quote") and i.get("reference") and i.get("criterion")
            and i.get("reason")]
    ratio = (len(full) / total) if total else 0.0
    return {"total": total, "grounded": len(full), "ratio": round(ratio, 3),
            "panel": "لوحة داخلية منفصلة عن عدد الاختبارات الناجحة",
            "verdict": (f"{len(full)} من {total} بند مثبت بالكامل ({ratio:.0%})" if total
                        else "مفيش بنود")}

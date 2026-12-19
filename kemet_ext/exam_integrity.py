"""سلامة الامتحان والتصحيح: ثبات الحكم، فارغة مقابل ناقصة، عيوب السؤال والمفتاح،
حساب الدرجة ونقلها، هوية المحاولة، واكتمال البنود.

البنود ٨٢٢–٨٤١ من دفعة ٧. القاعدة: التقرير مايتعرضش قبل ما يتحسب من بنوده،
ويطابق المحفوظ، ويبقى مربوط بمحاولة واحدة معروفة.
"""
from __future__ import annotations

import hashlib
import re
from fractions import Fraction

from .proofcheck import _covered_by, _words

UNDECIDED = "تعذر التقييم"


# ---------------------------------------------------------------- ٨٢٢–٨٢٣ الثبات

def stability_report(scores, label: str = "الصياغة") -> dict:
    """نفس الإجابة المفروض تاخد نفس الدرجة مهما اتغيّرت الصياغة أو الترتيب."""
    values = [float(s) for s in scores or []]
    if len(values) < 2:
        return {"stable": None, "spread": 0.0, "scores": values,
                "verdict": "محتاج نسختين على الأقل عشان أقيس الثبات"}
    spread = max(values) - min(values)
    if spread == 0:
        return {"stable": True, "spread": 0.0, "scores": values,
                "verdict": f"الدرجة ثابتة على {len(values)} نسخ من {label}"}
    return {"stable": False, "spread": round(spread, 4), "scores": values,
            "verdict": f"الدرجة اتغيرت {spread:g} بمجرد تغيير {label} — "
                       f"الحكم مش ثابت"}


# ---------------------------------------------------------------- ٨٢٤ فارغة/ناقصة

def empty_or_partial(answer: str, required_terms) -> dict:
    """إجابة قصيرة مش معناها صفر: نفرّق بين مفيش محتوى وفيه جزء (البند ٨٢٤)."""
    body = str(answer or "").strip()
    if not body:
        return {"state": "فارغة", "score_state": "فارغة", "hits": [],
                "verdict": "الإجابة فارغة — مفيش محتوى يتصحّح"}
    hits = [t for t in required_terms or [] if _covered_by(_words(t), body, 0.5)]
    if not hits:
        return {"state": "بعيدة", "score_state": "بعيدة", "hits": [],
                "verdict": "الإجابة مش فارغة بس مفيش فيها أي عنصر مطلوب — مش صفر لعدم وجود إجابة"}
    if len(hits) < len(required_terms):
        return {"state": "ناقصة", "score_state": "جزئية", "hits": hits,
                "verdict": f"إجابة ناقصة: فيها {len(hits)} من {len(required_terms)} عنصر"}
    return {"state": "كاملة", "score_state": "كاملة", "hits": hits,
            "verdict": "كل العناصر موجودة"}


# ---------------------------------------------------------------- ٨٢٥–٨٢٦ الاختصار والتغطية

def accept_concise(answer: str, required_points) -> dict:
    """الإجابة المختصرة اللي بتغطي كل المطلوب تاخد الدرجة كاملة (البند ٨٢٥)."""
    body = str(answer or "")
    hits = [p for p in required_points or [] if _covered_by(_words(p), body, 0.5)]
    full = bool(required_points) and len(hits) == len(required_points)
    return {"full": full, "hits": hits, "words": len(body.split()),
            "verdict": ("مختصرة بس استوفت كل العناصر — درجة كاملة" if full
                        else f"ناقصة: {len(hits)} من {len(required_points)} عنصر")}


def coverage(answer: str, required_points) -> dict:
    """التغطية بتتقاس بالعناصر لا بعدد الكلمات (البند ٨٢٦)."""
    body = str(answer or "")
    hits = [p for p in required_points or [] if _covered_by(_words(p), body, 0.5)]
    missing = [p for p in required_points or [] if p not in hits]
    ratio = len(hits) / len(required_points) if required_points else 0.0
    long_but_thin = len(body.split()) > 60 and missing
    return {"ratio": round(ratio, 3), "hits": hits, "missing": missing,
            "words": len(body.split()), "long_but_thin": bool(long_but_thin),
            "verdict": (f"الإجابة طويلة ({len(body.split())} كلمة) بس ناقصة: "
                        + "، ".join(missing)) if long_but_thin
                       else f"تغطية {len(hits)} من {len(required_points or [])} عنصر"}


# ---------------------------------------------------------------- ٨٢٧ النسخ السطحي

def copied_without_application(answer: str, source: str,
                               requires_application: bool = True) -> dict:
    """تشابه عالي مع المصدر من غير تطبيق = إعادة صياغة مش فهم (البند ٨٢٧)."""
    mine, theirs = _words(answer), _words(source)
    if not mine or not theirs:
        return {"similar": False, "flagged": False,
                "verdict": "مفيش نص كافي للمقارنة"}
    overlap = len(mine & theirs) / max(1, len(mine))
    similar = overlap >= 0.8
    flagged = similar and requires_application
    if flagged:
        verdict = (f"تشابه {overlap:.0%} مع المصدر والسؤال تطبيقي — "
                   f"مفيش دليل تطبيق، محتاج سؤال شفهي أو تطبيق جديد")
    elif similar:
        verdict = f"تشابه {overlap:.0%} مع المصدر — مقبول لسؤال نقلي"
    else:
        verdict = f"صياغة مستقلة ({overlap:.0%} تشابه)"
    return {"similar": similar, "overlap": round(overlap, 3), "flagged": flagged,
            "verdict": verdict}


# ---------------------------------------------------------------- ٨٢٨–٨٣١ عيوب السؤال

def question_defect(question: str, givens=None, requirement: str = "") -> dict:
    """خلل في السؤال نفسه بيوقف التصحيح القطعي (البند ٨٢٨)."""
    q = str(question or "")
    req = str(requirement or "")
    problems = []
    if not req.strip() and not re.search(r"(احسب|اذكر|اشرح|وضّح|قارن|ما هو|ما هي|علّل|أثبت|بيّن)", q):
        problems.append("مفيش مطلوب واضح في السؤال")
    seen = {}
    for key, value in (givens or []):
        if key in seen and seen[key] != value:
            problems.append(f"المعطى {key} متكرر بقيمتين ({seen[key]} و{value})")
        seen[key] = value
    if seen and req:
        asked = set(re.findall(r"[A-Za-z\u0621-\u064a]{2,}", req))
        known = set(seen) | set(re.findall(r"[A-Za-z\u0621-\u064a]{2,}", q))
        unknown = [w for w in asked if w not in known and len(w) > 2]
        if len(unknown) > 3:
            problems.append("السؤال بيطلب رموز مش معطاة: " + "، ".join(sorted(unknown)[:3]))
    if problems:
        return {"defect": True, "suspend": True, "problems": problems,
                "verdict": "خلل في السؤال (" + "؛ ".join(problems) +
                           ") — التصحيح القطعي موقوف"}
    return {"defect": False, "suspend": False, "problems": [],
            "verdict": "السؤال متسق مع المعطيات والمطلوب"}


def multiple_correct(options, verdicts: dict) -> dict:
    """أكتر من اختيار صحيح بسبب خلل في السؤال (البند ٨٢٩)."""
    correct = [opt for opt in options or [] if verdicts.get(opt) is True]
    keyed = [opt for opt in options or [] if verdicts.get(opt) == "مفتاح"]
    if len(correct) > 1:
        return {"valid": True, "correct": correct, "keyed": keyed,
                "verdict": "السؤال فيه أكتر من إجابة صحيحة (" + "، ".join(correct) +
                           ") — كلها بتتقبل والسؤال بيتراجع"}
    if not correct:
        return {"valid": False, "correct": [], "keyed": keyed,
                "verdict": "مفيش اختيار صحيح وفق المرجع — السؤال معلّق"}
    return {"valid": True, "correct": correct, "keyed": keyed,
            "verdict": "إجابة صحيحة واحدة"}


def key_conflict(key_choice: str, reference_fact: str) -> dict:
    """مفتاح الإجابة لازم يطابق المرجع، وإلا التصحيح بيقف (البند ٨٣٠)."""
    if not str(reference_fact or "").strip():
        return {"conflict": False, "known": False,
                "verdict": "مفيش مرجع أقارن بيه — المفتاح مش متحقّق"}
    same = _covered_by(_words(key_choice), reference_fact, 0.5) or \
        _covered_by(_words(reference_fact), key_choice, 0.5)
    if same:
        return {"conflict": False, "known": True, "verdict": "المفتاح مطابق للمرجع"}
    return {"conflict": True, "known": True,
            "verdict": f"المفتاح بيقول «{key_choice}» والمرجع بيقول «{reference_fact}» — "
                       f"التصحيح موقوف لحد ما يتحدد الصح"}


_OPEN_MARKS = ("رأيك", "برأيك", "وجهة نظرك", "فسّر", "ناقش", "حلّل", "توقّعك",
               "ما توقعك", "اذكر أسباب", "قيّم")


def open_question(question: str) -> dict:
    """سؤال مش له إجابة واحدة: معايير قبول متعددة بدل مفتاح (البند ٨٣١)."""
    q = str(question or "")
    marks = [m for m in _OPEN_MARKS if m in q]
    if not marks:
        return {"open": False, "criteria": [],
                "verdict": "السؤال بيطلب إجابة محددة"}
    criteria = [
        "ذكر موقف واضح مبني على معطيات السؤال",
        "سند واحد على الأقل من المنهج أو من المعطيات",
        "الخلاصة متسقة مع الموقف المذكور",
    ]
    return {"open": True, "marks": marks, "criteria": criteria,
            "verdict": "سؤال مفتوح (" + "، ".join(marks) +
                       ") — بيتصحح بمعايير قبول متعددة مش بمفتاح"}


# ---------------------------------------------------------------- ٨٣٢–٨٣٥ الحساب

def transfer_score(rows, displayed) -> dict:
    """الدرجة المعروضة لازم تطلع من البنود المعتمدة بنفسها (البند ٨٣٢)."""
    approved = [r for r in rows or [] if r.get("approved", True)]
    total = sum(Fraction(str(r.get("score") or 0)) for r in approved)
    total = Fraction(total).limit_denominator(10000)
    shown = None if displayed is None else Fraction(str(displayed)).limit_denominator(10000)
    if shown is not None and shown != total:
        return {"ok": False, "computed": float(total), "displayed": float(shown),
                "verdict": f"المعروض {float(shown):g} والمحسوب من البنود {float(total):g} — "
                           f"التقرير مرفوض"}
    return {"ok": True, "computed": float(total), "displayed": None if shown is None else float(shown),
            "count": len(approved),
            "verdict": f"الدرجة محسوبة من {len(approved)} بند = {float(total):g}"}


def check_bounds(score, max_score, min_score=0) -> dict:
    """الدرجة لازم تبقى بين الصفر والحد الأقصى (البند ٨٣٣)."""
    value = Fraction(str(score)).limit_denominator(10000)
    top = Fraction(str(max_score)).limit_denominator(10000)
    bottom = Fraction(str(min_score)).limit_denominator(10000)
    if value > top:
        return {"ok": False, "clamped": float(top), "verdict": f"الدرجة {float(value):g} أكبر من الحد {float(top):g} — بتتحدد بالحد الأقصى"}
    if value < bottom:
        return {"ok": False, "clamped": float(bottom), "verdict": f"الدرجة {float(value):g} أقل من الصفر — بتتحدد بصفر"}
    return {"ok": True, "clamped": float(value), "verdict": "الدرجة جوه الحدود"}


def exact_total(parts, decimals: int = 1) -> dict:
    """جمع الكسور بدقتها والتقريب مرة واحدة في الآخر (البند ٨٣٤)."""
    exact = sum((Fraction(str(p)) for p in parts or []), Fraction(0))
    quant = Fraction(1, 10 ** decimals)
    rounded = float((exact / quant).__round__() * quant) if decimals else float(round(exact))
    stepwise = 0.0
    for p in parts or []:
        stepwise += round(float(Fraction(str(p))), decimals)
    drift = round(stepwise - rounded, 6)
    return {"exact": float(exact), "rounded": rounded, "stepwise": round(stepwise, 6),
            "drift": drift, "rule": f"تقريب واحد لـ{decimals} خانة في الآخر",
            "verdict": (f"الجمع الدقيق {float(exact):g} والتقريب مرة واحدة = {rounded:g}"
                        + (f" (التقريب خطوة بخطوة بيزيغ {drift:+g})" if drift else ""))}


def reproduce(log_rows) -> dict:
    """الدرجة النهائية بتتعاد من سجل البنود والأوزان والعملية (البند ٨٣٥)."""
    total = Fraction(0)
    for row in log_rows or []:
        score = Fraction(str(row.get("score") or 0))
        weight = Fraction(str(row.get("weight") or 1))
        op = row.get("op") or "multiply"
        total += score * weight if op == "multiply" else score
    value = float(total.limit_denominator(10000))
    return {"total": value, "steps": len(log_rows or []),
            "verdict": f"الدرجة اتعادت من {len(log_rows or [])} بند = {value:g}"}


# ---------------------------------------------------------------- ٨٣٦–٨٣٨ التقرير والمحاولة

def report_matches_record(report: dict, record: dict, fields=("score", "of")) -> dict:
    """التقرير المعروض لازم يطابق السجل المحفوظ (البند ٨٣٦)."""
    diffs = []
    for field in fields:
        if report.get(field) != record.get(field):
            diffs.append({"field": field, "report": report.get(field),
                          "record": record.get(field)})
    if diffs:
        names = "، ".join(f"{d['field']} ({d['report']}≠{d['record']})" for d in diffs)
        return {"match": False, "diffs": diffs,
                "verdict": f"التقرير مختلف عن المحفوظ في: {names} — مرفوض"}
    return {"match": True, "diffs": [], "verdict": "التقرير مطابق للسجل"}


def versioned_result(history, result: dict, reason: str = "") -> dict:
    """مفيش تعديل صامت: كل نتيجة بإصدار وسبب (البند ٨٣٧)."""
    rows = list(history or [])
    previous = rows[-1] if rows else None
    version = (int(previous["version"]) + 1) if previous else 1
    changed = bool(previous) and previous.get("score") != result.get("score")
    if changed and not str(reason or "").strip():
        return {"saved": False, "version": None, "history": rows,
                "verdict": "الدرجة اتغيرت من غير سبب مكتوب — التعديل الصامت مرفوض"}
    entry = {"version": version, "score": result.get("score"),
             "of": result.get("of"), "attempt": result.get("attempt"),
             "reason": reason,
             "fingerprint": hashlib.sha256(
                 f"{result.get('attempt')}|{result.get('score')}|{result.get('of')}".encode()).hexdigest()}
    rows.append(entry)
    verdict = (f"النتيجة اتسجلت كإصدار {version} (كانت {previous.get('score')}، السبب: {reason})"
               if changed else f"النتيجة مسجلة كإصدار {version}")
    return {"saved": True, "version": version, "history": rows, "verdict": verdict}


def new_attempt(attempt_id: str, artifacts=None) -> dict:
    """كل مقتطف ومرجع ودرجة لازم يحملوا نفس معرّف المحاولة (البند ٨٣٨)."""
    if not str(attempt_id or "").strip():
        return {"ok": False, "attempt": "", "mismatched": [],
                "verdict": "مفيش معرّف محاولة — التقرير مش مربوط بحاجة"}
    mismatched = [a for a in artifacts or [] if str(a.get("attempt") or attempt_id) != attempt_id]
    if mismatched:
        return {"ok": False, "attempt": attempt_id, "mismatched": mismatched,
                "verdict": f"{len(mismatched)} عنصر من محاولة تانية — مرفوض"}
    return {"ok": True, "attempt": attempt_id, "mismatched": [],
            "verdict": f"كل العناصر ({len(artifacts or [])}) مربوطة بالمحاولة {attempt_id}"}


# ---------------------------------------------------------------- ٨٣٩–٨٤١ الاكتمال

def items_complete(expected_items, decisions: dict) -> dict:
    """التقرير مايتعتمدش وفيه بند من غير حالة نهائية (البند ٨٣٩)."""
    pending = [item for item in expected_items or []
               if decisions.get(item) in (None, "", "قيد الانتظار")]
    if pending:
        return {"complete": False, "pending": pending,
                "verdict": f"{len(pending)} بند من {len(expected_items or [])} من غير قرار: "
                           + "، ".join(pending)}
    return {"complete": True, "pending": [],
            "verdict": f"كل البنود ({len(expected_items or [])}) لها قرار"}


def undecidable(reason: str, item: str = "") -> dict:
    """بند مش مقروء ≠ صفر: حالة مستقلة بسبب (البند ٨٤٠)."""
    why = str(reason or "").strip()
    if not why:
        why = "مفيش سبب مذكور"
    return {"item": item, "state": UNDECIDED, "score": None,
            "ask_rewrite": True,
            "verdict": f"{UNDECIDED}: {why} — مفيش خصم، والمطلوب إعادة كتابة الجزء ده"}


def image_quality_gate(regions: dict, item_regions: dict,
                       min_quality: float = 0.5) -> dict:
    """جودة القراءة لكل منطقة، والبنود اللي على منطقة ضعيفة بتتحول لغير محسومة (٨٤١)."""
    blocked = []
    for item, keys in (item_regions or {}).items():
        keys = [keys] if isinstance(keys, str) else list(keys)
        poor = [k for k in keys if float(regions.get(k, 1.0)) < min_quality]
        if poor:
            blocked.append({"item": item, "regions": poor,
                            "quality": [float(regions.get(k, 1.0)) for k in poor]})
    if blocked:
        names = "، ".join(b["item"] for b in blocked)
        return {"ok": False, "blocked": blocked,
                "verdict": f"جودة الصورة منخفضة في بنود: {names} — بتتحول لـ{UNDECIDED} "
                           f"ومطلوب صورة أوضح"}
    return {"ok": True, "blocked": [], "verdict": "جودة القراءة كافية لكل البنود"}

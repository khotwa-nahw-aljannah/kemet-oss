"""مؤشرات الاحتفاظ: بصمة الاسترجاع المؤجل، التمييز بين المتشابه، الحفظ السياقي، سرعة الاستدعاء، اختلاف
الصياغة، المعنى دون المصطلح، الاستعادة بعد الخطأ، التداخل بين الدروس، اكتمال الروابط، الحفظ المتسلسل،
ثبات الإجابة، الانحراف عن المصدر، الأصل والاستنتاج، توازن الحفظ والفهم، الفهم بلا احتفاظ، الحفظ بلا
تطبيق، كفاءة المراجعة، نضج المحفوظ، المراجعة بعد الانقطاع، الحفظ المجزأ، جودة المراجعة الذاتية،
والجاهزية التراكمية.

بنود دفعة ١٥ب chatgpt (high): ٢٠٢٩–٢٠٩٥.
"""
from __future__ import annotations

import re

DEVICE_KINDS = ("حذف", "إضافة", "استبدال")

MATURITY = ("ناشئ", "متقدم", "مستقر")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def _tokens(text: str) -> list:
    return [w for w in _norm(text).split() if w]


def _pct(value, label: str = "نسبة") -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} غير صالحة")
    if not 0 <= v <= 100:
        raise ValueError(f"{label} خارج النطاق")
    return v


def delayed_fingerprint(immediate, delayed) -> dict:
    """٢٠٢٩: مقدار الاحتفاظ بين الاختبار الفوري والاختبار المؤجل."""
    try:
        i = _pct(immediate, "نتيجة فورية")
        d = _pct(delayed, "نتيجة مؤجلة")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    return {"ok": True, "immediate": i, "delayed": d,
            "retention": round(d / i * 100) if i else None,
            "weak_retention": d < i * 0.7}


def confusable_pairs(pairs: list, confusions: list = None) -> dict:
    """٢٠٣٠: أزواج متشابهة، وتحديد ما يميز كل واحدة، ومراجعة حالات الخلط."""
    clean = []
    for p in pairs or []:
        if isinstance(p, (list, tuple)) and len(p) == 2:
            a, b = str(p[0]).strip(), str(p[1]).strip()
            if a and b and _norm(a) != _norm(b):
                clean.append((a, b))
    if not clean:
        return {"ok": False, "reason": "لا أزواج صالحة"}
    mixed = [str(c).strip() for c in (confusions or []) if str(c).strip()]
    return {"ok": True, "pairs": clean, "confused": mixed,
            "custom_review": bool(mixed)}


def context_detector(inside_context, outside_context) -> dict:
    """٢٠٣١: الاسترجاع داخل سياقه الأصلي وخارجه."""
    try:
        a = _pct(inside_context, "داخل السياق")
        b = _pct(outside_context, "خارج السياق")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    return {"ok": True, "inside": a, "outside": b,
            "context_dependent": a - b >= 20}


def recall_speed(seconds_list: list) -> dict:
    """٢٠٣٢: زمن الوصول للإجابة يصنف سهولة الاستدعاء."""
    vals = []
    for s in seconds_list or []:
        try:
            v = float(s)
        except (TypeError, ValueError):
            return {"ok": False, "reason": "زمن غير صالح"}
        if v <= 0:
            return {"ok": False, "reason": "زمن غير صالح"}
        vals.append(v)
    if not vals:
        return {"ok": False, "reason": "لا قياسات زمنية"}
    avg = sum(vals) / len(vals)
    level = "سهل" if avg <= 5 else ("متوسط" if avg <= 15 else "صعب")
    return {"ok": True, "average_seconds": round(avg, 1), "level": level}


def rephrase_test(original_answer: str, rephrased_answer: str) -> dict:
    """٢٠٣٣: نفس المطلوب بصياغة مختلفة."""
    if not str(original_answer or "").strip():
        return {"ok": False, "reason": "الاختبار يحتاج الإجابة الأصلية"}
    a, b = set(_tokens(original_answer)), set(_tokens(rephrased_answer))
    if not b:
        return {"ok": False, "reason": "لا إجابة بصياغة جديدة"}
    overlap = len(a & b) / len(a) if a else 0
    return {"ok": True, "overlap": round(overlap, 2),
            "same_meaning": overlap >= 0.5}


def meaning_without_term(term: str, description: str, recalled_term: str) -> dict:
    """٢٠٣٦: وصف المعنى دون المصطلح ثم استحضاره."""
    if not str(term or "").strip() or not str(description or "").strip():
        return {"ok": False, "reason": "الاختبار يحتاج المصطلح ووصفه"}
    return {"ok": True, "term": str(term).strip(), "description": str(description).strip(),
            "recalled": _norm(recalled_term) == _norm(term),
            "term_shown": False}


def recover_after_error(item: str, corrected: bool, retested: bool) -> dict:
    """٢٠٣٨: التصحيح ثم إعادة الاختبار في جلسة مستقلة."""
    if not str(item or "").strip():
        return {"ok": False, "reason": "المؤشر يحتاج المعلومة"}
    return {"ok": True, "item": str(item).strip(), "corrected": bool(corrected),
            "retested": bool(retested),
            "needs_retest": bool(corrected) and not retested}


def interference(first: str, second: str, mixed_correct: bool) -> dict:
    """٢٠٣٩: التداخل بين درسين متقاربين يظهر في الاختبار المختلط."""
    if not str(first or "").strip() or not str(second or "").strip():
        return {"ok": False, "reason": "الاختبار يحتاج المعلومتين"}
    return {"ok": True, "items": [str(first).strip(), str(second).strip()],
            "mixed_correct": bool(mixed_correct),
            "interference": not mixed_correct}


def links_completeness(links: list) -> dict:
    """٢٠٤٠: الروابط المعرفية الصحيحة والناقصة."""
    correct, missing = [], []
    for l in links or []:
        if not isinstance(l, dict):
            continue
        pair = str(l.get("pair", "")).strip()
        ok = bool(l.get("correct"))
        if pair:
            (correct if ok else missing).append(pair)
    if not correct and not missing:
        return {"ok": False, "reason": "لا روابط مسجلة"}
    return {"ok": True, "correct": correct, "missing": missing,
            "complete": not missing}


def sequence_function(asked_element: str, explained: bool, related: bool) -> dict:
    """٢٠٤٢: وظيفة عنصر داخل تسلسل وموقعه، لا حفظ الترتيب آليًا."""
    if not str(asked_element or "").strip():
        return {"ok": False, "reason": "الاختبار يحتاج العنصر المسؤول عنه"}
    return {"ok": True, "element": str(asked_element).strip(),
            "explained_function": bool(explained), "related_to_rest": bool(related),
            "mechanical_sequence": not (explained and related)}


def answer_stability(answers: list) -> dict:
    """٢٠٤٥: ثبات الإجابة عبر أيام مختلفة."""
    clean = [_norm(a) for a in (answers or []) if str(a).strip()]
    if len(clean) < 2:
        return {"ok": False, "reason": "الثبات يحتاج إجابتين على الأقل"}
    return {"ok": True, "stable": len(set(clean)) == 1,
            "variants": len(set(clean))}


def deviation_from_source(answer: str, reference: str) -> dict:
    """٢٠٤٦: الانحراف عن النص المرجعي: حذف أو إضافة أو استبدال."""
    a, r = _tokens(answer), _tokens(reference)
    if not a or not r:
        return {"ok": False, "reason": "المقارنة تحتاج الإجابة والمرجع"}
    remaining = list(r)
    extra = []
    for w in a:
        if w in remaining:
            remaining.remove(w)
        else:
            extra.append(w)
    kinds = []
    if remaining:
        kinds.append("حذف")
    if extra:
        kinds.append("إضافة")
    if remaining and extra:
        kinds.append("استبدال")
    return {"ok": True, "missing": remaining, "extra": extra,
            "kinds": kinds, "matches_reference": not kinds}


def original_vs_inference(items: list) -> dict:
    """٢٠٤٧: تصنيف العبارات إلى نص أصلي أو استنتاج."""
    correct, wrong = [], []
    for it in items or []:
        if not isinstance(it, dict):
            continue
        text = str(it.get("text", "")).strip()
        kind = str(it.get("kind", "")).strip()
        if kind not in ("نص أصلي", "استنتاج"):
            return {"ok": False, "reason": "تصنيف غير معروف", "kind": kind}
        (correct if it.get("classified_correctly") else wrong).append(text)
    if not correct and not wrong:
        return {"ok": False, "reason": "لا عبارات للتصنيف"}
    return {"ok": True, "correct": correct, "wrong": wrong,
            "needs_boundary_review": bool(wrong)}


def meaning_stability(elements: list, expressed: list) -> dict:
    """٢٠٤٨: العناصر الدلالية الأساسية تبقى مع تغير الألفاظ."""
    base = [str(e).strip() for e in (elements or []) if str(e).strip()]
    if not base:
        return {"ok": False, "reason": "لا عناصر دلالية"}
    said = [_norm(x) for x in (expressed or []) if str(x).strip()]
    missing = [e for e in base if not any(_norm(e) in s for s in said)]
    return {"ok": True, "missing": missing, "meaning_stable": not missing}


def example_variation(same_example_correct: bool, new_example_correct: bool) -> dict:
    """٢٠٥١: المفهوم يُختبر بمثاله المعتاد ثم بمثال مختلف."""
    return {"ok": True, "same_example": bool(same_example_correct),
            "new_example": bool(new_example_correct),
            "bound_to_example": bool(same_example_correct) and not new_example_correct}


def balance_memorise_understand(memorise, understand) -> dict:
    """٢٠٥٤: الفجوة بين اختبار الحفظ واختبار الفهم."""
    try:
        m = _pct(memorise, "نتيجة الحفظ")
        u = _pct(understand, "نتيجة الفهم")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    gap = round(m - u, 1)
    return {"ok": True, "memorise": m, "understand": u, "gap": gap,
            "needs_understanding": gap >= 20, "needs_memorising": gap <= -20}


def understand_without_retention(understanding, delayed_recall) -> dict:
    """٢٠٥٥: نجح الفهم وفشل الاحتفاظ المؤجل."""
    try:
        u = _pct(understanding, "فهم")
        d = _pct(delayed_recall, "استدعاء مؤجل")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    return {"ok": True, "understanding": u, "delayed": d,
            "understanding_without_retention": u - d >= 20}


def memorise_without_apply(recall, applied) -> dict:
    """٢٠٥٦: الحفظ المباشر مع فشل التطبيق على موقف جديد."""
    try:
        r = _pct(recall, "استرجاع")
        a = _pct(applied, "تطبيق")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    return {"ok": True, "recall": r, "applied": a,
            "memorise_without_apply": r - a >= 20}


def review_efficiency(gain, minutes) -> dict:
    """٢٠٦٥: مقدار التحسن مقابل زمن المراجعة."""
    try:
        g = float(gain)
        m = float(minutes)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "بيانات غير صالحة"}
    if m <= 0:
        return {"ok": False, "reason": "زمن غير صالح"}
    return {"ok": True, "gain": g, "minutes": m, "per_minute": round(g / m, 2)}


def expected_gain(history: list) -> dict:
    """٢٠٦٦: تقدير عائد المراجعة لكل موضوع وترتيبها بالعائد."""
    rows = []
    for h in history or []:
        if not isinstance(h, dict):
            continue
        topic = str(h.get("topic", "")).strip()
        try:
            gains = [float(g) for g in (h.get("gains") or [])]
        except (TypeError, ValueError):
            return {"ok": False, "reason": "مكاسب غير صالحة"}
        if topic and gains:
            rows.append({"topic": topic, "expected": round(sum(gains) / len(gains), 1)})
    if not rows:
        return {"ok": False, "reason": "لا تاريخ مراجعات"}
    rows.sort(key=lambda r: -r["expected"])
    return {"ok": True, "order": [r["topic"] for r in rows], "by_gain": True}


def shift_to_understanding(verbal_recall, explanation, link) -> dict:
    """٢٠٦٨: التحول لتدريب الفهم عند استقرار الحفظ اللفظي."""
    try:
        v = _pct(verbal_recall, "استرجاع لفظي")
        e = _pct(explanation, "تفسير")
        l = _pct(link, "ربط")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    return {"ok": True, "verbal": v, "explain": e, "link": l,
            "shift": v >= 85 and (e < 70 or l < 70)}


def maturity(successful_sessions: int, gaps_spaced: bool, hard_questions: bool) -> dict:
    """٢٠٨٢: تصنيف المحفوظ ناشئًا أو متقدمًا أو مستقرًا بمعايير محددة."""
    try:
        n = int(successful_sessions)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد جلسات غير صالح"}
    if n < 0:
        return {"ok": False, "reason": "عدد جلسات غير صالح"}
    if n >= 4 and gaps_spaced and hard_questions:
        level = "مستقر"
    elif n >= 2:
        level = "متقدم"
    else:
        level = "ناشئ"
    return {"ok": True, "sessions": n, "level": level, "criteria_explicit": True}


def after_long_break(diagnostic_score, previously_mastered: bool = True) -> dict:
    """٢٠٨٣: بعد الانقطاع: ما يحتاج استعادة وما يحتاج تعلمًا جديدًا."""
    try:
        s = _pct(diagnostic_score, "درجة تشخيصية")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    if not previously_mastered:
        return {"ok": True, "score": s, "action": "تعلم من جديد"}
    if s >= 70:
        return {"ok": True, "score": s, "action": "لا حاجة لإعادة التعلم"}
    if s >= 40:
        return {"ok": True, "score": s, "action": "استعادة سريعة"}
    return {"ok": True, "score": s, "action": "إعادة تعلم"}


def fragmented_vs_whole(parts_scores: list, whole_score) -> dict:
    """٢٠٨٦: الأجزاء تُختبر وحدها ثم الدرس كوحدة متكاملة."""
    vals = []
    for p in parts_scores or []:
        try:
            vals.append(_pct(p, "درجة جزء"))
        except ValueError as exc:
            return {"ok": False, "reason": str(exc)}
    if not vals:
        return {"ok": False, "reason": "لا درجات أجزاء"}
    try:
        w = _pct(whole_score, "درجة الوحدة")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    avg = sum(vals) / len(vals)
    return {"ok": True, "parts_average": round(avg, 1), "whole": w,
            "fragmented": avg - w >= 20}


def self_review_quality(answer: str, self_correction: str, source: str) -> dict:
    """٢٠٨٧: مقارنة التصحيح الذاتي بالمصدر لكشف أخطاء التقييم الذاتي."""
    if not str(answer or "").strip() or not str(source or "").strip():
        return {"ok": False, "reason": "المؤشر يحتاج الإجابة والمصدر"}
    a, s = set(_tokens(answer)), set(_tokens(source))
    c = set(_tokens(self_correction))
    source_overlap = len(a & s) / len(s) if s else 0
    correction_overlap = len(c & s) / len(s) if s else 0
    return {"ok": True, "answer_match": round(source_overlap, 2),
            "correction_match": round(correction_overlap, 2),
            "misjudged": correction_overlap < source_overlap}


def exam_readiness(units: list) -> dict:
    """٢٠٩٥: الجاهزية التراكمية من ثبات الاستدعاء وتغطية المحتوى."""
    if not isinstance(units, list) or not units:
        return {"ok": False, "reason": "لا وحدات مسجلة"}
    total_cov, total_stab, n = 0.0, 0.0, 0
    for u in units:
        if not isinstance(u, dict):
            return {"ok": False, "reason": "وحدة غير مفهومة"}
        try:
            cov = _pct(u.get("coverage"), "تغطية")
            stab = _pct(u.get("stability"), "ثبات")
        except ValueError as exc:
            return {"ok": False, "reason": str(exc)}
        total_cov += cov
        total_stab += stab
        n += 1
    readiness = round((total_cov / n) * 0.5 + (total_stab / n) * 0.5)
    return {"ok": True, "readiness": readiness,
            "cumulative_test": True, "by_study_order": False}

"""تدريب التلخيص: وحدة المقال من نهايته، ملخص الفقرة في عنوان، الملخص بأطوال مختلفة، التفاصيل الجوهرية
المحذوفة، التفاصيل غير الضرورية، الملخص المستقل، تغيير المعنى بالتلخيص، تلخيص النص الجدلي، تلخيص الفقرة
الشرعية، نسبة الاحتفاظ بالمعنى، الملخص من نقاط متناثرة، اكتمال الملخص، التلخيص على مراحل، والتلخيص دون
رأي.

بنود دفعة ١٨ chatgpt (high): ٢٤٥٤–٢٤٧٣.
"""
from __future__ import annotations

import re

LENGTH_BANDS = {"قصير": (5, 12), "متوسط": (13, 30), "طويل": (31, 80)}


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def essay_unity_from_end(conclusion: str, opening: str = "") -> dict:
    """٢٤٥٤: اختبار وحدة المقال من نهايته: هل الخاتمة تحمل الفكرة نفسها."""
    c = _w(conclusion)
    if not c:
        return {"ok": False, "reason": "الاختبار يحتاج خاتمة"}
    o = _w(opening)
    shared = []
    if o:
        ow = {w for w in re.split(r"\s+", o) if len(w) > 3}
        shared = [w for w in ow if w in c]
    return {"ok": True, "conclusion": c, "shared_with_opening": shared,
            "unity": bool(shared) if o else None}


def paragraph_title(paragraph: str, max_words: int = 6) -> dict:
    """٢٤٥٥: ملخص الفقرة في عنوان دقيق."""
    p = _w(paragraph)
    if not p:
        return {"ok": False, "reason": "العنوان يحتاج فقرة"}
    try:
        m = int(max_words)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "حد الكلمات غير صالح"}
    if m < 2:
        return {"ok": False, "reason": "العنوان يحتاج كلمتين على الأقل"}
    words = p.split()
    return {"ok": True, "paragraph": p, "max_words": m,
            "title_draft": " ".join(words[:m]), "exact": len(words) <= m}


def summary_lengths(source: str, summaries) -> dict:
    """٢٤٥٦: الملخص بأطوال مختلفة مع بيان ما يُحذف في كل طول."""
    s = _w(source)
    if not s:
        return {"ok": False, "reason": "المدرب يحتاج نصًا"}
    bands = {}
    for key, (lo, hi) in LENGTH_BANDS.items():
        bands[key] = {"min_words": lo, "max_words": hi}
    given = _list(summaries)
    out_of_band = []
    for g in given:
        n = len(g.split())
        if not any(lo <= n <= hi for lo, hi in LENGTH_BANDS.values()):
            out_of_band.append(g)
    return {"ok": True, "source_words": len(s.split()), "bands": bands,
            "summaries": given, "out_of_band": out_of_band}


def dropped_essentials(summary: str, essentials) -> dict:
    """٢٤٥٧: التفاصيل الجوهرية المحذوفة من الملخص."""
    sm = _w(summary)
    if not sm:
        return {"ok": False, "reason": "الفحص يحتاج ملخصًا"}
    es = _list(essentials)
    if not es:
        return {"ok": False, "reason": "الفحص يحتاج التفاصيل الجوهرية"}
    dropped = [e for e in es if e not in sm]
    return {"ok": True, "dropped": dropped, "complete": not dropped}


def unnecessary_details(summary: str, keep_words) -> dict:
    """٢٤٥٨: التفاصيل غير الضرورية التي زادت في الملخص."""
    sm = _w(summary)
    if not sm:
        return {"ok": False, "reason": "الفحص يحتاج ملخصًا"}
    keep = _list(keep_words)
    extra = []
    for w in re.split(r"[\s،.]+", sm):
        w = w.strip()
        if len(w) > 3 and keep and w not in keep:
            extra.append(w)
    return {"ok": True, "extra": extra[:10], "lean": not extra}


def independent_summary(summary: str, source_terms) -> dict:
    """٢٤٦٠: الملخص يُفهم وحده دون الرجوع للنص."""
    sm = _w(summary)
    if not sm:
        return {"ok": False, "reason": "الفحص يحتاج ملخصًا"}
    terms = _list(source_terms)
    unexplained = [t for t in terms if t in sm]
    return {"ok": True, "summary": sm, "borrowed_terms": unexplained,
            "needs_context": bool(unexplained)}


def meaning_changed(summary: str, source_claim: str) -> dict:
    """٢٤٦١: هل غيّر التلخيص معنى النص."""
    sm, sc = _w(summary), _w(source_claim)
    if not sm or not sc:
        return {"ok": False, "reason": "الفحص يحتاج ملخصًا ودعوى الأصل"}
    sw = {w for w in re.split(r"\s+", sc) if len(w) > 3}
    mw = {w for w in re.split(r"\s+", sm) if len(w) > 3}
    ratio = round(len(sw & mw) / len(sw), 2) if sw else 0.0
    return {"ok": True, "overlap": ratio, "changed": ratio < 0.34}


def argumentative_summary(sides, summary: str = "") -> dict:
    """٢٤٦٢: تلخيص النص الجدلي يعرض الرأيين دون ترجيح غير مطلوب."""
    sd = _list(sides)
    if len(sd) < 2:
        return {"ok": False, "reason": "النص الجدلي يحتاج رأيين"}
    sm = _w(summary)
    missing = [s for s in sd if sm and s not in sm]
    return {"ok": True, "sides": sd, "summary": sm or None,
            "missing_sides": missing, "balanced": bool(sm) and not missing}


def sharia_summary(text: str, elements) -> dict:
    """٢٤٦٥: تلخيص الفقرة الشرعية مع الحفاظ على الحكم والعلة والدليل."""
    t = _w(text)
    if not t:
        return {"ok": False, "reason": "التلخيص يحتاج نصًا شرعيًا"}
    es = _list(elements)
    if not es:
        return {"ok": False, "reason": "التلخيص يحتاج عناصره"}
    missing = [e for e in es if e not in t]
    return {"ok": True, "elements": es, "missing": missing,
            "no_ijtihad": True, "complete": not missing}


def retention_ratio(summary: str, key_points) -> dict:
    """٢٤٦٧: نسبة الاحتفاظ بالمعنى."""
    sm = _w(summary)
    kp = _list(key_points)
    if not sm or not kp:
        return {"ok": False, "reason": "المقياس يحتاج ملخصًا ونقاطًا"}
    kept = [k for k in kp if k in sm]
    return {"ok": True, "kept": kept, "ratio": round(len(kept) / len(kp), 2),
            "enough": len(kept) / len(kp) >= 0.6}


def summary_from_scattered(points) -> dict:
    """٢٤٦٩: الملخص من نقاط متناثرة."""
    ps = _list(points)
    if len(ps) < 2:
        return {"ok": False, "reason": "التلخيص يحتاج نقطتين على الأقل"}
    return {"ok": True, "points": ps, "order": "كما وردت", "unify": True}


def summary_completeness(summary: str, required) -> dict:
    """٢٤٧٠: اكتمال الملخص قبل التسليم."""
    sm = _w(summary)
    rq = _list(required)
    if not sm:
        return {"ok": False, "reason": "الفحص يحتاج ملخصًا"}
    if not rq:
        return {"ok": False, "reason": "الفحص يحتاج عناصر مطلوبة"}
    missing = [r for r in rq if r not in sm]
    return {"ok": True, "missing": missing, "ready": not missing}


def staged_summary(stages) -> dict:
    """٢٤٧١: تلخيص النص الطويل على مراحل."""
    st = _list(stages)
    if len(st) < 2:
        return {"ok": False, "reason": "التلخيص المرحلي يحتاج مرحلتين"}
    return {"ok": True, "stages": st, "progressive": True}


def no_opinion(summary: str, opinion_markers) -> dict:
    """٢٤٧٣: الملخص دون إضافة رأي."""
    sm = _w(summary)
    if not sm:
        return {"ok": False, "reason": "الفحص يحتاج ملخصًا"}
    mk = _list(opinion_markers)
    if not mk:
        return {"ok": False, "reason": "الفحص يحتاج علامات الرأي"}
    hits = [m for m in mk if m in sm]
    return {"ok": True, "opinion_marks": hits, "neutral": not hits}

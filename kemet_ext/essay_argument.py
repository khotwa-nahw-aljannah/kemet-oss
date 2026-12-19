"""حجاج المقال: بناء الفقرة من نواة، التوسع المنضبط، الفكرة المحورية الغائبة، الرأي المعلل، مخطط السبب
والنتيجة، فقرة الحلول، ترتيب الفقرة الحجاجية، الفكرة بلا سند، الربط بين الدليل والنتيجة، اتساق
المصطلحات، فك تشابك الجمل الطويلة، وكشف الفقرات المتعارضة.

بنود دفعة ١٨ chatgpt (high): ٢٤٠٣–٢٤٥١.
"""
from __future__ import annotations

import re

EXPANSION_KINDS = ("تفسير", "مثال", "نتيجة", "شاهد")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def paragraph_from_nucleus(nucleus: str, additions=None) -> dict:
    """٢٤٠٣: فكرة أساسية واحدة، ثم تفسير ومثال أو شاهد ونتيجة تخدمها."""
    n = _w(nucleus)
    if not n:
        return {"ok": False, "reason": "البناء يحتاج فكرة أساسية"}
    adds = _list(additions)
    kinds = []
    for a in adds:
        for k in EXPANSION_KINDS:
            if k in a:
                kinds.append(k)
                break
    return {"ok": True, "nucleus": n, "additions": adds, "kinds": kinds,
            "nucleus_rules": True}


def controlled_expansion(base_idea: str, added_sentences) -> dict:
    """٢٤٠٤: التوسع بتفسير أو تطبيق أو نتيجة، ورفض ما يكرر الفكرة."""
    b = _w(base_idea)
    if not b:
        return {"ok": False, "reason": "المدرب يحتاج فكرة قصيرة"}
    adds = _list(added_sentences)
    if not adds:
        return {"ok": False, "reason": "المدرب يحتاج جملًا مضافة"}
    bw = {w for w in re.split(r"\s+", b) if len(w) > 3}
    repeated, accepted = [], []
    for a in adds:
        aw = {w for w in re.split(r"\s+", a) if len(w) > 3}
        if bw and len(aw & bw) / len(bw) >= 0.8:
            repeated.append(a)
        else:
            accepted.append(a)
    return {"ok": True, "base": b, "accepted": accepted, "repeated": repeated,
            "adds_meaning_only": True}


def missing_pivot(title: str, draft: str) -> dict:
    """٢٤٠٥: السؤال المركزي الذي يطرحه العنوان، وهل المسودة تجيب عنه."""
    t, d = _w(title), _w(draft)
    if not t or not d:
        return {"ok": False, "reason": "الفحص يحتاج عنوانًا ومسودة"}
    words = [w for w in re.split(r"\s+", t) if len(w) > 2]
    answered = [w for w in words if w in d]
    return {"ok": True, "central_question": f"ما موقفك من {t}؟",
            "answered_words": answered, "answered": bool(answered),
            "needs_direct_treatment": not answered}


def justified_opinion(opinion: str, reasons) -> dict:
    """٢٤٠٧: الرأي ثم سببان، وفحص ارتباط كل سبب بالرأي."""
    o = _w(opinion)
    if not o:
        return {"ok": False, "reason": "المساعد يحتاج جملة الرأي"}
    rs = _list(reasons)
    if len(rs) < 2:
        return {"ok": False, "reason": "الرأي المعلل يحتاج سببين"}
    ow = {w for w in re.split(r"\s+", o) if len(w) > 3}
    markers = ("لأن", "بسبب", "حيث", "إذ", "ذلك أن")
    linked, unlinked = [], []
    for r in rs:
        rw = {w for w in re.split(r"\s+", r) if len(w) > 3}
        if (ow & rw) or any(m in r for m in markers):
            linked.append(r)
        else:
            unlinked.append(r)
    return {"ok": True, "opinion": o, "reasons": rs, "linked": linked,
            "unlinked": unlinked}


def cause_effect_plan(phenomenon: str, causes, effects) -> dict:
    """٢٤١١: الأسباب المباشرة وغير المباشرة والنتائج في تسلسل."""
    p = _w(phenomenon)
    cs = _list(causes)
    es = _list(effects)
    if not p:
        return {"ok": False, "reason": "المخطط يحتاج ظاهرة"}
    if not cs or not es:
        return {"ok": False, "reason": "المخطط يحتاج أسبابًا ونتائج"}
    return {"ok": True, "phenomenon": p, "causes": cs, "effects": es,
            "direct_and_indirect": True, "sequence": cs + es}


def solutions_paragraph(problem: str, solutions) -> dict:
    """٢٤١٥: فقرة الحلول مبنية على المشكلة نفسها."""
    pr = _w(problem)
    sols = _list(solutions)
    if not pr or not sols:
        return {"ok": False, "reason": "الفقرة تحتاج مشكلة وحلولًا"}
    return {"ok": True, "problem": pr, "solutions": sols,
            "match_each_to_problem": True}


def argumentative_order(claims, conclusion: str = "") -> dict:
    """٢٤٣٨: ترتيب الفقرة الحجاجية من الأضعف إلى الأقوى ثم النتيجة."""
    cs = _list(claims)
    if len(cs) < 2:
        return {"ok": False, "reason": "الفقرة الحجاجية تحتاج حجتين"}
    return {"ok": True, "claims": cs, "conclusion": _w(conclusion) or None,
            "strongest_last": True}


def claim_without_support(claim: str, supports=None) -> dict:
    """٢٤٤٠: الفكرة بلا سند."""
    c = _w(claim)
    if not c:
        return {"ok": False, "reason": "الفحص يحتاج فكرة"}
    sp = _list(supports)
    return {"ok": True, "claim": c, "supports": sp, "unsupported": not sp,
            "ask_for_evidence": not sp}


def evidence_to_result(evidence: str, result: str, link: str = "") -> dict:
    """٢٤٤٢: الربط بين الدليل والنتيجة."""
    e, r = _w(evidence), _w(result)
    if not e or not r:
        return {"ok": False, "reason": "الربط يحتاج دليلًا ونتيجة"}
    return {"ok": True, "evidence": e, "result": r, "link": _w(link) or None,
            "ask_link": not bool(_w(link))}


def terminology_consistency(terms) -> dict:
    """٢٤٤٤: اتساق المصطلحات داخل المقال."""
    ts = [_w(t) for t in (terms or []) if _w(t)]
    if not ts:
        return {"ok": False, "reason": "المراجع يحتاج مصطلحات"}
    norm = [re.sub(r"[\u064b-\u0652]", "", t).strip() for t in ts]
    duplicates = sorted({t for t in ts if norm.count(re.sub(r"[\u064b-\u0652]", "", t).strip()) > 1})
    return {"ok": True, "terms": ts, "repeated_forms": duplicates,
            "consistent": not duplicates}


def untangle_long_sentence(sentence: str, clauses) -> dict:
    """٢٤٤٩: تفكيك الجملة الطويلة إلى جمل أقصر."""
    s = _w(sentence)
    if not s:
        return {"ok": False, "reason": "المساعد يحتاج جملة"}
    cs = _list(clauses)
    if len(cs) < 2:
        return {"ok": False, "reason": "التفكيك يحتاج جزأين على الأقل"}
    return {"ok": True, "sentence": s, "clauses": cs, "words": len(s.split()),
            "split_ready": True}


def contradictory_paragraphs(first: str, second: str, polarity=None) -> dict:
    """٢٤٥١: فقرتان تتعارضان في الموقف."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "reason": "الكشف يحتاج فقرتين"}
    neg = ("لا", "ليس", "غير", "لم")
    pol = [_w(p) for p in (polarity or []) if _w(p)]
    if len(pol) == 2:
        return {"ok": True, "paragraphs": [a, b], "stances": pol,
                "contradicts": pol[0] != pol[1]}
    na = sum(1 for w in neg if re.search(rf"(?<![\u0621-\u064a]){w}(?![\u0621-\u064a])", a))
    nb = sum(1 for w in neg if re.search(rf"(?<![\u0621-\u064a]){w}(?![\u0621-\u064a])", b))
    return {"ok": True, "paragraphs": [a, b], "negations": [na, nb],
            "contradicts": (na > 0) != (nb > 0), "ask_student_stance": True}

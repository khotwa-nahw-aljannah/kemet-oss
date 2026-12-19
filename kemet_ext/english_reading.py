"""فهم القطعة: صيغة السؤال، مكان الدليل، الاستنتاج من النص، مرجع الضمير، السبب والنتيجة، تخمين معنى
الكلمة من السياق، الإجابة غير المدعومة، نطاق الإجابة، الجملة المعاد صياغتها، وإجابة الاختيار من متعدد.

بنود دفعة ١٧ chatgpt (high): ٢٣١٥–٢٣٣٣.
"""
from __future__ import annotations

import re

QUESTION_KINDS = ("سبب", "نتيجة", "استنتاج", "مرجع", "تفصيل")

ANSWER_SUPPORT = ("مدعومة", "جزئية", "غير مدعومة")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def question_kind(question: str, kind: str = "") -> dict:
    """٢٣١٥: تصنيف صيغة السؤال وشرح المطلوب قبل الإجابة."""
    q = _w(question)
    if not q:
        return {"ok": False, "reason": "التصنيف يحتاج سؤالًا"}
    k = _w(kind)
    if k and k not in QUESTION_KINDS:
        return {"ok": False, "reason": "صيغة غير معروفة", "known": list(QUESTION_KINDS)}
    return {"ok": True, "question": q, "kind": k or None, "explain_before_answer": True}


def evidence_place(answer: str, supporting_sentence: str = "") -> dict:
    """٢٣١٦: العبارة الداعمة داخل القطعة مطلوبة مع الإجابة."""
    a = _w(answer)
    if not a:
        return {"ok": False, "reason": "التحقق يحتاج إجابة"}
    s = _w(supporting_sentence)
    return {"ok": True, "answer": a, "supporting": s or None,
            "evidence_required": True, "has_evidence": bool(s)}


def inference_check(statement: str, kind: str = "", evidence: str = "") -> dict:
    """٢٣١٧: صريحة أم مستنتجة، مع بيان الدليل."""
    st = _w(statement)
    if not st:
        return {"ok": False, "reason": "التصنيف يحتاج عبارة"}
    if kind not in ("صريحة", "مستنتجة"):
        return {"ok": False, "reason": "التصنيف يجب أن يكون صريحة أو مستنتجة"}
    return {"ok": True, "statement": st, "kind": kind,
            "evidence": _w(evidence) or None, "needs_evidence": True}


def pronoun_reference(pronoun: str, reference: str = "", sentence: str = "") -> dict:
    """٢٣٢١: تعيين مرجع الضمير مع الاستشهاد بالجملة."""
    p = _w(pronoun)
    if not p:
        return {"ok": False, "reason": "التدريب يحتاج ضميرًا"}
    return {"ok": True, "pronoun": p, "reference": _w(reference) or None,
            "sentence": _w(sentence) or None, "cite_sentence": True}


def cause_effect(first: str, second: str, relation: str = "", signal: str = "") -> dict:
    """٢٣٢٤: العلاقة الفعلية بين عبارتين وإشارة النص."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "reason": "التحليل يحتاج عبارتين"}
    rel = _w(relation)
    if rel and rel not in ("سبب", "نتيجة", "لا علاقة"):
        return {"ok": False, "reason": "علاقة غير معروفة"}
    return {"ok": True, "statements": [a, b], "relation": rel or None,
            "signal": _w(signal) or None, "cite_signal": True}


def guess_from_context(word: str, surrounding) -> dict:
    """٢٣٢٥: كلمة غير مألوفة والجمل المحيطة، والتوقع قبل الكشف."""
    w = _w(word)
    if not w:
        return {"ok": False, "reason": "التخمين يحتاج كلمة"}
    ctx = [_w(c) for c in (surrounding or []) if _w(c)]
    if not ctx:
        return {"ok": False, "reason": "التخمين يحتاج جملًا محيطة"}
    return {"ok": True, "word": w, "context": ctx, "guess_before_reveal": True}


def unsupported_answer(answer: str, passage_facts) -> dict:
    """٢٣٢٦: مدعومة أم جزئية أم غير مدعومة، مع السبب."""
    a = _w(answer)
    if not a:
        return {"ok": False, "reason": "المراجعة تحتاج إجابة"}
    facts = [_w(f) for f in (passage_facts or []) if _w(f)]
    if not facts:
        return {"ok": False, "reason": "المراجعة تحتاج معلومات القطعة"}
    hits = [f for f in facts if f in a]
    verdict = ANSWER_SUPPORT[0] if len(hits) == len(facts) else (
        ANSWER_SUPPORT[1] if hits else ANSWER_SUPPORT[2])
    return {"ok": True, "answer": a, "matched": hits, "verdict": verdict,
            "give_reason": True}


def answer_scope(question: str, answer: str, scope_terms) -> dict:
    """٢٣٢٩: حدود المطلوب، والمعلومات الزائدة أو الناقصة."""
    q, a = _w(question), _w(answer)
    if not q or not a:
        return {"ok": False, "reason": "المراجعة تحتاج سؤالًا وإجابة"}
    terms = [_w(t) for t in (scope_terms or []) if _w(t)]
    if not terms:
        return {"ok": False, "reason": "المراجعة تحتاج حدود المطلوب"}
    missing = [t for t in terms if t not in a]
    extra = a if not missing and len(a.split()) > 4 * len(terms) else None
    return {"ok": True, "missing": missing, "extra": extra,
            "within_scope": not missing and extra is None}


def paraphrase_choice(original: str, options, keeps_meaning: int = -1) -> dict:
    """٢٣٣١: أي صياغة تحتفظ بالمعنى دون زيادة."""
    o = _w(original)
    if not o:
        return {"ok": False, "reason": "الاختبار يحتاج عبارة أصلية"}
    opts = [_w(x) for x in (options or []) if _w(x)]
    if len(opts) < 2:
        return {"ok": False, "reason": "الاختبار يحتاج بديلين على الأقل"}
    try:
        idx = int(keeps_meaning)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "مؤشر الإجابة غير صالح"}
    if idx != -1 and not (0 <= idx < len(opts)):
        return {"ok": False, "reason": "مؤشر الإجابة خارج البدائل"}
    return {"ok": True, "original": o, "options": opts,
            "answer_index": idx if idx != -1 else None, "no_addition": True}


def mcq_review(question: str, choices, correct: int = -1, distractor: int = -1) -> dict:
    """٢٣٣٣: مقارنة البديل بالنص وتفسير استبعاد أقرب مشتت."""
    q = _w(question)
    if not q:
        return {"ok": False, "reason": "المراجعة تحتاج سؤالًا"}
    ch = [_w(c) for c in (choices or []) if _w(c)]
    if len(ch) < 2:
        return {"ok": False, "reason": "المراجعة تحتاج بديلين على الأقل"}
    try:
        c, d = int(correct), int(distractor)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "مؤشر غير صالح"}
    for i in (c, d):
        if i != -1 and not (0 <= i < len(ch)):
            return {"ok": False, "reason": "مؤشر خارج البدائل"}
    return {"ok": True, "question": q, "choices": ch,
            "correct": ch[c] if c != -1 else None,
            "closest_distractor": ch[d] if d != -1 else None,
            "explain_exclusion": True}

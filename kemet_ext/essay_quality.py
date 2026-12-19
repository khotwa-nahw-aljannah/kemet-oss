"""جودة إجابة التعبير عند المصحح: معايير التصحيح، النسخة الامتحانية والأدبية، الإجابة المباشرة، كثافة
المعنى، اكتمال العناصر، دقة التعبير، وضوح الموقف، الكلام بلا درجة، استقرار المستوى، ملاءمة المصحح،
موضوعات أزهرية، التعبير عن القيم، قضايا معاصرة، اختيار الشاهد، الحقيقة والرأي، سلامة التعميم، تحويل
السؤال إلى إجابة، زاوية السؤال الخفية، محاكاة قرار التصحيح، مقارنة مسودتين، إعادة كتابة فقرة ضعيفة،
تصحيح دون إعادة كتابة، اتساق النسخة النهائية، محاكاة موضوع كامل، وتقرير الجاهزية.

بنود دفعة ١٨ chatgpt (high): ٢٥٠٠–٢٥٤٤.
"""
from __future__ import annotations

import re

CRITERIA = ("الفكرة", "التنظيم", "الأسلوب", "السلامة اللغوية")

STANCES = ("مؤيد", "معارض", "متوازن")

TOPIC_KINDS = ("أزهرية موضوعية", "قيم إسلامية", "قضايا معاصرة")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def _num(value, label: str, lo: float = 0.0, hi: float = 10.0) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} غير صالح")
    if not lo <= v <= hi:
        raise ValueError(f"{label} خارج المدى")
    return v


def examiner_criteria(scores) -> dict:
    """٢٥٠٠: الاستجابة لمعايير المصحح الأربعة."""
    if not isinstance(scores, dict) or not scores:
        return {"ok": False, "reason": "المقياس يحتاج درجات المعايير"}
    got = {}
    for k, v in scores.items():
        if k not in CRITERIA:
            return {"ok": False, "reason": "معيار غير معروف", "known": list(CRITERIA)}
        try:
            got[k] = _num(v, k)
        except ValueError as exc:
            return {"ok": False, "reason": str(exc)}
    missing = [c for c in CRITERIA if c not in got]
    avg = round(sum(got.values()) / len(got), 2)
    return {"ok": True, "scores": got, "missing": missing, "average": avg,
            "all_covered": not missing}


def exam_vs_literary(exam_version: str, literary_version: str) -> dict:
    """٢٥٠١: النسخة الامتحانية والنسخة الأدبية لنفس الفكرة."""
    a, b = _w(exam_version), _w(literary_version)
    if not a or not b:
        return {"ok": False, "reason": "المقارنة تحتاج نسختين"}
    if a == b:
        return {"ok": False, "reason": "النسختان متطابقتان"}
    return {"ok": True, "exam": a, "literary": b,
            "exam_len": len(a.split()), "literary_len": len(b.split()),
            "explain_difference": True}


def direct_answer(answer: str, task_verb: str = "") -> dict:
    """٢٥٠٢: هل الإجابة ترد على المطلوب مباشرة."""
    a = _w(answer)
    if not a:
        return {"ok": False, "reason": "المراجع يحتاج إجابة"}
    v = _w(task_verb)
    direct = None
    if v:
        direct = v in a
    return {"ok": True, "answer": a, "task_verb": v or None, "direct": direct,
            "ask_for_direct": direct is not True}


def meaning_density(paragraph: str, filler_marks) -> dict:
    """٢٥٠٣: كثافة المعنى مقابل الحشو."""
    p = _w(paragraph)
    if not p:
        return {"ok": False, "reason": "المقياس يحتاج نصًا"}
    marks = _list(filler_marks)
    if not marks:
        return {"ok": False, "reason": "المقياس يحتاج علامات الحشو"}
    words = p.split()
    hits = sum(p.count(m) for m in marks)
    density = round(max(0.0, 1 - hits / max(1, len(words))), 2)
    return {"ok": True, "words": len(words), "filler_hits": hits,
            "density": density, "dense": density >= 0.8}


def elements_completeness(essay: str, elements) -> dict:
    """٢٥٠٤: اكتمال عناصر الموضوع المطلوبة."""
    e = _w(essay)
    els = _list(elements)
    if not e or not els:
        return {"ok": False, "reason": "المراجع يحتاج نصًا وعناصر"}
    missing = [x for x in els if x not in e]
    return {"ok": True, "missing": missing, "complete": not missing}


def idea_precision(idea: str, vague_terms) -> dict:
    """٢٥٠٦: دقة التعبير عن الفكرة وخلوها من العموميات."""
    i = _w(idea)
    if not i:
        return {"ok": False, "reason": "المقياس يحتاج فكرة"}
    vague = [t for t in _list(vague_terms) if t in i]
    return {"ok": True, "idea": i, "vague": vague, "precise": not vague}


def stance_clarity(essay: str, stance: str = "") -> dict:
    """٢٥٠٨: وضوح الموقف النهائي في المقال."""
    e = _w(essay)
    if not e:
        return {"ok": False, "reason": "المراجع يحتاج مقالًا"}
    s = _w(stance)
    if s and s not in STANCES:
        return {"ok": False, "reason": "موقف غير معروف", "known": list(STANCES)}
    return {"ok": True, "stance": s or None, "clear": bool(s),
            "ask_stance": not bool(s)}


def no_credit_talk(essay: str, filler_sentences) -> dict:
    """٢٥٠٩: الكلام الذي لا يضيف درجة."""
    e = _w(essay)
    if not e:
        return {"ok": False, "reason": "المراجع يحتاج نصًا"}
    fs = _list(filler_sentences)
    if not fs:
        return {"ok": False, "reason": "المراجع يحتاج جمل الحشو المعروفة"}
    hits = [f for f in fs if f in e]
    return {"ok": True, "no_credit": hits, "clean": not hits}


def level_stability(paragraph_scores) -> dict:
    """٢٥١١: استقرار مستوى المقال بين الفقرات."""
    try:
        sc = [float(x) for x in (paragraph_scores or [])]
    except (TypeError, ValueError):
        return {"ok": False, "reason": "درجات غير صالحة"}
    if len(sc) < 2:
        return {"ok": False, "reason": "المقياس يحتاج فقرتين"}
    if any(not 0 <= x <= 10 for x in sc):
        return {"ok": False, "reason": "درجة خارج المدى"}
    spread = round(max(sc) - min(sc), 2)
    return {"ok": True, "scores": sc, "spread": spread, "stable": spread <= 2.0}


def examiner_fit(essay: str, register: str = "") -> dict:
    """٢٥١٤: ملاءمة التعبير لمصحح مدرسي."""
    e = _w(essay)
    if not e:
        return {"ok": False, "reason": "المراجع يحتاج نصًا"}
    r = _w(register)
    if r and r not in ("فصيح مدرسي", "عامي", "أدبي"):
        return {"ok": False, "reason": "سجل لغوي غير معروف"}
    return {"ok": True, "register": r or None, "fits_examiner": r in (None, "فصيح مدرسي"),
            "explain": True}


def topic_kind(kind: str, topic: str = "") -> dict:
    """٢٥١٥ و٢٥١٧ و٢٥١٨: موضوعات أزهرية موضوعية، والقيم الإسلامية، والقضايا المعاصرة."""
    k = _w(kind)
    if k not in TOPIC_KINDS:
        return {"ok": False, "reason": "نوع موضوع غير معروف", "known": list(TOPIC_KINDS)}
    t = _w(topic)
    if not t:
        return {"ok": False, "reason": "المدرب يحتاج موضوعًا"}
    return {"ok": True, "kind": k, "topic": t, "no_fabricated_nass": True,
            "keep_level": "الثانوية الأزهرية"}


def evidence_selection(claim: str, evidence) -> dict:
    """٢٥٢٥: اختيار الشاهد المناسب للمقال."""
    c = _w(claim)
    if not c:
        return {"ok": False, "reason": "المساعد يحتاج دعوى"}
    ev = _list(evidence)
    if not ev:
        return {"ok": False, "reason": "المساعد يحتاج شواهد للاختيار"}
    cw = {w for w in re.split(r"\s+", c) if len(w) > 3}
    scored = [{"evidence": e, "relevant": bool(cw & {w for w in re.split(r"\s+", e) if len(w) > 3})}
              for e in ev]
    return {"ok": True, "claim": c, "candidates": scored,
            "ask_student_pick": True, "verify_source": True}


def fact_or_opinion(sentences, verdicts) -> dict:
    """٢٥٣٠: التفريق بين الحقيقة والرأي في المقال."""
    ss = _list(sentences)
    vs = _list(verdicts)
    if not ss:
        return {"ok": False, "reason": "المراجع يحتاج جملًا"}
    if len(vs) != len(ss):
        return {"ok": False, "reason": "كل جملة تحتاج حكمًا", "sentences": len(ss),
                "verdicts": len(vs)}
    bad = [v for v in vs if v not in ("حقيقة", "رأي")]
    if bad:
        return {"ok": False, "reason": "حكم غير معروف", "unknown": bad}
    return {"ok": True, "pairs": list(zip(ss, vs)),
            "opinions": [s for s, v in zip(ss, vs) if v == "رأي"]}


def generalisation_safety(essay: str, absolute_terms) -> dict:
    """٢٥٣٢: سلامة التعميمات في المقال."""
    e = _w(essay)
    if not e:
        return {"ok": False, "reason": "المراجع يحتاج نصًا"}
    terms = _list(absolute_terms)
    if not terms:
        return {"ok": False, "reason": "المراجع يحتاج ألفاظ التعميم"}
    hits = [t for t in terms if t in e]
    return {"ok": True, "absolute_terms": hits, "safe": not hits}


def question_to_answer(question: str, answer: str) -> dict:
    """٢٥٣٣: تحويل السؤال إلى إجابة مقالية."""
    q, a = _w(question), _w(answer)
    if not q or not a:
        return {"ok": False, "reason": "التحويل يحتاج سؤالًا وإجابة"}
    return {"ok": True, "question": q, "answer": a,
            "answer_in_paragraphs": True, "no_restating_question": q not in a}


def hidden_angle(question: str, angles) -> dict:
    """٢٥٣٤: زاوية السؤال الخفية التي لم تُذكر صريحًا."""
    q = _w(question)
    if not q:
        return {"ok": False, "reason": "المساعد يحتاج سؤالًا"}
    ax = _list(angles)
    if not ax:
        return {"ok": False, "reason": "المساعد يحتاج زوايا محتملة"}
    explicit = [a for a in ax if a in q]
    return {"ok": True, "explicit": explicit,
            "hidden": [a for a in ax if a not in explicit],
            "ask_student": True}


def grading_decision(essay: str, criteria_scores) -> dict:
    """٢٥٣٥: محاكاة قرار التصحيح المدرسي بمعيار معلن."""
    e = _w(essay)
    if not e:
        return {"ok": False, "reason": "المحاكي يحتاج مقالًا"}
    res = examiner_criteria(criteria_scores)
    if not res["ok"]:
        return res
    avg = res["average"]
    decision = "ناجح" if avg >= 5 else "يحتاج إعادة"
    return {"ok": True, "average": avg, "decision": decision,
            "declared_standard": True, "official_grade": False}


def compare_drafts(first: str, second: str) -> dict:
    """٢٥٣٦: مقارنة مسودتين لنفس الموضوع."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "reason": "المقارنة تحتاج مسودتين"}
    wa = {w for w in re.split(r"\s+", a) if len(w) > 3}
    wb = {w for w in re.split(r"\s+", b) if len(w) > 3}
    return {"ok": True, "first_words": len(a.split()), "second_words": len(b.split()),
            "shared": sorted(wa & wb)[:10],
            "changed_ratio": round(1 - len(wa & wb) / max(1, len(wa | wb)), 2)}


def rewrite_weak_paragraph(paragraph: str, problems) -> dict:
    """٢٥٣٧: إعادة كتابة فقرة ضعيفة بعد تسمية مشكلاتها."""
    p = _w(paragraph)
    if not p:
        return {"ok": False, "reason": "المدرب يحتاج فقرة"}
    ps = _list(problems)
    if not ps:
        return {"ok": False, "reason": "المدرب يحتاج مشكلات الفقرة"}
    return {"ok": True, "paragraph": p, "problems": ps,
            "student_rewrites": True, "keep_idea": True}


def correct_without_rewriting(essay: str, notes) -> dict:
    """٢٥٤٠: تصحيح التعبير بتعليقات دون إعادة كتابة النص."""
    e = _w(essay)
    if not e:
        return {"ok": False, "reason": "المصحح يحتاج نصًا"}
    ns = _list(notes)
    if not ns:
        return {"ok": False, "reason": "المصحح يحتاج ملاحظات"}
    return {"ok": True, "notes": ns, "rewritten": False,
            "student_keeps_voice": True}


def final_consistency(version: str, earlier_claims) -> dict:
    """٢٥٤١: اتساق النسخة النهائية مع ما ورد فيها من قبل."""
    v = _w(version)
    if not v:
        return {"ok": False, "reason": "المراجع يحتاج النسخة النهائية"}
    cl = _list(earlier_claims)
    if not cl:
        return {"ok": False, "reason": "المراجع يحتاج دعاوى سابقة"}
    missing = [c for c in cl if c not in v]
    return {"ok": True, "missing": missing, "consistent": not missing}


def full_essay_simulation(title: str, stages) -> dict:
    """٢٥٤٢: محاكاة كتابة موضوع كامل على مراحل."""
    t = _w(title)
    st = _list(stages)
    if not t:
        return {"ok": False, "reason": "المحاكي يحتاج عنوانًا"}
    if len(st) < 2:
        return {"ok": False, "reason": "المحاكي يحتاج مرحلتين على الأقل"}
    return {"ok": True, "title": t, "stages": st, "student_writes": True}


def readiness_report(title: str, checks) -> dict:
    """٢٥٤٤: تقرير جاهزية موضوع التعبير."""
    t = _w(title)
    if not t:
        return {"ok": False, "reason": "التقرير يحتاج عنوانًا"}
    if not isinstance(checks, dict) or not checks:
        return {"ok": False, "reason": "التقرير يحتاج فحوصًا"}
    failed = [k for k, v in checks.items() if not v]
    return {"ok": True, "title": t, "checks": checks, "failed": failed,
            "ready": not failed}

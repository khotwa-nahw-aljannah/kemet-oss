"""الساعة الأخيرة والفواصل القصيرة (gemini batch 08 medium): خريطة مفاهيم نصية، نقاط الخداع، قواعد
الإعراب الحاسمة، خطة إغلاق المراجعة، صياغة الإجابات النموذجية، التذكر بالعناوين، شروط القواعد، بطاقة أدوات
الحل، تصحيح سريع لثلاث إجابات، بطاقة دقيقتين، إملاء سريع، مقارنة حكمين، اختبار قانون، سؤال علل، مثال
تطبيقي، سؤال للمدرس، استخراج حكم، تنبيه نهاية الفاصل، إعادة صياغة جملة، تأجيل التفصيلات، صح وخطأ، وتحقق
قبل الواجب.

بنود: ٨١٩، ٨٢٢، ٨٢٣، ٨٢٦، ٨٢٧، ٨٢٩، ٨٣٠، ٨٣٣، ٨٣٤، ٨٤٢، ٨٤٣، ٨٤٥، ٨٤٦، ٨٤٩، ٨٥٠، ٨٥١، ٨٥٤،
٨٥٥، ٨٥٧، ٨٥٨، ٨٥٩، ٨٦١.
"""
from __future__ import annotations

import re


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def _int(value, label: str, minimum: int = 0) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} غير صالح")
    if n < minimum:
        raise ValueError(f"{label} غير صالح")
    return n


def concept_map(chapter: str, nodes) -> dict:
    """٨١٩: عناوين رئيسية وروابط بين الفكرة والحكم أو القانون."""
    c = _w(chapter)
    if not c:
        return {"ok": False, "reason": "الخريطة تحتاج بابًا"}
    rows = []
    for n in nodes or []:
        if isinstance(n, dict):
            idea = _w(n.get("idea"))
            link = _w(n.get("link"))
        else:
            idea, link = _w(n), ""
        if idea:
            rows.append({"idea": idea, "link": link or None})
    if not rows:
        return {"ok": False, "reason": "الخريطة تحتاج عناوين"}
    return {"ok": True, "chapter": c, "nodes": rows,
            "read_once_before_quiz": True, "plain_text_map": True}


def trap_points(points) -> dict:
    """٨٢٢: حيل الأسئلة والاستثناءات الشائعة في الدرس."""
    ps = _list(points)
    if not ps:
        return {"ok": False, "reason": "التنبيه يحتاج نقاطًا"}
    return {"ok": True, "traps": ps, "check_each_question": True}


def grammar_core(cases) -> dict:
    """٨٢٣: أكثر الحالات الإعرابية والضبط ورودًا، بقاعدة ومثال واحد لكل حالة."""
    rows = []
    for c in cases or []:
        if not isinstance(c, dict):
            continue
        case = _w(c.get("case"))
        example = _w(c.get("example"))
        if case:
            rows.append({"case": case, "example": example or None})
    if not rows:
        return {"ok": False, "reason": "المراجعة تحتاج حالات"}
    missing = [r["case"] for r in rows if not r["example"]]
    return {"ok": True, "cases": rows, "missing_example": missing,
            "one_example_each": True, "skip_rare": True}


def closing_plan(minutes_before_exam: int = 10, steps=None) -> dict:
    """٨٢٦: خطة إغلاق المراجعة قبل اللجنة والتنفس بهدوء."""
    try:
        m = _int(minutes_before_exam, "الدقائق قبل الامتحان")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    ss = _list(steps) or ["أغلق المذكرات", "راجع بطاقة الأدوات", "تنفس بهدوء"]
    return {"ok": True, "minutes_before": m, "steps": ss,
            "close_on_time": True, "calm_breathing": True}


def model_answers(questions) -> dict:
    """٨٢٧: صياغة نموذجية مختصرة لأسئلة مقالية متوقعة."""
    qs = _list(questions)
    if not qs:
        return {"ok": False, "reason": "المراجعة تحتاج أسئلة"}
    return {"ok": True, "questions": qs, "short_model_wording": True,
            "show_idea_and_evidence_order": True}


def recall_by_titles(titles) -> dict:
    """٨٢٩: عناوين الدرس فقط للتذكر ثم تصحيح النواقص."""
    ts = _list(titles)
    if not ts:
        return {"ok": False, "reason": "الاختبار يحتاج عناوين"}
    return {"ok": True, "titles": ts, "no_details": True,
            "then_quick_correction": True}


def conditions_list(conditions) -> dict:
    """٨٣٠: حصر شروط القواعد أو الأحكام في نقاط قصيرة كقائمة تحقق."""
    cs = _list(conditions)
    if not cs:
        return {"ok": False, "reason": "الحصر يحتاج شروطًا"}
    return {"ok": True, "conditions": cs, "checklist": True,
            "read_before_exam": True}


def tools_card(points) -> dict:
    """٨٣٣: أربع نقاط يجب التحقق منها في كل إجابة."""
    ps = _list(points)
    if len(ps) != 4:
        return {"ok": False, "reason": "البطاقة تحتاج أربع نقاط", "count": len(ps)}
    return {"ok": True, "points": ps, "keep_in_mind": True}


def quick_correction(questions, answers) -> dict:
    """٨٣٤: ثلاثة أسئلة قصيرة وتصحيح فوري يوضح ما ينقص للإجابة الكاملة."""
    qs = _list(questions)
    ans = _list(answers)
    if len(qs) != 3:
        return {"ok": False, "reason": "الاختبار يحتاج ثلاثة أسئلة", "count": len(qs)}
    if len(ans) != 3:
        return {"ok": False, "reason": "كل سؤال يحتاج إجابة", "answers": len(ans)}
    return {"ok": True, "questions": qs, "answers": ans,
            "instant_feedback": True, "show_missing_for_full_mark": True}


def two_minute_card(concept: str, example: str = "") -> dict:
    """٨٤٢: تعريف أو قاعدة واحدة مع مثال قصير في دقيقتين."""
    c = _w(concept)
    if not c:
        return {"ok": False, "reason": "البطاقة تحتاج تعريفًا أو قاعدة"}
    return {"ok": True, "concept": c, "example": _w(example) or None,
            "minutes": 2, "self_test_without_looking": True}


def quick_dictation(words) -> dict:
    """٨٤٣: ثلاث كلمات أو جملة لاختبار الإعراب أو الضبط أو الإملاء."""
    ws = _list(words)
    if len(ws) != 3:
        return {"ok": False, "reason": "الإملاء يحتاج ثلاثة بنود", "count": len(ws)}
    return {"ok": True, "items": ws, "instant_short_correction": True,
            "targets": ["الإعراب", "الضبط", "الإملاء"]}


def fast_compare(first: str, second: str, points) -> dict:
    """٨٤٥: مقارنة خاطفة في ثلاث نقاط بين حكمين محددين."""
    a, b = _w(first), _w(second)
    ps = _list(points)
    if not a or not b:
        return {"ok": False, "reason": "المقارنة تحتاج حكمين"}
    if len(ps) != 3:
        return {"ok": False, "reason": "المقارنة تحتاج ثلاث نقاط", "count": len(ps)}
    return {"ok": True, "pair": [a, b], "points": ps,
            "fix_main_difference": True, "within_break": True}


def law_check(statement: str, correct: bool = None, note: str = "") -> dict:
    """٨٤٦: كتابة القانون أو الخطوة من الذاكرة للتحقق الفوري."""
    s = _w(statement)
    if not s:
        return {"ok": False, "reason": "التحقق يحتاج القانون أو الخطوة"}
    return {"ok": True, "statement": s, "correct": correct,
            "note": _w(note) or None, "instant": True}


def why_question(question: str, hint: str = "", answer: str = "") -> dict:
    """٨٤٩: سؤال علل واحد مع تلميح بسيط، والتعليل في سطرين."""
    q = _w(question)
    if not q:
        return {"ok": False, "reason": "البطاقة تحتاج سؤال علل"}
    a = _w(answer)
    return {"ok": True, "question": q, "hint": _w(hint) or None,
            "answer": a or None, "lines": 2, "compare_with_accepted_reason": True}


def worked_example(example: str, steps) -> dict:
    """٨٥٠: مثال تطبيقي محلول خطوة بخطوة من المعطيات إلى النتيجة."""
    e = _w(example)
    ss = _list(steps)
    if not e or len(ss) < 2:
        return {"ok": False, "reason": "المثال يحتاج نصًا وخطوتين على الأقل"}
    return {"ok": True, "example": e, "steps": ss, "from_givens_to_result": True}


def teacher_question(confusing: str, formatted: str = "") -> dict:
    """٨٥١: صياغة الفكرة الملتبسة كسؤال واضح ومحدد للمدرس."""
    c = _w(confusing)
    if not c:
        return {"ok": False, "reason": "الصياغة تحتاج الفكرة الملتبسة"}
    f = _w(formatted)
    return {"ok": True, "raw": c, "formatted": f or None,
            "specific": True, "keep_for_class": True}


def extract_ruling(text: str, question: str = "", answer: str = "") -> dict:
    """٨٥٤: نص قصير وسؤال محدد حول الحكم، والإجابة في سطرين بتقييم سريع."""
    t = _w(text)
    q = _w(question)
    if not t or not q:
        return {"ok": False, "reason": "التدريب يحتاج نصًا وسؤالًا"}
    return {"ok": True, "text": t, "question": q, "answer": _w(answer) or None,
            "lines": 2, "quick_evaluation": True}


def break_reminder(break_minutes: int = 0, lead_minutes: int = 5) -> dict:
    """٨٥٥: تذكير قبل نهاية الفاصل القصير بوقت كافٍ للانتقال."""
    try:
        b = _int(break_minutes, "طول الفاصل", 1)
        l = _int(lead_minutes, "التنبيه المسبق", 1)
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    if l >= b:
        return {"ok": False, "reason": "التنبيه المسبق لا يقل عن الفاصل"}
    return {"ok": True, "break_minutes": b, "remind_before": l,
            "leave_on_time": True}


def simplify_sentence(sentence: str, parts) -> dict:
    """٨٥٧: تقسيم الجملة المعقدة إلى أجزاء واضحة وتوضيح معناها."""
    s = _w(sentence)
    ps = _list(parts)
    if not s:
        return {"ok": False, "reason": "التبسيط يحتاج جملة"}
    if len(ps) < 2:
        return {"ok": False, "reason": "التبسيط يحتاج جزأين على الأقل"}
    return {"ok": True, "sentence": s, "parts": ps, "explain_relations": True}


def defer_details(main_idea: str, deferred=None) -> dict:
    """٨٥٨: حصر الرد في الفكرة الأساسية وتأجيل التفصيلات لوقت أطول."""
    m = _w(main_idea)
    if not m:
        return {"ok": False, "reason": "التأجيل يحتاج الفكرة الأساسية"}
    ds = _list(deferred)
    return {"ok": True, "core": m, "deferred": ds,
            "core_only": True, "later_session": True}


def true_false_set(statements) -> dict:
    """٨٥٩: خمس عبارات صواب وخطأ، والإجابة بكلمة مع تصحيح مختصر."""
    ss = _list(statements)
    if len(ss) != 5:
        return {"ok": False, "reason": "الاختبار يحتاج خمس عبارات", "count": len(ss)}
    return {"ok": True, "statements": ss, "answer_word": True,
            "short_reason": True}


def understanding_check(rule: str, student_summary: str = "") -> dict:
    """٨٦١: تأكيد سريع في سطرين لصحة الفهم قبل حل الواجب."""
    r = _w(rule)
    if not r:
        return {"ok": False, "reason": "التحقق يحتاج القاعدة"}
    return {"ok": True, "rule": r, "summary": _w(student_summary) or None,
            "lines": 2, "before_homework": True}

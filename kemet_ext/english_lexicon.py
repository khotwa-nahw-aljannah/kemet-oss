"""مفردات الإنجليزية: دفتر الجذور، اختيار الكلمة المناسبة، الكلمة في سياق جديد، تعدد المعاني، التعبيرات
المركبة، حروف الجر، الكلمات المتشابهة كتابة، الكلمة غير الطبيعية، الأفعال المركبة، المعنى دون ترجمة،
الكلمة في ثلاثة أدوار، والاستدعاء بالوصف.

بنود دفعة ١٧ chatgpt (high): ٢٢٤٦–٢٢٦٤.
"""
from __future__ import annotations

import re


def _clean_list(values) -> list:
    out = []
    for v in values or []:
        s = str(v).strip()
        if s and s not in out:
            out.append(s)
    return out


def _word(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def root_family(root: str, derivatives) -> dict:
    """٢٢٤٦: الأصل ومشتقاته مع وظيفة كل كلمة ومثال مستقل."""
    r = _word(root)
    if not r:
        return {"ok": False, "reason": "دفتر الجذور يحتاج جذرًا"}
    words = _clean_list(derivatives)
    if not words:
        return {"ok": False, "reason": "لا مشتقات لهذا الجذر"}
    rows = []
    for w in words:
        rows.append({"word": w, "root": r, "function": None, "example": None})
    return {"ok": True, "root": r, "family": rows, "needs_function_and_example": True}


def choose_between(sentence_a: str, sentence_b: str, options) -> dict:
    """٢٢٤٧: جملتان متشابهتان وخيارات متقاربة، ثم أثر السياق."""
    a, b = _word(sentence_a), _word(sentence_b)
    if not a or not b:
        return {"ok": False, "reason": "المحقّق يحتاج جملتين"}
    opts = _clean_list(options)
    if len(opts) < 2:
        return {"ok": False, "reason": "المحقّق يحتاج خيارين على الأقل"}
    return {"ok": True, "sentences": [a, b], "options": opts,
            "ask_choice_first": True, "explain_context_effect": True}


def word_in_new_context(word: str, new_context: str) -> dict:
    """٢٢٤٩: الكلمة في سياق مختلف، وتفسيرها ثم مقارنة المعنى."""
    w = _word(word)
    if not w:
        return {"ok": False, "reason": "الاختبار يحتاج كلمة"}
    return {"ok": True, "word": w, "context": _word(new_context) or None,
            "ask_interpretation": True, "compare_meanings": True}


def polysemy(word: str, meanings) -> dict:
    """٢٢٥٠: كل معنى في جملة مختلفة، وتحديد المعنى المقصود."""
    w = _word(word)
    if not w:
        return {"ok": False, "reason": "المكتشف يحتاج كلمة"}
    ms = _clean_list(meanings)
    if len(ms) < 2:
        return {"ok": False, "reason": "الكلمة تحتاج معنيين على الأقل"}
    return {"ok": True, "word": w,
            "senses": [{"meaning": m, "sentence": None} for m in ms],
            "ask_intended_sense": True}


def compound_expressions(expressions) -> dict:
    """٢٢٥١: التعبير المركب ومعناه الطبيعي وموقف لاستعماله."""
    exps = _clean_list(expressions)
    if not exps:
        return {"ok": False, "reason": "لا تعبيرات مركبة"}
    return {"ok": True, "expressions": exps, "natural_meaning": True,
            "usage_situation": True}


def preposition_drill(verb: str, correct: str, options) -> dict:
    """٢٢٥٢: الفعل أو الصفة ناقص حرف الجر، والطالب يكمله."""
    v, c = _word(verb), _word(correct)
    if not v or not c:
        return {"ok": False, "reason": "التدريب يحتاج الفعل وحرف الجر الصحيح"}
    opts = _clean_list(options)
    if c not in opts:
        opts = [c] + opts
    return {"ok": True, "verb": v, "missing": "حرف الجر", "options": opts,
            "ask_completion": True}


def similar_spelling(pairs, sentence: str = "", answer: str = "") -> dict:
    """٢٢٥٤: أزواج متقاربة الشكل، واختيار المناسب في جملة سياقها واضح."""
    ps = []
    for p in pairs or []:
        if isinstance(p, (list, tuple)) and len(p) == 2:
            ps.append([_word(p[0]), _word(p[1])])
    if not ps:
        return {"ok": False, "reason": "المصفاة تحتاج أزواجًا"}
    ans = _word(answer)
    if ans and not any(ans in pair for pair in ps):
        return {"ok": False, "reason": "الإجابة ليست من الأزواج"}
    return {"ok": True, "pairs": ps, "sentence": _word(sentence) or None,
            "answer": ans or None, "clear_context_required": True}


def odd_word_out(sentence: str, odd: str, alternative: str = "", formality: str = "") -> dict:
    """٢٢٥٧: الكلمة غير الملائمة، وبديل شائع، والفرق في الرسمية."""
    s, o = _word(sentence), _word(odd)
    if not s or not o:
        return {"ok": False, "reason": "الكاشف يحتاج جملة وكلمة"}
    if o.lower() not in s.lower():
        return {"ok": False, "reason": "الكلمة غير موجودة في الجملة"}
    return {"ok": True, "sentence": s, "odd": o,
            "alternative": _word(alternative) or None,
            "formality": _word(formality) or None,
            "separate_meaning_from_register": True}


def phrasal_verbs(items) -> dict:
    """٢٢٥٨: معنى كل تركيب ومثال وسؤال يختبره."""
    rows = []
    for it in items or []:
        if isinstance(it, dict) and _word(it.get("verb")):
            rows.append({"verb": _word(it["verb"]), "meaning": None,
                         "example": None, "question": None})
        elif isinstance(it, str) and _word(it):
            rows.append({"verb": _word(it), "meaning": None, "example": None, "question": None})
    if not rows:
        return {"ok": False, "reason": "لا أفعال مركبة"}
    return {"ok": True, "items": rows, "ask_test_question": True}


def meaning_without_translation(definition: str, answer: str = "") -> dict:
    """٢٢٦٠: تعريف إنجليزي مبسط، والطالب يختار الكلمة أو يشرحها."""
    d = _word(definition)
    if not d:
        return {"ok": False, "reason": "الاختبار يحتاج تعريفًا"}
    return {"ok": True, "definition": d, "answer": _word(answer) or None,
            "no_translation": True, "accept_explanation": True}


def three_roles(root: str, noun: str = "", verb: str = "", adjective: str = "") -> dict:
    """٢٢٦٢: الاسم والفعل والصفة من جذر واحد، كل صيغة في جملة."""
    r = _word(root)
    if not r:
        return {"ok": False, "reason": "التدريب يحتاج جذرًا"}
    roles = {"noun": _word(noun), "verb": _word(verb), "adjective": _word(adjective)}
    if not any(roles.values()):
        return {"ok": False, "reason": "التدريب يحتاج صيغة واحدة على الأقل"}
    return {"ok": True, "root": r, "roles": roles, "sentence_each": True}


def recall_by_description(description: str, answer: str = "", language: str = "ar") -> dict:
    """٢٢٦٤: وصف دون الكلمة المستهدفة، ثم كتابتها وكشف الإجابة."""
    d = _word(description)
    if not d:
        return {"ok": False, "reason": "الاستدعاء يحتاج وصفًا"}
    if language not in ("ar", "en"):
        return {"ok": False, "reason": "لغة الوصف غير مدعومة"}
    a = _word(answer)
    if a and a.lower() in d.lower():
        return {"ok": False, "reason": "الوصف لا يجوز أن يحتوي الكلمة المستهدفة"}
    return {"ok": True, "description": d, "language": language, "answer": a or None,
            "reveal_after_answer": True}

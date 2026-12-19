"""تدريبات القواعد: تحويل الزمن، المبني للمجهول، الكلام المنقول، أدوات الشرط، توافق الفاعل والفعل،
الوظيفة النحوية، أدوات الكمية، الأفعال الناقصة، المصدر بعد الفعل، توافق أزمنة الشرط، أدوات الاستفهام،
أدوات الاستدراك، توليد أسئلة قواعد من نص الدرس، وشرح سبب اختيار الإجابة.

بنود دفعة ١٧ chatgpt (high): ٢٣٣٥–٢٣٩١.
"""
from __future__ import annotations

import re

TENSES = ("مضارع بسيط", "ماضٍ بسيط", "مضارع تام", "ماضٍ تام", "مستقبل")

MODALS = {"إلزام": ("must", "have to"), "نصيحة": ("should", "ought to"),
          "احتمال": ("may", "might", "could")}

CONDITION_TYPES = ("حقيقي", "افتراضي", "مخالف للماضي")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def tense_transform(sentence: str, target: str, changes=0) -> dict:
    """٢٣٣٥: تحويل الجملة إلى زمن محدد ثم فحص جميع التغييرات اللازمة."""
    s = _w(sentence)
    if not s:
        return {"ok": False, "reason": "المختبر يحتاج جملة"}
    t = _w(target)
    if t not in TENSES:
        return {"ok": False, "reason": "زمن غير مدعوم", "known": list(TENSES)}
    try:
        n = int(changes)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد التغييرات غير صالح"}
    if n < 1:
        return {"ok": False, "reason": "التحويل يحتاج تغييرًا واحدًا على الأقل"}
    return {"ok": True, "sentence": s, "target": t, "expected_changes": n,
            "check_all_changes": True}


def passive_transform(sentence: str, subject_known: bool = True) -> dict:
    """٢٣٣٦: تحويل للمبني للمجهول، ومراجعة الزمن والفاعل المساعد والتوافق."""
    s = _w(sentence)
    if not s:
        return {"ok": False, "reason": "المدرب يحتاج جملة"}
    return {"ok": True, "sentence": s, "subject_known": bool(subject_known),
            "check": ["الزمن", "الفاعل المساعد", "التوافق"]}


def reported_speech(direct: str, speaker: str = "") -> dict:
    """٢٣٣٧: نقل القول إلى كلام غير مباشر مع تفسير التعديلات."""
    d = _w(direct)
    if not d:
        return {"ok": False, "reason": "المختبر يحتاج قولًا مباشرًا"}
    return {"ok": True, "direct": d, "speaker": _w(speaker) or None,
            "explain_changes": ["الضمائر", "الزمن", "الظروف الزمنية"]}


def conditional(situation: str, kind: str = "", result: str = "") -> dict:
    """٢٣٣٨: موقف حقيقي أو افتراضي أو مخالف للماضي، وعلاقة الشرط بالنتيجة."""
    s = _w(situation)
    if not s:
        return {"ok": False, "reason": "المحقق يحتاج موقفًا"}
    k = _w(kind)
    if k and k not in CONDITION_TYPES:
        return {"ok": False, "reason": "نوع شرط غير معروف", "known": list(CONDITION_TYPES)}
    return {"ok": True, "situation": s, "kind": k or None,
            "result": _w(result) or None, "explain_relation": True}


def subject_verb_agreement(subject: str, verb: str, plural: bool = False) -> dict:
    """٢٣٤١: صيغة الفعل المناسبة لفاعل مفرد أو جمع أو تركيب مركب."""
    s, v = _w(subject), _w(verb)
    if not s or not v:
        return {"ok": False, "reason": "المدقق يحتاج فاعلًا وفعلًا"}
    return {"ok": True, "subject": s, "verb": v, "plural": bool(plural),
            "explain_relation": True}


def grammatical_function(sentence: str, word: str, function: str = "") -> dict:
    """٢٣٤٢: الوظيفة النحوية للكلمة بين قوسين ثم الصيغة المناسبة."""
    s, w = _w(sentence), _w(word)
    if not s or not w:
        return {"ok": False, "reason": "المكتشف يحتاج جملة وكلمة"}
    if w not in s:
        return {"ok": False, "reason": "الكلمة غير موجودة في الجملة"}
    return {"ok": True, "sentence": s, "word": w, "function": _w(function) or None,
            "choose_form_after": True}


def quantifiers(noun: str, countable: bool = False, tool: str = "") -> dict:
    """٢٣٤٣: اسم قابل أو غير قابل للعد، وأداة الكمية المناسبة مع التعليل."""
    n = _w(noun)
    if not n:
        return {"ok": False, "reason": "التدريب يحتاج اسمًا"}
    return {"ok": True, "noun": n, "countable": bool(countable),
            "tool": _w(tool) or None, "give_reason": True}


def modal_by_meaning(meaning: str, modal: str = "") -> dict:
    """٢٣٤٥: درجة الإلزام أو النصيحة أو الاحتمال، والفعل المساعد المناسب."""
    m = _w(meaning)
    if m not in MODALS:
        return {"ok": False, "reason": "دلالة غير معروفة", "known": list(MODALS)}
    chosen = _w(modal)
    if chosen and chosen.lower() not in MODALS[m]:
        return {"ok": False, "reason": "الفعل لا يطابق الدلالة", "allowed": list(MODALS[m])}
    return {"ok": True, "meaning": m, "modal": chosen or None,
            "options": list(MODALS[m]), "explain_degree": True}


def gerund_or_infinitive(verb: str, pattern: str = "", form: str = "") -> dict:
    """٢٣٤٦: المصدر بعد فعل محدد وسبب اختيار الصيغة."""
    v = _w(verb)
    if not v:
        return {"ok": False, "reason": "المختبر يحتاج فعلًا"}
    f = _w(form)
    if f and f not in ("مصدر بـto", "مصدر بـ-ing"):
        return {"ok": False, "reason": "صيغة غير معروفة"}
    return {"ok": True, "verb": v, "pattern": _w(pattern) or None, "form": f or None,
            "explain_choice": True}


def conditional_tense_check(if_clause: str, result_clause: str) -> dict:
    """٢٣٤٧: زمن الشرط والنتيجة وسبب توافقهما."""
    a, b = _w(if_clause), _w(result_clause)
    if not a or not b:
        return {"ok": False, "reason": "الفحص يحتاج الشرط والنتيجة"}
    return {"ok": True, "if_clause": a, "result_clause": b, "explain_agreement": True}


def question_from_answer(answer: str, wh_word: str = "") -> dict:
    """٢٣٤٩: إجابة قصيرة وتكوين السؤال المناسب، وفحص الأداة والترتيب."""
    a = _w(answer)
    if not a:
        return {"ok": False, "reason": "المختبر يحتاج إجابة"}
    return {"ok": True, "answer": a, "wh": _w(wh_word) or None,
            "check": ["أداة الاستفهام", "ترتيب بقية الجملة"]}


def contrast_join(first: str, second: str, ways=3) -> dict:
    """٢٣٥١: دمج جملتين متضادتين بثلاث طرق صحيحة واختلاف البناء."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "reason": "المختبر يحتاج جملتين"}
    try:
        n = int(ways)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد الطرق غير صالح"}
    if n < 1:
        return {"ok": False, "reason": "الدمج يحتاج طريقة واحدة على الأقل"}
    return {"ok": True, "sentences": [a, b], "ways": n, "explain_structure": True}


def grammar_questions_from_text(text: str, structures) -> dict:
    """٢٣٩٠: تراكيب نحوية من نص الدرس ثم أسئلة تطبيقية بمستوى المنهج."""
    t = _w(text)
    if not t:
        return {"ok": False, "reason": "المولد يحتاج نص الدرس"}
    st = [_w(s) for s in (structures or []) if _w(s)]
    if not st:
        return {"ok": False, "reason": "المولد يحتاج تراكيب من النص"}
    missing = [s for s in st if s not in t]
    if missing:
        return {"ok": False, "reason": "تراكيب ليست في النص", "missing": missing}
    return {"ok": True, "structures": st, "questions": len(st), "keep_level": True}


def explain_choice(question: str, rule: str = "", reason: str = "") -> dict:
    """٢٣٩١: القاعدة أو الدلالة التي تحكم الاختيار، ثم مراجعة التعليل."""
    q = _w(question)
    if not q:
        return {"ok": False, "reason": "المدرب يحتاج سؤالًا"}
    r = _w(rule)
    return {"ok": True, "question": q, "rule": r or None,
            "reason": _w(reason) or None, "rule_required_first": True}

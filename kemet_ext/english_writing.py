"""تصحيح الكتابة الإنجليزية: الجملة مع تفسير الخطأ، الفقرة من منظور القارئ، أدوات الربط، الضمائر
ومراجعها، توافق الأزمنة، ترتيب الكلمات، الصفة والظرف، أدوات التعريف والتنكير، بناء السؤال، الفقرة ذات
الفكرة الواحدة، ومحاكي موضوع الامتحان.

بنود دفعة ١٧ chatgpt (high): ٢٢٨٦–٢٣٩٢ (المجموعة الكتابية).
"""
from __future__ import annotations

import re

ERROR_KINDS = ("ترتيب", "زمن الفعل", "أداة", "ضمير", "حرف جر", "إملاء", "اختيار كلمة")

LINK_RELATIONS = ("سبب", "تضاد", "إضافة", "نتيجة", "تفصيل")

PRONOUNS = ("he", "she", "it", "they", "him", "her", "them", "his", "their")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def correct_sentence(student: str, corrected: str = "", kind: str = "", reason: str = "") -> dict:
    """٢٢٨٦: النسخة المصححة واسم المشكلة وسبب التعديل ومثال آخر."""
    s = _w(student)
    if not s:
        return {"ok": False, "reason": "التصحيح يحتاج جملة الطالب"}
    c = _w(corrected)
    if c and c == s:
        return {"ok": False, "reason": "لا تعديل في الجملة"}
    k = _w(kind)
    if k and k not in ERROR_KINDS:
        return {"ok": False, "reason": "نوع خطأ غير معروف", "known": list(ERROR_KINDS)}
    return {"ok": True, "student": s, "corrected": c or None, "kind": k or None,
            "reason": _w(reason) or None, "another_example": True}


def paragraph_as_reader(paragraph: str, confusing_spots=0) -> dict:
    """٢٢٨٧: مواضع الإرباك وسبب ضعف الترابط."""
    p = _w(paragraph)
    if not p:
        return {"ok": False, "reason": "المراجعة تحتاج فقرة"}
    try:
        n = int(confusing_spots)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد المواضع غير صالح"}
    if n < 0:
        return {"ok": False, "reason": "عدد المواضع غير صالح"}
    return {"ok": True, "paragraph": p, "spots": n, "explain_cohesion": True}


def connectors(relation: str, sentence_a: str, sentence_b: str, tool: str = "") -> dict:
    """٢٢٨٨: العلاقة بين الجملتين، ثم أداة مناسبة وفرقها عن البدائل."""
    r = _w(relation)
    if r not in LINK_RELATIONS:
        return {"ok": False, "reason": "علاقة غير معروفة", "known": list(LINK_RELATIONS)}
    a, b = _w(sentence_a), _w(sentence_b)
    if not a or not b:
        return {"ok": False, "reason": "أدوات الربط تحتاج جملتين"}
    return {"ok": True, "relation": r, "sentences": [a, b],
            "tool": _w(tool) or None, "explain_alternatives": True}


def pronoun_check(sentences, reference: str = "") -> dict:
    """٢٢٨٩: المرجع المحتمل للضمير، وإعادة الصياغة عند الغموض."""
    ss = [_w(s) for s in (sentences or []) if _w(s)]
    if not ss:
        return {"ok": False, "reason": "التدقيق يحتاج نصًا"}
    ref = _w(reference)
    text = " ".join(ss).lower()
    pronouns = [p for p in PRONOUNS if re.search(rf"\b{p}\b", text)]
    ambiguous = bool(pronouns) and not ref
    return {"ok": True, "sentences": ss, "pronouns": pronouns,
            "reference": ref or None, "ambiguous": ambiguous,
            "ask_rephrase": ambiguous}


def tense_consistency(sentences, unjustified_shifts=0) -> dict:
    """٢٢٩٠: التحولات غير المبررة، ومتى يكون تغير الزمن صحيحًا."""
    ss = [_w(s) for s in (sentences or []) if _w(s)]
    if not ss:
        return {"ok": False, "reason": "المراجعة تحتاج فقرة"}
    try:
        n = int(unjustified_shifts)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد التحولات غير صالح"}
    if n < 0:
        return {"ok": False, "reason": "عدد التحولات غير صالح"}
    return {"ok": True, "sentences": ss, "unjustified": n,
            "explain_legitimate_shift": True}


def word_order(student: str, natural: str = "") -> dict:
    """٢٢٩١: ترتيب الطالب مقابل الترتيب الطبيعي وموضع الاختلاف."""
    s = _w(student)
    if not s:
        return {"ok": False, "reason": "المراجعة تحتاج جملة"}
    nat = _w(natural)
    position = None
    if nat and nat != s:
        a, b = s.split(), nat.split()
        for i, (x, y) in enumerate(zip(a, b)):
            if x != y:
                position = i
                break
        if position is None and len(a) != len(b):
            position = min(len(a), len(b))
    return {"ok": True, "student": s, "natural": nat or None,
            "difference_at": position, "same_order": nat == s if nat else None}


def adjective_or_adverb(words, role: str = "") -> dict:
    """٢٢٩٢: وظيفة الكلمة الوصفية وسبب اختيار الصيغة."""
    ws = [_w(w) for w in (words or []) if _w(w)]
    if not ws:
        return {"ok": False, "reason": "التصحيح يحتاج كلمة وصفية"}
    r = _w(role)
    if r and r not in ("صفة", "ظرف"):
        return {"ok": False, "reason": "الوظيفة يجب أن تكون صفة أو ظرفًا"}
    return {"ok": True, "words": ws, "role": r or None, "explain_choice": True}


def article_check(nouns, tool: str = "") -> dict:
    """٢٢٩٣: أداة التعريف أو التنكير أو حذفها، وسبب كل موضع."""
    ns = [_w(n) for n in (nouns or []) if _w(n)]
    if not ns:
        return {"ok": False, "reason": "التدقيق يحتاج أسماء"}
    t = _w(tool)
    if t and t not in ("a", "an", "the", "∅"):
        return {"ok": False, "reason": "أداة غير معروفة"}
    return {"ok": True, "nouns": ns, "tool": t or None, "reason_each_place": True}


def question_build(question: str) -> dict:
    """٢٢٩٥: ترتيب الفعل المساعد والفاعل وبقية العناصر."""
    q = _w(question)
    if not q:
        return {"ok": False, "reason": "المراجعة تحتاج سؤالًا"}
    if not q.endswith("?"):
        return {"ok": False, "reason": "الجملة ليست سؤالًا"}
    tokens = q[:-1].split()
    if len(tokens) < 2:
        return {"ok": False, "reason": "السؤال ناقص"}
    return {"ok": True, "question": q, "auxiliary_first": tokens[0],
            "check_subject_order": True}


def single_idea_paragraph(topic_sentence: str, supporting, off_topic: str = "") -> dict:
    """٢٢٩٨: الجملة الخارجة عن الموضوع ومكانها الأنسب."""
    t = _w(topic_sentence)
    sup = [_w(s) for s in (supporting or []) if _w(s)]
    if not t or not sup:
        return {"ok": False, "reason": "التحرير يحتاج فكرة أساسية وجملًا داعمة"}
    off = _w(off_topic)
    if off and off in sup:
        sup = [s for s in sup if s != off]
    return {"ok": True, "topic": t, "supporting": sup, "off_topic": off or None,
            "suggest_better_place": bool(off)}


def essay_simulator(title: str, ideas=0, supporting=0, conclusion: bool = False) -> dict:
    """٢٣٩٢: عنوان مناسب ثم أفكار رئيسية وجمل داعمة وخاتمة ثم تصحيح المسودة."""
    ti = _w(title)
    if not ti:
        return {"ok": False, "reason": "المحاكي يحتاج عنوانًا"}
    try:
        i = int(ideas)
        s = int(supporting)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد الأفكار أو الجمل غير صالح"}
    if i < 1 or s < 1:
        return {"ok": False, "reason": "الموضوع يحتاج فكرة وجملة داعمة على الأقل"}
    return {"ok": True, "title": ti, "ideas": i, "supporting": s,
            "conclusion": bool(conclusion), "correct_draft": True}

"""شرح المصطلح الجديد عند أول ظهور: ربط الشرعي بأصله اللغوي، والنحوي بمثال جملة وبأثره على
آخر الكلمة، والعلمي بالكمية والوحدة وبما يحدث فعليًا، وتنبيه بصري لسطر مستقل، ومثال يومي
للمنطقي، وتفريق المتشابه في الاسم، وعرض الكلمة قبل التغيير وبعده في الصرف، وشرح خالٍ من غموض،
وقيد ملازم، وتوضيح المصطلح داخل سؤال، وإعادة شرح بأسلوب مختلف.

بنود دفعة ١٣ جيميناي (high): ١٥٩٢–١٦١٣.
"""
from __future__ import annotations

import re

FAMILIES = ("شرعي", "نحوي", "علمي", "منطقي", "صرفي")

RE_EXPLAIN_MODES = ("مثال عملي", "مقارنة مباشرة")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def is_first_mention(term: str, seen_terms: list = None) -> dict:
    """يرصد أول ظهور للمصطلح في سجل الطالب، فلا يُشرح مرتين ولا يُترك بلا شرح."""
    t = str(term or "").strip()
    if not t:
        return {"ok": False, "reason": "لا مصطلح بلا لفظ"}
    seen = [_norm(x) for x in (seen_terms or []) if str(x).strip()]
    first = _norm(t) not in seen
    return {"ok": True, "term": t, "first_mention": first, "needs_explanation": first}


def sharia_term(term: str, linguistic: str, technical: str) -> dict:
    """١٥٩٢: المعنى اللغوي القريب أولًا، ثم المعنى الاصطلاحي المقرر باختصار."""
    if not str(term or "").strip() or not str(linguistic or "").strip() or not str(technical or "").strip():
        return {"ok": False, "reason": "المصطلح الشرعي يحتاج لفظه ومعناه اللغوي والاصطلاحي"}
    return {"ok": True, "family": "شرعي", "term": str(term).strip(),
            "text": f"{str(term).strip()}: في اللغة {str(linguistic).strip()}، "
                    f"واصطلاحًا {str(technical).strip()}"}


def grammar_term(term: str, example: str, plain: str) -> dict:
    """١٥٩٣: مثال جملة قصير يبيّن صورة الظاهرة، ثم شرح المصطلح مبسطًا."""
    if not str(term or "").strip() or not str(example or "").strip():
        return {"ok": False, "reason": "المصطلح النحوي يحتاج مثالًا"}
    return {"ok": True, "family": "نحوي", "term": str(term).strip(),
            "example": str(example).strip(), "plain": str(plain or "").strip(),
            "text": f"مثال: {str(example).strip()}\n{str(term).strip()}: {str(plain or '').strip()}"}


def science_term(term: str, quantity: str, unit: str = "") -> dict:
    """١٥٩٤: ما يعبّر عنه المصطلح عمليًا، ورمزه أو وحدته إن وُجدت في المنهج."""
    if not str(term or "").strip() or not str(quantity or "").strip():
        return {"ok": False, "reason": "المصطلح العلمي يحتاج ما يقيسه"}
    out = {"ok": True, "family": "علمي", "term": str(term).strip(), "quantity": str(quantity).strip()}
    if str(unit or "").strip():
        out["unit"] = str(unit).strip()
        out["text"] = f"{str(term).strip()} يقيس {str(quantity).strip()} ووحدته {str(unit).strip()}"
    else:
        out["text"] = f"{str(term).strip()} يقيس {str(quantity).strip()}"
    return out


def highlight_new_term(term: str, sentence: str, explanation: str) -> dict:
    """١٥٩٥: المصطلح يُبرز ويأخذ سطرًا مستقلًا قبل متابعة الشرح."""
    t = str(term or "").strip()
    if not t or not str(sentence or "").strip():
        return {"ok": False, "reason": "التنبيه يحتاج المصطلح وسياقه"}
    if _norm(t) not in _norm(sentence):
        return {"ok": False, "reason": "المصطلح غير موجود في الشرح"}
    return {"ok": True, "term": t, "highlight": f"**{t}**",
            "line": f"**{t}**: {str(explanation or '').strip()}", "standalone": True}


def logic_term(term: str, everyday_example: str, curriculum_link: str = "") -> dict:
    """١٥٩٧: مثال من التفكير اليومي، ثم ربطه بالمقرر."""
    if not str(term or "").strip() or not str(everyday_example or "").strip():
        return {"ok": False, "reason": "المصطلح المنطقي يحتاج مثالًا يوميًا"}
    out = {"ok": True, "family": "منطقي", "term": str(term).strip(),
           "example": str(everyday_example).strip()}
    if str(curriculum_link or "").strip():
        out["curriculum"] = str(curriculum_link).strip()
        out["text"] = (f"{str(term).strip()}: {str(everyday_example).strip()}\n"
                       f"وفي المقرر: {str(curriculum_link).strip()}")
    else:
        out["text"] = f"{str(term).strip()}: {str(everyday_example).strip()}"
    return out


def distinguish_term(term: str, similar: str, difference: str) -> dict:
    """١٥٩٨: الفارق الجوهري بين مصطلحين متشابهين في جملتين عند أول ظهور."""
    if not str(term or "").strip() or not str(similar or "").strip() or not str(difference or "").strip():
        return {"ok": False, "reason": "التفريق يحتاج المصطلحين والفارق"}
    if _norm(term) == _norm(similar):
        return {"ok": False, "reason": "المصطلح والمشابه واحد"}
    return {"ok": True, "term": str(term).strip(), "similar": str(similar).strip(),
            "difference": str(difference).strip(),
            "text": f"{str(term).strip()} غير {str(similar).strip()}: {str(difference).strip()}"}


def sarf_term(term: str, before: str, after: str) -> dict:
    """١٦٠٠: الكلمة قبل التغيير وبعده، ثم معنى المصطلح ببساطة."""
    if not str(term or "").strip() or not str(before or "").strip() or not str(after or "").strip():
        return {"ok": False, "reason": "المصطلح الصرفي يحتاج صورتي الكلمة"}
    if _norm(before) == _norm(after):
        return {"ok": False, "reason": "لا تغيير بين الصورتين"}
    return {"ok": True, "family": "صرفي", "term": str(term).strip(),
            "before": str(before).strip(), "after": str(after).strip(),
            "text": f"{str(before).strip()} ← {str(after).strip()}: {str(term).strip()}"}


def plain_definition(term: str, definition: str, hard_words: list = None) -> dict:
    """١٦٠٥: التعريف لا يشرح مصطلحًا غامضًا بمصطلح غامض آخر."""
    if not str(term or "").strip() or not str(definition or "").strip():
        return {"ok": False, "reason": "التعريف يحتاج المصطلح ونصه"}
    hard = [str(w).strip() for w in (hard_words or []) if str(w).strip()]
    found = [w for w in hard if _norm(w) in _norm(definition)]
    if found:
        return {"ok": False, "reason": "ألفاظ غير مألوفة داخل التعريف", "hard": found}
    return {"ok": True, "term": str(term).strip(), "definition": str(definition).strip(),
            "plain": True}


def term_with_constraint(term: str, constraint: str) -> dict:
    """١٦٠٦: القيد المقرر يُذكر مع المصطلح من أول ظهور."""
    if not str(term or "").strip() or not str(constraint or "").strip():
        return {"ok": False, "reason": "المصطلح يحتاج قيده المقرر"}
    return {"ok": True, "term": str(term).strip(), "constraint": str(constraint).strip(),
            "text": f"{str(term).strip()}، بشرط {str(constraint).strip()}"}


def term_in_question(term: str, meaning: str, steps: list = None) -> dict:
    """١٦٠٨: المصطلح يُوضح أولًا قبل خطوات حل السؤال."""
    if not str(term or "").strip() or not str(meaning or "").strip():
        return {"ok": False, "reason": "المصطلح داخل السؤال يحتاج معناه"}
    return {"ok": True, "term": str(term).strip(), "meaning": str(meaning).strip(),
            "order": ["توضيح المصطلح", "خطوات الحل"],
            "steps": [str(s).strip() for s in (steps or []) if str(s).strip()]}


def re_explain(term: str, first_explanation: str, mode: str, new_explanation: str) -> dict:
    """١٦٠٩: إعادة الشرح بمثال عملي أو مقارنة، لا بنفس التعريف."""
    if not str(term or "").strip() or not str(new_explanation or "").strip():
        return {"ok": False, "reason": "إعادة الشرح تحتاج نصًا جديدًا"}
    m = str(mode or "").strip()
    if m not in RE_EXPLAIN_MODES:
        return {"ok": False, "reason": "أسلوب إعادة شرح غير معروف", "mode": m}
    if _norm(first_explanation) and _norm(first_explanation) == _norm(new_explanation):
        return {"ok": False, "reason": "إعادة نفس التعريف لا تفيد"}
    return {"ok": True, "term": str(term).strip(), "mode": m,
            "text": str(new_explanation).strip()}


def physical_term(term: str, process: str) -> dict:
    """١٦١٠: تقريب ما يحدث فعليًا على المستوى الذي لا يُرى بالعين."""
    if not str(term or "").strip() or not str(process or "").strip():
        return {"ok": False, "reason": "المصطلح يحتاج وصف ما يحدث"}
    return {"ok": True, "family": "علمي", "term": str(term).strip(),
            "process": str(process).strip(),
            "text": f"{str(term).strip()}: اللي بيحصل فعليًا {str(process).strip()}"}


def irab_effect_term(term: str, effect: str, example: str) -> dict:
    """١٦١٣: أثر المصطلح النحوي على حركة آخر الكلمة في مثال مختصر."""
    if not str(term or "").strip() or not str(effect or "").strip() or not str(example or "").strip():
        return {"ok": False, "reason": "المصطلح النحوي يحتاج أثره ومثاله"}
    if _norm(term) not in _norm(example):
        return {"ok": False, "reason": "المثال لا يظهر فيه المصطلح"}
    return {"ok": True, "family": "نحوي", "term": str(term).strip(),
            "effect": str(effect).strip(), "example": str(example).strip(),
            "text": f"{str(term).strip()} يظهر في: {str(example).strip()}، وأثره {str(effect).strip()}"}

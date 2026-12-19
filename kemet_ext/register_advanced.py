"""طبقة الفصحى المتقدمة: حدّ شرعي يُعرض بنصه ويُشرح بالعامية، إعراب بمصطلحه وتفسير بالعامية،
حديث نصه فصيح ومفرداته عامية، توسيم المقرر عن التوضيح، إجابة «علل» بعامية الفهم وفصحى التصحيح،
تقسيم فصيح بأمثلة عامية، شاهد شعري مضبوط بموضع شاهده، إنهاء الشرح بسؤال امتحاني فصيح وتلميح
عامي، مثال يومي بالعامية، ومصطلح مقرر يُذكر بحروفه ثم يُفسَّر بالعامية.

بنود دفعة ١٣ جيميناي (high): ١٥٣٧–١٥٥٩.
"""
from __future__ import annotations

import re

COLLOQUIAL_MARKERS = (
    "يعني", "مش", "بتاع", "عشان", "زي", "كده", "اللي", "هت", "هن", "بيقول",
    "دلوقتي", "خالص", "أوي", "كويس", "حاجة", "بتت", "بتاعك",
)

IRAB_TERMS = (
    "مبتدأ", "خبر", "فاعل", "مفعول به", "نائب فاعل", "اسم مجرور", "مبتدأ مؤخر",
    "خبر مقدم", "حال", "تمييز", "بدل", "توكيد", "مضاف إليه", "صفة", "معطوف",
)

SOURCE_LABELS = {"مقرر": "المقرر:", "توضيحي": "توضيح من المساعد:"}

COLLOQUIAL_WORDS = ("بص", "زي", "المثال", "بيحصل", "بتاعك", "في يومك", "زي ما")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def _has_colloquial(text: str) -> bool:
    t = _norm(text)
    return any(_norm(m) in t for m in COLLOQUIAL_MARKERS)


def _arabic_only(text: str) -> bool:
    t = str(text or "").strip()
    return bool(t) and re.fullmatch(r"[\u0621-\u064a\u064b-\u0652\u0670\s]+", t) is not None


def define_term(term: str, hadd: str, colloquial_notes: str = "") -> dict:
    """١٥٣٧: الحد المقرر يُعرض بنصه الفصيح، ويُشرح قيده بالعامية في سطر منفصل."""
    if not str(term or "").strip() or not str(hadd or "").strip():
        return {"ok": False, "reason": "الحد يحتاج اسم المصطلح ونصه"}
    out = {"ok": True, "term": term.strip(), "hadd": hadd.strip(), "register": "فصحى"}
    note = str(colloquial_notes or "").strip()
    if note:
        out["text"] = f"{hadd.strip()}\nبالعامية: {note}"
        out["has_note"] = True
    else:
        out["text"] = hadd.strip()
        out["has_note"] = False
    return out


def explain_constraints(hadd: str, parts: list) -> dict:
    """١٥٣٧: كل قيد داخل الحد يُسمّى ويُشرح، فلا يضيع شرط من شروط التعريف."""
    if not str(hadd or "").strip():
        return {"ok": False, "reason": "لا حد بلا نص"}
    clean = [str(p).strip() for p in (parts or []) if str(p).strip()]
    if not clean:
        return {"ok": False, "reason": "لا قيود مذكورة لشرحها"}
    missing = [p for p in clean if _norm(p) not in _norm(hadd)]
    if missing:
        return {"ok": False, "reason": "قيد غير موجود في الحد", "missing": missing}
    return {"ok": True, "parts": clean, "count": len(clean)}


def explain_irab(hukm: str, reason: str) -> dict:
    """١٥٣٩: الحكم الإعرابي بمصطلحه المقرر، وسبب الحكم بلغة مصرية سهلة."""
    h = str(hukm or "").strip()
    if not h or not str(reason or "").strip():
        return {"ok": False, "reason": "الإعراب يحتاج الحكم وسببه"}
    if _norm(h) not in tuple(_norm(t) for t in IRAB_TERMS):
        return {"ok": False, "reason": "مصطلح إعرابي غير مقرر", "term": h}
    if _has_colloquial(h):
        return {"ok": False, "reason": "الحكم الإعرابي لا يُكتب بالعامية"}
    return {"ok": True, "term": h, "register": "فصحى", "explanation": str(reason).strip()}


def morphological_reason(rule: str, plain: str) -> dict:
    """١٥٣٩: العلة الصرفية بمصطلحها، وتفسيرها بعامية توضّح موقع الكلمة."""
    if not str(rule or "").strip() or not str(plain or "").strip():
        return {"ok": False, "reason": "العلة الصرفية تحتاج المصطلح والتفسير"}
    return {"ok": True, "rule": str(rule).strip(), "register": "فصحى", "plain": str(plain).strip()}


def hadith_with_glossary(matn: str, vocabulary: list) -> dict:
    """١٥٤٣: نص الحديث مستقل بالفصحى، ومفرداته الغريبة تُشرح بالعامية في قائمة منفصلة."""
    if not str(matn or "").strip():
        return {"ok": False, "reason": "لا حديث بلا نص"}
    terms = []
    for pair in vocabulary or []:
        if isinstance(pair, (list, tuple)) and len(pair) == 2:
            w, m = str(pair[0]).strip(), str(pair[1]).strip()
            if w and m:
                terms.append({"word": w, "meaning": m})
    out = {"ok": True, "matn": str(matn).strip(), "register": "فصحى", "glossary": terms}
    if terms:
        out["text"] = str(matn).strip() + "\n" + "\n".join(f"- {t['word']}: {t['meaning']}" for t in terms)
    else:
        out["text"] = str(matn).strip()
    return out


def label_source(kind: str, text: str) -> dict:
    """١٥٤٥: كل مقطع موسوم، فلا يخلط الطالب كلام الكتاب بتوضيح المساعد."""
    k = str(kind or "").strip()
    if not str(text or "").strip():
        return {"ok": False, "reason": "لا مقطع بلا نص"}
    if k not in SOURCE_LABELS:
        return {"ok": False, "reason": "نوع مصدر غير معروف", "kind": k}
    register = "فصحى" if k == "مقرر" else "عامية"
    return {"ok": True, "kind": k, "label": SOURCE_LABELS[k],
            "register": register, "text": f"{SOURCE_LABELS[k]} {str(text).strip()}"}


def answer_illah(understanding: str, final_answer: str) -> dict:
    """١٥٤٧: السبب يُفهم بالعامية، والجواب النهائي يُصاغ بعبارة فصحى تصلح للتصحيح."""
    if not str(understanding or "").strip() or not str(final_answer or "").strip():
        return {"ok": False, "reason": "سؤال العلل يحتاج فهمًا وجوابًا"}
    if _has_colloquial(final_answer):
        return {"ok": False, "reason": "الجواب النهائي يُصاغ بالفصحى", "register": "عامية"}
    return {"ok": True, "understanding_register": "عامية", "final_register": "فصحى",
            "text": f"{str(understanding).strip()}\nالجواب: {str(final_answer).strip()}"}


def present_division(rule: str, sections: list) -> dict:
    """١٥٤٩: التقسيم بلفظ فصيح منضبط ومرتب، وكل قسم بمثال عامي قريب."""
    if not str(rule or "").strip():
        return {"ok": False, "reason": "لا تقسيم بلا ضابط"}
    clean = []
    for s in sections or []:
        if isinstance(s, dict):
            name, example = str(s.get("name", "")).strip(), str(s.get("example", "")).strip()
        elif isinstance(s, (list, tuple)) and len(s) == 2:
            name, example = str(s[0]).strip(), str(s[1]).strip()
        else:
            continue
        if name:
            clean.append({"name": name, "example": example})
    if len(clean) < 2:
        return {"ok": False, "reason": "التقسيم يحتاج قسمين على الأقل"}
    names = [_norm(c["name"]) for c in clean]
    if len(set(names)) != len(names):
        return {"ok": False, "reason": "قسم مكرر يتداخل مع غيره"}
    return {"ok": True, "rule": str(rule).strip(), "sections": clean,
            "register": "فصحى", "example_register": "عامية"}


def quote_verse(bayt: str, shahid: str, meaning: str) -> dict:
    """١٥٥١: البيت مضبوط، وموضع الشاهد بارز، ومعناه بالعامية."""
    if not str(bayt or "").strip() or not str(shahid or "").strip():
        return {"ok": False, "reason": "الشاهد يحتاج البيت وموضعه"}
    if _norm(shahid) not in _norm(bayt):
        return {"ok": False, "reason": "موضع الشاهد غير موجود في البيت"}
    out = {"ok": True, "bayt": str(bayt).strip(), "shahid": str(shahid).strip(), "register": "فصحى"}
    if str(meaning or "").strip():
        out["meaning"] = str(meaning).strip()
        out["text"] = f"{str(bayt).strip()}\nالشاهد: {str(shahid).strip()}\nالمعنى: {str(meaning).strip()}"
    else:
        out["text"] = f"{str(bayt).strip()}\nالشاهد: {str(shahid).strip()}"
    return out


def end_with_exam_question(explanation: str, question: str, hint: str = "") -> dict:
    """١٥٥٥: الشرح العامي يُختم بسؤال بصيغة امتحانية فصيحة، والتلميح وحده بالعامية."""
    if not str(explanation or "").strip() or not str(question or "").strip():
        return {"ok": False, "reason": "الخاتمة تحتاج شرحًا وسؤالًا"}
    if _has_colloquial(question):
        return {"ok": False, "reason": "السؤال التدريبي بصيغة فصحى امتحانية", "register": "عامية"}
    out = {"ok": True, "explanation_register": "عامية", "question_register": "فصحى",
           "question": str(question).strip()}
    if str(hint or "").strip():
        out["hint"] = str(hint).strip()
        out["hint_register"] = "عامية"
        out["text"] = f"{str(explanation).strip()}\nسؤال: {str(question).strip()}\nتلميح: {str(hint).strip()}"
    else:
        out["text"] = f"{str(explanation).strip()}\nسؤال: {str(question).strip()}"
    return out


def everyday_example(idea: str, example: str) -> dict:
    """١٥٥٨: الفكرة المجردة تُقرَّب بمثال من يوم الطالب بالعامية."""
    if not str(idea or "").strip():
        return {"ok": False, "reason": "لا مثال بلا فكرة مجردة"}
    if not str(example or "").strip():
        return {"ok": False, "reason": "المثال مفقود"}
    if _norm(example) == _norm(idea):
        return {"ok": False, "reason": "المثال يعيد الفكرة نفسها بلا تقريب"}
    return {"ok": True, "idea": str(idea).strip(), "example": str(example).strip(),
            "register": "عامية", "text": f"{str(idea).strip()}\nمثال من يومك: {str(example).strip()}"}


def introduce_term(term: str, meaning: str) -> dict:
    """١٥٥٩: المصطلح المقرر يُكتب بحروفه الصحيحة، ومعناه العام يُفسَّر بالعامية بعده."""
    t = str(term or "").strip()
    if not t or not str(meaning or "").strip():
        return {"ok": False, "reason": "المصطلح يحتاج لفظه ومعناه"}
    if not _arabic_only(t):
        return {"ok": False, "reason": "المصطلح يُكتب بحروف عربية بلا تحريف", "term": t}
    return {"ok": True, "term": t, "meaning": str(meaning).strip(), "register": "فصحى",
            "meaning_register": "عامية",
            "text": f"{t}: {str(meaning).strip()}"}

"""مبدّل الفصحى والعامية: اختيار لغة كل سطر، فصحى الإجابة النموذجية مقابل عامية التوجيه،
عامية فك المسائل، فصحى مبسطة قبل الامتحان، تعريف فصيح بهامش عامي، عامية أسباب الخطأ،
مصطلح علمي فصيح مع شرح عامي، عامية الشروط، فصحى الأسئلة مع عامية التلميحات، سبب استبعاد
الخيار، فصحى الشاهد مع معناه العامي، تبديل حسب نص السؤال، فصحى المتون، وعامية التشخيص مع
فصحى التصحيح.

بنود دفعة ١٣ جيميناي (high): ١٥١٢–١٥٣٥.
"""
from __future__ import annotations

import re

LINE_KINDS = ("تعريف", "قاعدة", "شاهد", "سؤال امتحان", "توجيه", "شرح", "تلخيص", "تشخيص خطأ")

FUSHA_KINDS = ("تعريف", "قاعدة", "شاهد", "سؤال امتحان")

COLLOQUIAL_KINDS = ("توجيه", "شرح", "تلخيص", "تشخيص خطأ")

SCIENTIFIC_TERMS = ("الضغط", "الكتلة", "التفاعل", "المشتقة", "المفعول به", "العلة", "الشرط")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def pick_register(kind: str) -> dict:
    """اختيار اللغة المناسبة لنوع السطر (البند ١٥١٢)."""
    key = str(kind or "").strip()
    if key not in LINE_KINDS:
        return {"ok": False, "verdict": "نوع سطر غير معروف: " + "، ".join(LINE_KINDS)}
    register = "فصحى" if key in FUSHA_KINDS else "عامية"
    return {"ok": True, "kind": key, "register": register,
            "verdict": f"«{key}» بـ{register}"}


def mixed_register_warning(text: str) -> dict:
    """تحذير من الخلط العشوائي بين الفصحى والعامية في نفس السطر (البند ١٥١٢)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    colloquial = [w for w in ("يعني", "كده", "عشان", "مش", "حاجة", "زي") if w in body]
    fusha = [w for w in ("فإن", "إذ", "يُشترط", "ينبغي", "لذلك") if w in body]
    if colloquial and fusha:
        return {"ok": False, "colloquial": colloquial, "fusha": fusha,
                "verdict": "السطر مخلوط فصحى وعامية — يوحّد حسب نوعه"}
    return {"ok": True, "verdict": "السطر بلغة واحدة"}


def answer_register(mode: str) -> dict:
    """فصحى الإجابة النموذجية مقابل عامية التوجيه (البند ١٥١٣)."""
    key = str(mode or "").strip()
    if key == "إجابة امتحان":
        return {"ok": True, "register": "فصحى",
                "rule": "الإجابة على ورقة الأزهر بالفصحى مهما كانت لغة الشرح",
                "verdict": "الإجابة النموذجية بالفصحى"}
    if key == "توجيه":
        return {"ok": True, "register": "عامية",
                "rule": "التوجيه والدعم بالعامية المفهومة",
                "verdict": "التوجيه بالعامية"}
    return {"ok": False, "verdict": "النمط لازم يكون «إجابة امتحان» أو «توجيه»"}


def decode_problem(text: str) -> dict:
    """عامية فك شفرة المسائل الكلامية المعقدة (البند ١٥١٥)."""
    body = str(text or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش مسألة"}
    words = body.split()
    if len(words) < 6:
        return {"ok": True, "needed": False,
                "verdict": "المسألة قصيرة — مش محتاجة فك شفرة"}
    steps = ["يعني إيه المطلوب بالظبط", "إيه المعطيات اللي في السؤال",
             "إيه القاعدة اللي تتحل بيها"]
    return {"ok": True, "needed": True, "register": "عامية", "steps": steps,
            "verdict": "المسألة طويلة — تتشرح بالعامية في ٣ خطوات"}


def pre_exam_register() -> dict:
    """فصحى مبسطة في مراجعة ما قبل الامتحان (البند ١٥١٨)."""
    return {"ok": True, "register": "فصحى مبسطة",
            "rules": ("جمل قصيرة", "مصطلح المقرر زي ما هو", "مفيش حشو ولا مقدمات"),
            "verdict": "مراجعة ليلة الامتحان بفصحى مبسطة ومركزة"}


def definition_with_note(term: str, definition: str, note: str = "") -> dict:
    """فصحى التعريف مع هامش عامي توضيحي (البند ١٥٢٠)."""
    if not str(term or "").strip() or not str(definition or "").strip():
        return {"ok": False, "verdict": "محتاج المصطلح وتعريفه"}
    text = f"{term}: {definition}"
    if str(note or "").strip():
        text += f"\n(يعني بالعامية: {note})"
    return {"ok": True, "text": text, "register": "فصحى + هامش عامي",
            "verdict": f"تعريف {term} بالفصحى وهامش عامي للفهم"}


def explain_error_reason(mistake: str, reason: str) -> dict:
    """عامية شرح أسباب الأخطاء الشائعة (البند ١٥٢٣)."""
    if not str(mistake or "").strip() or not str(reason or "").strip():
        return {"ok": False, "verdict": "محتاج الخطأ وسببه"}
    harsh = [w for w in ("غلط فاضح", "إهمال", "مش فاهم حاجة") if w in reason]
    if harsh:
        return {"ok": False, "blocked": True, "hits": harsh,
                "verdict": "السبب فيه توبيخ — يتقال بهدوء من غير حكم على الطالب"}
    return {"ok": True, "text": f"الخطأ: {mistake}\nالسبب: {reason}",
            "register": "عامية", "verdict": "السبب اتشرح بهدوء بالعامية"}


def science_register(term: str, explanation: str = "") -> dict:
    """توازن الفصحى والعامية في المواد العلمية (البند ١٥٢٤)."""
    t = str(term or "").strip()
    if not t:
        return {"ok": False, "verdict": "مفيش مصطلح"}
    known = t in SCIENTIFIC_TERMS or any(k in t for k in SCIENTIFIC_TERMS)
    if not known and not str(explanation or "").strip():
        return {"ok": False, "verdict": "المصطلح مش في قائمة المصطلحات العلمية المعروفة"}
    return {"ok": True, "term": t, "register": "مصطلح فصيح + شرح عامي",
            "text": f"{t}" + (f": {explanation}" if explanation else ""),
            "verdict": "المصطلح فصيح زي المقرر والشرح عامي"}


def simplify_condition(condition: str, effect: str) -> dict:
    """عامية تبسيط الشروط والقيود (البند ١٥٢٧)."""
    cond = str(condition or "").strip()
    eff = str(effect or "").strip()
    if not cond or not eff:
        return {"ok": False, "verdict": "محتاج الشرط وأثره"}
    return {"ok": True, "text": f"الشرط: {cond} — يعني إيه؟ {eff}",
            "register": "عامية", "verdict": "الشرط وأثره اتوضحوا بالعامية"}


def training_question(question: str, hint: str = "") -> dict:
    """فصحى الأسئلة التدريبية مع عامية التلميحات (البند ١٥٢٨)."""
    q = str(question or "").strip()
    if not q:
        return {"ok": False, "verdict": "مفيش سؤال"}
    text = q
    if str(hint or "").strip():
        text += f"\nتلميح: {hint}"
    return {"ok": True, "text": text, "register": "فصحى + تلميح عامي",
            "verdict": "السؤال بالفصحى زي الامتحان والتلميح بالعامية"}


def why_wrong_option(option: str, reason: str) -> dict:
    """عامية شرح سبب استبعاد الاختيار الخاطئ (البند ١٥٣٠)."""
    opt = str(option or "").strip()
    why = str(reason or "").strip()
    if not opt or not why:
        return {"ok": False, "verdict": "محتاج الخيار وسبب استبعاده"}
    return {"ok": True, "text": f"«{opt}» مش صح لأن {why}",
            "register": "عامية", "verdict": "سبب استبعاد الخيار اتشرح بالعامية"}


def quote_then_meaning(quote: str, meaning: str) -> dict:
    """فصحى ضبط الشاهد مع شرح المعنى بالعامية (البند ١٥٣١)."""
    q = str(quote or "").strip()
    m = str(meaning or "").strip()
    if not q or not m:
        return {"ok": False, "verdict": "محتاج الشاهد ومعناه"}
    return {"ok": True, "text": f"{q}\nالمعنى: {m}", "register": "فصحى + معنى عامي",
            "verdict": "الشاهد بضبطه ومعناه بالعامية"}


def match_question_language(stem: str) -> dict:
    """تبديل اللغة حسب نص السؤال الامتحاني (البند ١٥٣٣)."""
    body = str(stem or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش سؤال"}
    colloquial = [w for w in ("يعني", "كده", "مش", "عشان") if w in body]
    if colloquial:
        return {"ok": True, "register": "عامية", "answer_register": "فصحى",
                "verdict": "السؤال عامي — الشرح عامي والإجابة فصحى"}
    return {"ok": True, "register": "فصحى", "answer_register": "فصحى",
            "verdict": "السؤال فصيح — الشرح والإجابة فصحى"}


def matn_register(text: str) -> dict:
    """فصحى المتون والشواهد مقابل عامية الربط (البند ١٥٣٤)."""
    body = str(text or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش نص"}
    return {"ok": True, "matn": body, "link_register": "عامية",
            "rule": "المتن والشاهد بلفظه، والربط بينهم بالعامية",
            "verdict": "المتن بلفظه والربط بالعامية"}


def diagnose_then_correct(diagnosis: str, correction: str) -> dict:
    """عامية تشخيص الخطأ وفصحى التصحيح (البند ١٥٣٥)."""
    d = str(diagnosis or "").strip()
    c = str(correction or "").strip()
    if not d or not c:
        return {"ok": False, "verdict": "محتاج التشخيص والتصحيح"}
    harsh = [w for w in ("مش فاهم", "غلط فاضح", "إهمال") if w in d]
    if harsh:
        return {"ok": False, "blocked": True,
                "verdict": "التشخيص فيه لوم — يتقال بهدوء"}
    return {"ok": True, "text": f"إيه اللي حصل: {d}\nالصح: {c}",
            "diagnosis_register": "عامية", "correction_register": "فصحى",
            "verdict": "التشخيص بالعامية والتصحيح بالفصحى"}

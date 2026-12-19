"""قراءة النص الطويل: تقسيمه بفكرة فرعية، المفردات السياقية، تحليل المتن الشرعي، تتبع القيود، النص
متعدد الآراء، إعادة الصياغة بكلمات الطالب، فصل الشرح عن المتن، الكلمة المفتاحية، الحوار التصاعدي،
تطبيق القاعدة على جملة جديدة، والتلخيص بعد إثبات الفهم.

بنود دفعة ١٧ جيميناي (high): ٢١٢٤–٢١٥٠.
"""
from __future__ import annotations

import re

COMMANDS = {
    "/اقسم": "تقسيم",
    "/مفردات": "مفردات",
    "/حلل_شرعي": "تحليل شرعي",
    "/قيود": "قيود",
    "/آراء": "آراء",
    "/اعد_صياغة": "إعادة صياغة",
    "/فصل_الشرح": "فصل الشرح",
    "/مفترق": "كلمة مفترق",
    "/حوار_نص": "حوار تصاعدي",
    "/طبق_القاعدة": "تطبيق قاعدة",
    "/لخص_بعد_فهم": "تلخيص بعد فهم",
}

SHARIA_PARTS = ("الحكم", "العلة", "الدليل")

CONDITION_WORDS = ("إذا", "إن", "بشرط", "إلا", "ما لم", "حين", "عند")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def _int(value, label: str, minimum: int = 1) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} غير صالح")
    if n < minimum:
        raise ValueError(f"{label} غير صالح")
    return n


def command(text: str) -> dict:
    """أوامر القراءة تُحوَّل إلى وضع واضح."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "لا نص بلا أمر"}
    for c, mode in COMMANDS.items():
        if _norm(c) in _norm(t):
            return {"ok": True, "command": c, "mode": mode}
    return {"ok": False, "reason": "أمر غير معروف"}


def split_passage(text: str, parts) -> dict:
    """٢١٢٤: فقرات مرقمة، وسؤال استيعاب واحد بعد كل جزء."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "التقسيم يحتاج نصًا"}
    try:
        n = _int(parts, "عدد أجزاء")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    words = t.split()
    if n > len(words):
        return {"ok": False, "reason": "أجزاء أكثر من الكلمات"}
    size = -(-len(words) // n)
    chunks = [" ".join(words[i:i + size]) for i in range(0, len(words), size)]
    return {"ok": True, "chunks": chunks, "numbered": True,
            "question_after_each": True}


def contextual_vocabulary(paragraph: str, words: list) -> dict:
    """٢١٢٥: دلالة الكلمة داخل الجملة، ثم سؤال الطالب قبل الشرح."""
    p = str(paragraph or "").strip()
    if not p:
        return {"ok": False, "reason": "المفردات تحتاج فقرة"}
    picked = [str(w).strip() for w in (words or []) if str(w).strip()]
    if not picked:
        return {"ok": False, "reason": "لا كلمات محددة"}
    present = [w for w in picked if _norm(w) in _norm(p)]
    return {"ok": True, "in_context": present, "missing": [w for w in picked if w not in present],
            "ask_before_explain": True}


def sharia_analysis(text: str, extract_first: str = "العلة") -> dict:
    """٢١٢٧: خانات الحكم والعلة والدليل، ويُطلب من الطالب الاستخراج أولًا."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "التحليل يحتاج نصًا شرعيًا"}
    if extract_first not in SHARIA_PARTS:
        return {"ok": False, "reason": "خانة غير معروفة", "part": extract_first}
    return {"ok": True, "text": t, "boxes": list(SHARIA_PARTS),
            "student_extracts_first": extract_first}


def conditions_track(phrase: str) -> dict:
    """٢١٢٨: القيود والاستثناءات تُبرز، ويُسأل عن أثر سقوط القيد."""
    p = str(phrase or "").strip()
    if not p:
        return {"ok": False, "reason": "التتبع يحتاج عبارة"}
    found = [w for w in CONDITION_WORDS if _norm(w) in _norm(p)]
    return {"ok": True, "conditions": found, "highlight": True,
            "ask_if_dropped": True}


def opinions_view(text: str) -> dict:
    """٢١٣١: كل رأي على حدة، وسؤال عن موقف الكاتب منه."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "العرض يحتاج نصًا"}
    return {"ok": True, "text": t, "one_view_at_a_time": True,
            "ask_author_position": True}


def rephrase_training(paragraph: str, student_wording: str = "") -> dict:
    """٢١٣٥: شرح بكلمات الطالب ثم مقارنة بالمعنى الأصلي."""
    p = str(paragraph or "").strip()
    if not p:
        return {"ok": False, "reason": "التدريب يحتاج فقرة"}
    return {"ok": True, "paragraph": p,
            "student_wording": str(student_wording or "").strip() or None,
            "compare_with_original": True}


def separate_commentary(text: str, original: str, commentary: str) -> dict:
    """٢١٣٧: الأصل مفصول عن الشرح بعلامات واضحة."""
    if not str(original or "").strip() or not str(commentary or "").strip():
        return {"ok": False, "reason": "الفصل يحتاج الأصل والشرح"}
    return {"ok": True, "original": str(original).strip(),
            "commentary": str(commentary).strip(),
            "marked": True, "ask_addition": True}


def pivotal_word(sentence: str, word: str) -> dict:
    """٢١٣٩: الكلمة التي تغيّر المعنى، وأثر حذفها."""
    s = str(sentence or "").strip()
    if not s:
        return {"ok": False, "reason": "الفحص يحتاج جملة"}
    w = str(word or "").strip()
    if not w:
        return {"ok": False, "reason": "الفحص يحتاج كلمة"}
    if _norm(w) not in _norm(s):
        return {"ok": False, "reason": "الكلمة غير موجودة في الجملة"}
    return {"ok": True, "word": w, "ask_effect_of_removal": True}


def escalating_dialogue(text: str, chunks=3, questions=2) -> dict:
    """٢١٤٠: ثلاث فقرات وسؤالان متدرجان قبل الجزء التالي."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "الحوار يحتاج نصًا"}
    try:
        c = _int(chunks, "فقرات")
        q = _int(questions, "أسئلة")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    return {"ok": True, "chunks": c, "questions": q,
            "open_next_after_answers": True}


def apply_rule(text: str, rule: str = "", student_sentence: str = "") -> dict:
    """٢١٤٨: القاعدة تُستخرج ثم تُطبَّق على جملة جديدة من النص."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "التطبيق يحتاج نصًا"}
    return {"ok": True, "rule": str(rule or "").strip() or None,
            "student_sentence": str(student_sentence or "").strip() or None,
            "ask_application": True}


def summary_after_understanding(text: str, answers: list = None, summary: str = "") -> dict:
    """٢١٥٠: لا تلخيص قبل إجابة سؤالين من النص."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "التلخيص يحتاج نصًا"}
    given = [str(a).strip() for a in (answers or []) if str(a).strip()]
    if len(given) < 2:
        return {"ok": False, "reason": "التلخيص يحتاج إجابتين أولًا",
                "answers": len(given)}
    return {"ok": True, "answers": given,
            "summary": str(summary or "").strip() or "خلاصة في جملة واحدة"}

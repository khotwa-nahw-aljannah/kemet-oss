"""التصحيح اللغوي بلطف: الجواب كامل أولًا ثم ملاحظة في آخر الرد، الهمزات بالنطق، التاء المربوطة
والهاء عند الوقف والوصل، تصحيح الخطأ المؤثر في المعنى وحده، التصحيح كاقتراح تحسين، ضبط الإعراب
مع تشجيع المحاولة، ترك العامية المقصودة، تقدير المحاولة قبل التصحيح، عرض الصياغتين جنبًا إلى
جنب، تأجيل الملاحظة أثناء الحل، القاعدة في جملة واحدة، ونبرة الفرع الأزهري.

بنود دفعة ١٣ جيميناي (high): ١٦٣٩–١٦٥٩.
"""
from __future__ import annotations

import re

ERROR_KINDS = {"مؤثر": "يغيّر المعنى", "عابر": "زلة عابرة"}

BRANCH_TONES = {
    "أصول الدين": "لغة دقيقة بمصطلح عقدي واضح ورفق في عرض الشبهة",
    "اللغة العربية": "ضبط نحوي وصرفي بالمصطلح المقرر مع مثال إعرابي",
    "العلوم الشرعية": "حكم ودليل بلغة فقهية مقررة بلا تعقيد",
    "المنطق": "حدود وتقسيمات مرتبة بلا حشو",
}

DIALECT_HINTS = ("مش", "عشان", "زي", "كده", "بتاع", "دلوقتي", "خالص", "أوي", "حاجة")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def answer_first(answer: str, note: str = "") -> dict:
    """١٦٣٩/١٦٤٦: الإجابة كاملة، والملاحظة اللغوية في سطر أخير منفصل."""
    if not str(answer or "").strip():
        return {"ok": False, "reason": "لا إجابة بلا نص"}
    out = {"ok": True, "answer": str(answer).strip(), "note_position": "آخر الرد"}
    n = str(note or "").strip()
    if n:
        out["note"] = n
        out["text"] = f"{str(answer).strip()}\n\nملاحظة لغوية: {n}"
    else:
        out["text"] = str(answer).strip()
    return out


def hamza_note(word: str, correct: str, pronunciation: str) -> dict:
    """١٦٤٠: سبب الكتابة يُوضح عبر نطق الكلمة لا بقاعدة جافة."""
    if not str(word or "").strip() or not str(correct or "").strip():
        return {"ok": False, "reason": "ملاحظة الهمزة تحتاج الكلمة وصوابها"}
    if not str(pronunciation or "").strip():
        return {"ok": False, "reason": "التوضيح يحتاج نطق الكلمة"}
    return {"ok": True, "kind": "همزة", "word": str(word).strip(),
            "correct": str(correct).strip(), "pronunciation": str(pronunciation).strip(),
            "text": f"الكتابة الأدق: {str(correct).strip()}، لأننا بننطقها {str(pronunciation).strip()}"}


def taa_vs_haa(word: str, correct: str, waqf: str, wasl: str) -> dict:
    """١٦٤١: الفرق يظهر بالنطق عند الوقف وعند الوصل."""
    if not str(word or "").strip() or not str(correct or "").strip():
        return {"ok": False, "reason": "الملاحظة تحتاج الكلمة وصوابها"}
    if not str(waqf or "").strip() or not str(wasl or "").strip():
        return {"ok": False, "reason": "التوضيح يحتاج نطق الوقف والوصل"}
    return {"ok": True, "kind": "تاء مربوطة/هاء", "word": str(word).strip(),
            "correct": str(correct).strip(), "waqf": str(waqf).strip(), "wasl": str(wasl).strip(),
            "text": (f"الكتابة الأدق: {str(correct).strip()}. لو وقفت عليها تقول "
                     f"{str(waqf).strip()}، ولو وصلتها تقول {str(wasl).strip()}")}


def classify_error(kind: str) -> dict:
    """١٦٤٢: الخطأ المؤثر في المعنى يُصحح، والزلة العابرة تُتجاوز في الدردشة."""
    k = str(kind or "").strip()
    if not k:
        return {"ok": False, "reason": "لا خطأ بلا نوع"}
    if k not in ERROR_KINDS:
        return {"ok": False, "reason": "نوع خطأ غير معروف", "kind": k}
    correct_now = k == "مؤثر"
    return {"ok": True, "kind": k, "meaning": ERROR_KINDS[k],
            "correct_now": correct_now, "skip": not correct_now}


def suggest_better(original: str, better: str) -> dict:
    """١٦٤٣: الصياغة الأدق تُعرض اقتراحًا لا حكمًا بالخطأ."""
    if not str(original or "").strip() or not str(better or "").strip():
        return {"ok": False, "reason": "الاقتراح يحتاج الصياغتين"}
    if _norm(original) == _norm(better):
        return {"ok": False, "reason": "لا فرق بين الصياغتين"}
    return {"ok": True, "tone": "اقتراح", "text": f"الكتابة الأدق: {str(better).strip()}",
            "forbidden_wording": "عندك خطأ"}


def irab_correction(student: str, correct: str, reason: str, praise: str = "") -> dict:
    """١٦٤٥: الحركة الصحيحة وسببها بهدوء مع الحفاظ على تشجيع المحاولة."""
    if not str(student or "").strip() or not str(correct or "").strip():
        return {"ok": False, "reason": "التصحيح يحتاج إجابة الطالب والصواب"}
    if not str(reason or "").strip():
        return {"ok": False, "reason": "التصحيح يحتاج سبب الحركة"}
    out = {"ok": True, "kind": "ضبط إعرابي", "student": str(student).strip(),
           "correct": str(correct).strip(), "reason": str(reason).strip()}
    if str(praise or "").strip():
        out["praise"] = str(praise).strip()
    out["keeps_encouragement"] = bool(out.get("praise"))
    return out


def is_dialect_word(word: str, dialect_words: list = None) -> dict:
    """١٦٤٧: العامية المقصودة لا تُعد خطأً إملائيًا في الدردشة."""
    w = str(word or "").strip()
    if not w:
        return {"ok": False, "reason": "لا كلمة بلا نص"}
    known = [str(x).strip() for x in (dialect_words or []) if str(x).strip()] or list(DIALECT_HINTS)
    dialect = any(_norm(x) == _norm(w) for x in known)
    return {"ok": True, "word": w, "dialect": dialect, "correct_it": not dialect}


def praise_then_correct(praise: str, correction: str) -> dict:
    """١٦٤٩: تقدير وضوح الفكرة أولًا، ثم التعديل اللغوي."""
    if not str(praise or "").strip() or not str(correction or "").strip():
        return {"ok": False, "reason": "التصحيح يحتاج تقديرًا قبله"}
    return {"ok": True, "text": f"{str(praise).strip()} {str(correction).strip()}",
            "order": ["تقدير", "تصحيح"]}


def side_by_side(student: str, revised: str, changed: str) -> dict:
    """١٦٥٣: صياغة الطالب والصياغة المنقحة معًا، والكلمة المتغيرة بارزة."""
    if not str(student or "").strip() or not str(revised or "").strip():
        return {"ok": False, "reason": "المقارنة تحتاج الصياغتين"}
    c = str(changed or "").strip()
    if c and _norm(c) not in _norm(revised):
        return {"ok": False, "reason": "الكلمة المتغيرة غير موجودة في الصياغة المنقحة"}
    return {"ok": True, "student": str(student).strip(), "revised": str(revised).strip(),
            "changed": c, "layout": "جنبًا إلى جنب"}


def should_defer(in_progress: bool) -> dict:
    """١٦٥٥: أثناء حل المسألة تُؤجل الملاحظة اللغوية ولا تُقطع المحاولة."""
    busy = bool(in_progress)
    return {"ok": True, "defer": busy, "when": "بعد انتهاء الحل" if busy else "الآن"}


def one_line_rule(rule: str) -> dict:
    """١٦٥٧: القاعدة في جملة واحدة قصيرة ومباشرة."""
    r = str(rule or "").strip()
    if not r:
        return {"ok": False, "reason": "لا قاعدة بلا نص"}
    endings = len(re.findall(r"[.؟!]\s|[.؟!]$", r))
    if endings > 1 or "\n" in r:
        return {"ok": False, "reason": "القاعدة أطول من جملة واحدة"}
    if len(r.split()) > 20:
        return {"ok": False, "reason": "القاعدة أطول من أن تُقرأ في لمحة"}
    return {"ok": True, "rule": r, "sentences": 1}


def branch_tone(branch: str) -> dict:
    """١٦٥٩: نبرة الشرح ومصطلحه يتبعان الفرع الأزهري."""
    b = str(branch or "").strip()
    if not b:
        return {"ok": False, "reason": "لا فرع بلا اسم"}
    if b not in BRANCH_TONES:
        return {"ok": False, "reason": "فرع غير معروف", "branch": b}
    return {"ok": True, "branch": b, "tone": BRANCH_TONES[b]}

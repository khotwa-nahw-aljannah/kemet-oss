"""الاستجابة لطلب «وضّح أكتر»: تفكيك السبب والنتيجة، مثال إضافي مختلف، خطوات مرقمة، توضيح
الكلمة المبهمة وحدها، ربط بسؤال امتحاني، تدرج في الصعوبة، تغيير الزاوية عند تكرار الطلب،
تلخيص الفروق فقط، وصياغة الفكرة مرتين: مباشرة وتشبيهية، مبسطة ودقيقة، حوارية ومنهجية.

بنود دفعة ١٣ جيميناي (high): ١٦١٩–١٦٣٥.
"""
from __future__ import annotations

import re

CLARIFY_MARKERS = (
    "وضح اكتر", "وضح لي اكتر", "وضح اكثر", "فهمني اكتر", "فهمني اكثر",
    "مش فاهم", "مش واضح", "بسطها", "وضح", "اشرح اكتر", "مش استوعبت",
)

MODES = ("سبب ونتيجة", "مثال إضافي", "خطوات مرقمة", "كلمة مبهمة",
         "ربط بسؤال امتحاني", "تدرج في الصعوبة", "تلخيص الفروق")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def detect_clarify_request(text: str) -> dict:
    """يرصد طلب التوضيح مهما صيغته."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "لا رسالة بلا نص"}
    hit = [m for m in CLARIFY_MARKERS if _norm(m) in _norm(t)]
    return {"ok": True, "clarify": bool(hit), "matched": hit}


def dual_style(idea: str, direct: str, analogy: str) -> dict:
    """١٦١٩: الفكرة مرة بجملة مباشرة، ومرة بتشبيه مألوف."""
    if not str(idea or "").strip():
        return {"ok": False, "reason": "لا فكرة بلا نص"}
    if not str(direct or "").strip() or not str(analogy or "").strip():
        return {"ok": False, "reason": "الصياغتان مطلوبتان"}
    return {"ok": True, "idea": str(idea).strip(),
            "direct": str(direct).strip(), "analogy": str(analogy).strip(),
            "styles": ["مباشر", "تشبيهي"]}


def cause_and_effect(idea: str, cause: str, steps: list, result: str) -> dict:
    """١٦٢١: سبب واضح، وخطوات حدوث، ونتيجة مترتبة."""
    if not str(idea or "").strip() or not str(cause or "").strip() or not str(result or "").strip():
        return {"ok": False, "reason": "التفكيك يحتاج سببًا ونتيجة"}
    clean = [str(s).strip() for s in (steps or []) if str(s).strip()]
    if not clean:
        return {"ok": False, "reason": "لا خطوات حدوث"}
    return {"ok": True, "mode": "سبب ونتيجة", "idea": str(idea).strip(),
            "cause": str(cause).strip(), "steps": clean, "result": str(result).strip(),
            "text": f"السبب: {str(cause).strip()}\n" +
                    "\n".join(f"{n}. {s}" for n, s in enumerate(clean, 1)) +
                    f"\nالنتيجة: {str(result).strip()}"}


def extra_example(first_example: str, new_example: str) -> dict:
    """١٦٢٢: مثال ثانٍ مختلف التفاصيل يطبّق الفكرة نفسها."""
    if not str(first_example or "").strip():
        return {"ok": False, "reason": "لا مثال أول يُبنى عليه"}
    if not str(new_example or "").strip():
        return {"ok": False, "reason": "المثال الإضافي مفقود"}
    if _norm(first_example) == _norm(new_example):
        return {"ok": False, "reason": "نفس المثال لا يضيف شيئًا"}
    return {"ok": True, "mode": "مثال إضافي", "first": str(first_example).strip(),
            "new": str(new_example).strip(), "differs": True}


def simple_and_precise(idea: str, simple: str, precise: str) -> dict:
    """١٦٢٣: صياغة سهلة جدًا، ثم صياغة بدقة المقرر."""
    if not str(idea or "").strip():
        return {"ok": False, "reason": "لا فكرة بلا نص"}
    if not str(simple or "").strip() or not str(precise or "").strip():
        return {"ok": False, "reason": "الصياغتان مطلوبتان"}
    return {"ok": True, "idea": str(idea).strip(), "simple": str(simple).strip(),
            "precise": str(precise).strip(), "styles": ["مبسّط", "اصطلاحي دقيق"]}


def numbered_steps(idea: str, steps: list) -> dict:
    """١٦٢٤: الفكرة المركبة تُعرض في خطوات مرقمة، كل خطوة فكرة واحدة."""
    if not str(idea or "").strip():
        return {"ok": False, "reason": "لا فكرة بلا نص"}
    clean = [str(s).strip() for s in (steps or []) if str(s).strip()]
    if len(clean) < 2:
        return {"ok": False, "reason": "التقسيم يحتاج خطوتين على الأقل"}
    long = [s for s in clean if len(s.split()) > 20]
    if long:
        return {"ok": False, "reason": "خطوة أطول من أن تُقرأ كخطوة", "long": long}
    return {"ok": True, "mode": "خطوات مرقمة", "idea": str(idea).strip(), "steps": clean,
            "text": "\n".join(f"{n}. {s}" for n, s in enumerate(clean, 1))}


def ambiguous_word(previous_answer: str, word: str, explanation: str) -> dict:
    """١٦٢٦: التوضيح يخص الكلمة المبهمة وحدها، لا إعادة الرد كاملًا."""
    if not str(previous_answer or "").strip():
        return {"ok": False, "reason": "لا رد سابق لتحديد المبهم فيه"}
    w = str(word or "").strip()
    if not w:
        return {"ok": False, "reason": "لا كلمة محددة"}
    if _norm(w) not in _norm(previous_answer):
        return {"ok": False, "reason": "الكلمة غير موجودة في الرد السابق", "word": w}
    if not str(explanation or "").strip():
        return {"ok": False, "reason": "لا توضيح للكلمة"}
    return {"ok": True, "mode": "كلمة مبهمة", "word": w,
            "text": f"{w}: {str(explanation).strip()}", "scope": "الكلمة فقط"}


def tie_to_exam(idea: str, exam_question: str) -> dict:
    """١٦٢٨: الفكرة تُوضح ثم تُرى في صيغة سؤال تدريبي."""
    if not str(idea or "").strip() or not str(exam_question or "").strip():
        return {"ok": False, "reason": "الربط يحتاج الفكرة والسؤال"}
    return {"ok": True, "mode": "ربط بسؤال امتحاني", "idea": str(idea).strip(),
            "question": str(exam_question).strip(),
            "text": f"{str(idea).strip()}\nفي الامتحان: {str(exam_question).strip()}"}


def graded(idea: str, easy: str, deeper: str) -> dict:
    """١٦٣٠: من أبسط صورة إلى الصورة الأعمق."""
    if not str(idea or "").strip():
        return {"ok": False, "reason": "لا فكرة بلا نص"}
    if not str(easy or "").strip() or not str(deeper or "").strip():
        return {"ok": False, "reason": "التدرج يحتاج درجتين"}
    if _norm(easy) == _norm(deeper):
        return {"ok": False, "reason": "لا تدرج بين درجتين متطابقتين"}
    return {"ok": True, "mode": "تدرج في الصعوبة", "idea": str(idea).strip(),
            "ladder": [str(easy).strip(), str(deeper).strip()]}


def repeat_clarify(attempt_count, previous_modes: list, new_mode: str) -> dict:
    """١٦٣٢: التكرار يعني أن الأسلوب السابق فشل، فتُغيَّر الزاوية كليًا."""
    try:
        count = int(attempt_count)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد المحاولات غير صالح"}
    m = str(new_mode or "").strip()
    if m not in MODES:
        return {"ok": False, "reason": "أسلوب غير معروف", "mode": m}
    prev = [str(x).strip() for x in (previous_modes or []) if str(x).strip()]
    if count >= 2 and m in prev:
        return {"ok": False, "reason": "زاوية مكررة بعد فشلها", "mode": m}
    return {"ok": True, "mode": m, "attempt": count,
            "change_angle": count >= 2, "must_use_example_or_analogy": count >= 2}


def differences_only(points: dict) -> dict:
    """١٦٣٤: الفروق الفاصلة في جمل قصيرة بدل إعادة كل شيء."""
    if not isinstance(points, dict) or len(points) < 2:
        return {"ok": False, "reason": "التلخيص يحتاج نقطتين على الأقل"}
    lines = []
    for name, diff in points.items():
        d = str(diff or "").strip()
        if not d:
            return {"ok": False, "reason": "نقطة بلا فارق", "point": name}
        lines.append(f"{str(name).strip()}: {d}")
    return {"ok": True, "mode": "تلخيص الفروق", "lines": lines, "text": "\n".join(lines)}


def dialogue_and_curriculum(idea: str, dialogue: str, curriculum: str) -> dict:
    """١٦٣٥: لغة حوارية قريبة، ثم لغة منهجية منضبطة."""
    if not str(idea or "").strip():
        return {"ok": False, "reason": "لا فكرة بلا نص"}
    if not str(dialogue or "").strip() or not str(curriculum or "").strip():
        return {"ok": False, "reason": "الصياغتان مطلوبتان"}
    return {"ok": True, "idea": str(idea).strip(), "dialogue": str(dialogue).strip(),
            "curriculum": str(curriculum).strip(), "styles": ["حواري", "منهجي"]}

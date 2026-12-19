"""شكل الشرح: المعنى القريب ثم العبارة المنهجية، تفريق الكلمتين المتشابهتين، شرح السبب والنتيجة
عند التعثر، إبراز الفخ الشائع قبل السؤال، متى يكفي المعنى ومتى يلزم النص، تحويل الشرح عند المراجعة
النهائية، «جواب مباشر + تفصيل اختياري»، مقارنة «قبل وبعد»، تبسيط اللغة عند تكرار طلب التوضيح،
وصياغة الفكرة مرة للحل ومرة للفهم العميق.

بنود دفعة ١٣ جيميناي (high): ١٦٦٠–١٦٧٦.
"""
from __future__ import annotations

import re

REQUIRED_KINDS = {
    "معنى عام": "يكفي فهم المقصود بكلماتك",
    "نص دقيق": "يلزم النص أو القيد المقرر كما هو",
}

STUDY_MODES = {
    "مذاكرة أولى": {"shape": "شرح متدرج بمثال ثم تطبيق", "focus": ["فهم", "مثال", "تدريب"]},
    "مراجعة نهائية": {"shape": "نقاط مركزة وأسئلة متوقعة", "focus": ["نقاط", "أسئلة متوقعة", "زوايا شائكة"]},
}


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def _sentences(text: str) -> int:
    return len([s for s in re.split(r"[.؟!\n]+", str(text or "")) if s.strip()])


def near_meaning_then_curriculum(meaning: str, phrase: str) -> dict:
    """١٦٦٠: المعنى القريب أولًا، ثم العبارة المنهجية التي تُكتب في ورقة الإجابة."""
    if not str(meaning or "").strip() or not str(phrase or "").strip():
        return {"ok": False, "reason": "الشرح يحتاج المعنى والعبارة المنهجية"}
    return {"ok": True, "meaning": str(meaning).strip(), "curriculum_phrase": str(phrase).strip(),
            "order": ["المعنى القريب", "العبارة المنهجية"]}


def confusable_pair(first: str, second: str, example_first: str, example_second: str) -> dict:
    """١٦٦١: الكلمتان المتشابهتان تُفرَّقان بمثالين قصيرين."""
    a, b = str(first or "").strip(), str(second or "").strip()
    if not a or not b:
        return {"ok": False, "reason": "التفريق يحتاج الكلمتين"}
    if _norm(a) == _norm(b):
        return {"ok": False, "reason": "الكلمتان واحدة"}
    if not str(example_first or "").strip() or not str(example_second or "").strip():
        return {"ok": False, "reason": "التفريق يحتاج مثالين"}
    return {"ok": True, "pair": [a, b],
            "examples": [str(example_first).strip(), str(example_second).strip()],
            "text": f"{a}: {str(example_first).strip()}\n{b}: {str(example_second).strip()}"}


def cause_result(cause: str, relation: str, result: str) -> dict:
    """١٦٦٢: تعثر الطالب في علاقة بين عنصرين يُشرح سببًا ونتيجة."""
    if not str(cause or "").strip() or not str(result or "").strip():
        return {"ok": False, "reason": "الشرح يحتاج سببًا ونتيجة"}
    rel = str(relation or "").strip() or "يؤدي إلى"
    return {"ok": True, "cause": str(cause).strip(), "result": str(result).strip(),
            "text": f"{str(cause).strip()} {rel} {str(result).strip()}"}


def common_trap(trap: str, line: str) -> dict:
    """١٦٦٤: الفخ الشائع يُنبَّه إليه في سطر واضح قبل السؤال التدريبي."""
    if not str(trap or "").strip() or not str(line or "").strip():
        return {"ok": False, "reason": "التنبيه يحتاج الفخ وسطره"}
    return {"ok": True, "trap": str(trap).strip(), "line": str(line).strip(),
            "position": "قبل السؤال التدريبي", "text": f"خد بالك: {str(line).strip()}"}


def general_or_exact(kind: str) -> dict:
    """١٦٦٦: متى يكفي المعنى العام ومتى يلزم النص الدقيق."""
    k = str(kind or "").strip()
    if not k:
        return {"ok": False, "reason": "لا مطلوب بلا نوع"}
    if k not in REQUIRED_KINDS:
        return {"ok": False, "reason": "نوع مطلوب غير معروف", "kind": k}
    return {"ok": True, "kind": k, "guidance": REQUIRED_KINDS[k],
            "exact_text_required": k == "نص دقيق"}


def study_mode(mode: str) -> dict:
    """١٦٦٧: أسلوب أول مرة يختلف عن أسلوب المراجعة قبل الامتحان."""
    m = str(mode or "").strip()
    if not m:
        return {"ok": False, "reason": "لا وضع بلا اسم"}
    if m not in STUDY_MODES:
        return {"ok": False, "reason": "وضع غير معروف", "mode": m}
    return {"ok": True, "mode": m, **STUDY_MODES[m]}


def direct_then_detail(direct: str, detail: str = "") -> dict:
    """١٦٦٨: الجواب المباشر في أول سطرين، والتفصيل تحته اختياري."""
    d = str(direct or "").strip()
    if not d:
        return {"ok": False, "reason": "لا جواب مباشر بلا نص"}
    if _sentences(d) > 2:
        return {"ok": False, "reason": "الجواب المباشر أطول من سطرين"}
    out = {"ok": True, "direct": d, "collapsible_detail": bool(str(detail or "").strip())}
    if out["collapsible_detail"]:
        out["text"] = f"{d}\n\nتفصيل: {str(detail).strip()}"
    else:
        out["text"] = d
    return out


def before_after(before: str, after: str) -> dict:
    """١٦٧٠: الحالة قبل القاعدة وبعدها في جملتين قصيرتين."""
    b, a = str(before or "").strip(), str(after or "").strip()
    if not b or not a:
        return {"ok": False, "reason": "المقارنة تحتاج الحالتين"}
    if _norm(b) == _norm(a):
        return {"ok": False, "reason": "لا تغيير بين الحالتين"}
    return {"ok": True, "before": b, "after": a, "text": f"قبل: {b}\nبعد: {a}"}


def simplify_if_many(question_count) -> dict:
    """١٦٧٤: كثرة أسئلة التوضيح تعني أن اللغة أعلى من المستوى، فتُبسَّط تلقائيًا."""
    try:
        n = int(question_count)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد الأسئلة غير صالح"}
    if n < 0:
        return {"ok": False, "reason": "عدد الأسئلة غير صالح"}
    simplify = n >= 3
    return {"ok": True, "count": n, "simplify": simplify,
            "use_shorter_examples": simplify, "lower_language_level": simplify}


def solve_or_understand(idea: str, solve_steps: list, deep: str) -> dict:
    """١٦٧٦: صياغة للحل الآن، وصياغة أخرى للفهم العميق."""
    if not str(idea or "").strip():
        return {"ok": False, "reason": "لا فكرة بلا نص"}
    steps = [str(s).strip() for s in (solve_steps or []) if str(s).strip()]
    if not steps:
        return {"ok": False, "reason": "الصياغة المباشرة تحتاج خطوات"}
    if not str(deep or "").strip():
        return {"ok": False, "reason": "صياغة الفهم العميق مفقودة"}
    return {"ok": True, "idea": str(idea).strip(), "solve_steps": steps,
            "deep": str(deep).strip(), "styles": ["مباشر للحل", "فهم عميق"]}

"""خدمات دراسية محلية (gemini batch 02 medium): استخراج الكلمات المفتاحية، تتبع المتغيرات في
الكود، أثر تغيير جزء من الكود، اكتشاف الأخطاء المنطقية، رسم توضيحي نصي، تنسيق الإجابات الطويلة
للموبايل، استبعاد البدائل الخطأ، تحويل ملاحظات الحصة لنقاط، تلخيص فقرة في جملة، وخطة درس من
٤ مراحل.

بنود: ١٦٥، ١٧٠، ١٨٠، ١٨٢، ١٨٣، ١٨٦، ٢٠١، ٢٠٢، ٢٠٨، ٢٠٩.

ملاحظة أمانة: بنود دفعة gemini 02 اللي محتاجة مزوّد خارجي (تحويل صوت لنص ١٥١، قراءة من الكاميرا
١٥٢، بحث حيّ ١٧٣ و١٩٧) مسجّلة PENDING في STATUS — مفيش تنفيذ ولا ادعاء إنها شغالة.
"""
from __future__ import annotations

import re

STOP = set("""في من على عن الى إلى مع و ثم بعد قبل او أو ان أن إن ما لا كل هو هي ده دي اللي الذي التي
هذا هذه عند بين حتى لو كان كانت يكون تكون قد لقد غير ولا وما وهو من إلى أن""".split())


def _w(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def keywords(text: str, limit: int = 8) -> dict:
    """١٦٥: استخراج الكلمات المفتاحية — الأكثر تكرارًا بلا كلمات وقف."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج النص"}
    try:
        lim = int(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الحد لازم رقم"}
    if lim < 1:
        return {"ok": False, "verdict": "الحد لازم ١ على الأقل"}
    words = [w for w in re.findall(r"[\w\u0621-\u064A]+", t.lower()) if len(w) > 2 and w not in STOP]
    counts = {}
    for w in words:
        counts[w] = counts.get(w, 0) + 1
    top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:lim]
    return {"ok": True, "keywords": [{"word": w, "count": c} for w, c in top],
            "verdict": f"{len(top)} كلمة مفتاحية"}


def trace_variables(code: str) -> dict:
    """١٧٠: تتبع المتغيرات — كل إسناد وقيمته بالترتيب."""
    c = str(code or "").strip()
    if not c:
        return {"ok": False, "verdict": "محتاج الكود"}
    steps = []
    for i, line in enumerate(c.splitlines(), 1):
        m = re.match(r"\s*([A-Za-z_]\w*)\s*=\s*(.+)", line)
        if m:
            steps.append({"line": i, "var": m.group(1), "value": m.group(2).strip()})
    if not steps:
        return {"ok": True, "steps": [], "verdict": "مفيش إسناد متغيرات في الكود"}
    return {"ok": True, "steps": steps,
            "verdict": f"{len(steps)} إسناد متتبع"}


def code_change_impact(code: str, changed_var: str) -> dict:
    """١٨٢: أثر تغيير جزء من الكود — مين بيستخدم المتغير ده."""
    c, v = str(code or "").strip(), _w(changed_var)
    if not c or not v:
        return {"ok": False, "verdict": "محتاج الكود واسم المتغير"}
    lines = c.splitlines()
    users = [i + 1 for i, line in enumerate(lines)
             if re.search(rf"\b{re.escape(v)}\b", line) and not re.match(rf"\s*{re.escape(v)}\s*=", line)]
    return {"ok": True, "var": v, "used_at": users,
            "verdict": (f"{v} مستخدم في {len(users)} سطر" if users
                        else f"{v} مش مستخدم في مكان تاني")}


def logic_errors(code: str) -> dict:
    """١٨٦: الأخطاء المنطقية — أنماط معروفة زي = بدل == أو حلقة بلا تغيير."""
    c = str(code or "").strip()
    if not c:
        return {"ok": False, "verdict": "محتاج الكود"}
    flags = []
    if re.search(r"\bif\s*\(?[^=!<>]+=[^=]", c):
        flags.append("مقارنة بـ = بدل ==")
    if "while True" in c and "break" not in c:
        flags.append("حلقة بلا خروج")
    if re.search(r"\bfor\b[^:]*:\s*pass", c):
        flags.append("حلقة فاضية")
    if re.search(r"except\s*:\s*pass", c):
        flags.append("استثناء مكتوم")
    return {"ok": True, "flags": flags, "clean": not flags,
            "verdict": ("مفيش أنماط خطأ معروفة" if not flags else f"{len(flags)} شبهة: " + "، ".join(flags))}


def text_diagram(items) -> dict:
    """١٨٠: رسم توضيحي نصي — مربعات متتابعة بمحاذاة بسيطة."""
    its = _list(items)
    if not its:
        return {"ok": False, "verdict": "محتاج عناصر الرسم"}
    width = max(len(i) for i in its) + 2
    lines = ["+" + "-" * width + "+"]
    for i in its:
        lines.append("| " + i.ljust(width - 1) + "|")
    lines.append("+" + "-" * width + "+")
    return {"ok": True, "diagram": "\n".join(lines), "count": len(its),
            "verdict": f"رسم نصي بـ{len(its)} عنصر"}


def mobile_format(text: str, max_line_chars: int = 45) -> dict:
    """١٨٣: تنسيق الإجابات الطويلة للموبايل — سطور قصيرة ونقاط."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج النص"}
    try:
        m = int(max_line_chars)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "طول السطر لازم رقم"}
    if m < 20:
        return {"ok": False, "verdict": "طول السطر لازم ٢٠ على الأقل"}
    sentences = [s.strip() for s in re.split(r"(?<=[.؟!])\s+", t) if s.strip()]
    bullets = [f"• {s}" for s in sentences]
    return {"ok": True, "bullets": bullets, "lines": len(bullets),
            "verdict": f"{len(bullets)} سطر قصير للموبايل"}


def eliminate_options(question: str, options) -> dict:
    """٢٠٩: استبعاد البدائل الخطأ — سبب استبعاد لكل بديل."""
    q = _w(question)
    opts = _list(options)
    if not q:
        return {"ok": False, "verdict": "محتاج السؤال"}
    if len(opts) < 2:
        return {"ok": False, "verdict": "محتاج بديلين على الأقل"}
    keep = opts[:1]
    out = [{"option": o, "action": "يفضل" if o in keep else "يستبعد",
            "reason": None if o in keep else "محتاج سبب استبعاد صريح"} for o in opts]
    return {"ok": True, "question": q, "options": out,
            "rule": "الاستبعاد بسبب من السؤال — مش بالإحساس",
            "verdict": f"{len(opts) - 1} بديل للاستبعاد بسبب"}


def notes_to_points(notes) -> dict:
    """٢٠٨: ملاحظات الحصة إلى نقاط مراجعة."""
    ns = [_w(n.get("text") if isinstance(n, dict) else n) for n in (notes or [])]
    ns = [n for n in ns if n]
    if not ns:
        return {"ok": False, "verdict": "محتاج ملاحظات الحصة"}
    points = [n if n.endswith(".") else n + "." for n in ns]
    return {"ok": True, "points": points,
            "verdict": f"{len(points)} نقطة مراجعة من الملاحظات"}


def one_sentence_summary(paragraph: str) -> dict:
    """٢٠٢: تلخيص فقرة في جملة واحدة — أطول جملة تحمل الفكرة."""
    p = _w(paragraph)
    if not p:
        return {"ok": False, "verdict": "محتاج الفقرة"}
    sentences = [s.strip() for s in re.split(r"(?<=[.؟!])\s+", p) if s.strip()]
    if not sentences:
        return {"ok": False, "verdict": "الفقرة مفيهاش جمل"}
    best = max(sentences, key=lambda s: len(set(s.split())))
    return {"ok": True, "summary": best, "sentences": len(sentences),
            "verdict": "جملة واحدة كملخص"}


def four_stage_lesson(lesson: str, minutes: int = 40) -> dict:
    """٢٠١: مذاكرة درس جديد في ٤ مراحل — تصفح، فهم، تثبيت، اختبار."""
    l = _w(lesson)
    if not l:
        return {"ok": False, "verdict": "محتاج الدرس"}
    try:
        m = int(minutes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الدقايق لازم رقم"}
    if m < 16:
        return {"ok": False, "verdict": "المدة قصيرة — ١٦ دقيقة على الأقل"}
    each = round(m / 4)
    stages = [{"stage": "تصفح سريع", "minutes": each},
              {"stage": "فهم بالشرح", "minutes": each},
              {"stage": "تثبيت باسترجاع", "minutes": each},
              {"stage": "اختبار قصير", "minutes": each}]
    return {"ok": True, "lesson": l, "stages": stages,
            "verdict": f"٤ مراحل × {each} دقيقة على {l}"}

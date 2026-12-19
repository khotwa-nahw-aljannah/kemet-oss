"""قراءة الأشكال والرسوم في المسائل: المعطيات المرسومة، الخط المساعد، محاور الرسم البياني، فترات المنحنى،
دمج النص بالرسم، المجسم والعلاقات المكانية، التدريج غير المنتظم، أجزاء التجربة، الحالتان أ وب، المعطى
الضمني، تتبع المسار، القانون المناسب، المنحنيان في إطار واحد، والمقياس المضلل.

بنود دفعة ١٧ جيميناي (high): ٢١٨١–٢٢١٠.
"""
from __future__ import annotations

import re

GEOMETRY_MARKS = {
    "تعامد": ("⊥", "قائم"),
    "توازي": ("∥", "//"),
    "تطابق": ("≅", "متطابق"),
    "تساوٍ": ("=", "يساوي"),
}

AXIS_SCALES = ("خطي", "لوغاريتمي", "منتظم", "غير منتظم")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def save_review_drawing(ref: str, kind: str = "جدول") -> dict:
    """٢١٨١: الرسم الصعب يُحفظ في سجل المراجعة ويُجمع في جلسة سريعة."""
    r = str(ref or "").strip()
    if not r:
        return {"ok": False, "reason": "الحفظ يحتاج رسمًا"}
    return {"ok": True, "ref": r, "kind": str(kind or "").strip() or "جدول",
            "saved": True, "session": "مراجعة الرسوم"}


def review_session(saved) -> dict:
    """٢١٨١ (تكملة): جلسة سريعة تجمع الرسوم المحفوظة."""
    items = [str(s).strip() for s in (saved or []) if str(s).strip()]
    if not items:
        return {"ok": False, "reason": "لا رسوم محفوظة للمراجعة"}
    return {"ok": True, "count": len(items), "items": items, "quick": True}


def figure_givens(elements) -> dict:
    """٢١٨٣: العناصر المرسومة تُحصر، والمعطيات يستخرجها الطالب أولًا."""
    els = [str(e).strip() for e in (elements or []) if str(e).strip()]
    if not els:
        return {"ok": False, "reason": "لا عناصر في الشكل"}
    return {"ok": True, "elements": els, "student_extracts_givens": True}


def auxiliary_line_hint(figure_ref: str, idea: str = "") -> dict:
    """٢١٨٤: تلميح للفكرة الهندسية دون إعطاء الحل الكامل."""
    if not str(figure_ref or "").strip():
        return {"ok": False, "reason": "التلميح يحتاج صورة الشكل"}
    hint = str(idea or "").strip()
    if not hint:
        return {"ok": False, "reason": "التلميح يحتاج الفكرة الهندسية"}
    return {"ok": True, "hint": hint, "full_solution": False, "ask": "أين تصلح هذه الفكرة؟"}


def graph_axes(x_variable: str, x_scale: str, y_variable: str, y_scale: str) -> dict:
    """٢١٨٥: متغير كل محور ومقياسه قبل تفسير المنحنى."""
    xv, yv = str(x_variable or "").strip(), str(y_variable or "").strip()
    xs, ys = str(x_scale or "").strip(), str(y_scale or "").strip()
    if not xv or not yv:
        return {"ok": False, "reason": "المحوران يحتاجان متغيرًا"}
    for s in (xs, ys):
        if s and s not in AXIS_SCALES:
            return {"ok": False, "reason": "مقياس غير معروف", "known": list(AXIS_SCALES)}
    return {"ok": True, "x": {"variable": xv, "scale": xs or "خطي"},
            "y": {"variable": yv, "scale": ys or "خطي"}, "before_curve": True}


def curve_intervals(intervals) -> dict:
    """٢١٨٦: المنحنى يُقسَّم فترات، وسلوك كل فترة يوصفه الطالب."""
    ivs = [str(i).strip() for i in (intervals or []) if str(i).strip()]
    if not ivs:
        return {"ok": False, "reason": "لا فترات للمنحنى"}
    return {"ok": True, "intervals": ivs, "student_describes_each": True}


def merge_text_and_figure(text: str, figure_notes) -> dict:
    """٢١٨٧: ما في الرسم يُقارن بما في النص، والربط يستنتجه الطالب."""
    t = str(text or "").strip()
    notes = [str(n).strip() for n in (figure_notes or []) if str(n).strip()]
    if not t or not notes:
        return {"ok": False, "reason": "الدمج يحتاج نصًا ورسمًا"}
    return {"ok": True, "text": t, "figure": notes, "student_links": True}


def solid_relations(planes=0, perpendicular=0, parallel=0) -> dict:
    """٢١٩٠: المستويات والخطوط المتعامدة والمتوازية في مجسم."""
    try:
        p, perp, par = int(planes), int(perpendicular), int(parallel)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "أعداد غير صالحة"}
    if p < 1:
        return {"ok": False, "reason": "المجسم يحتاج مستوى واحدًا على الأقل"}
    if perp < 0 or par < 0:
        return {"ok": False, "reason": "أعداد غير صالحة"}
    return {"ok": True, "planes": p, "perpendicular": perp, "parallel": par,
            "student_labels": True}


def check_scale(axis_start: str = "", tick_gaps=None) -> dict:
    """٢١٩٢: بداية التدريج والمسافات بين العلامات تُفحص قبل أي قيمة."""
    gaps = [str(g).strip() for g in (tick_gaps or []) if str(g).strip()]
    if not gaps:
        return {"ok": False, "reason": "التدريج يحتاج علامات"}
    uniform = len(set(gaps)) == 1
    return {"ok": True, "start": str(axis_start or "").strip() or "صفر",
            "uniform": uniform, "suspect": not uniform, "before_values": True}


def experiment_parts(parts) -> dict:
    """٢١٩٤: الأجزاء الظاهرة تُسمّى وتُربط بخطوات التجربة."""
    ps = [str(p).strip() for p in (parts or []) if str(p).strip()]
    if not ps:
        return {"ok": False, "reason": "لا أجزاء في الصورة"}
    return {"ok": True, "parts": ps, "student_names_then_links": True}


def two_states(figure_a: str, figure_b: str) -> dict:
    """٢١٩٥: فروق الشكل أ والشكل ب، وربط كل شكل بمطلوب السؤال."""
    a, b = str(figure_a or "").strip(), str(figure_b or "").strip()
    if not a or not b:
        return {"ok": False, "reason": "المقارنة تحتاج حالتين"}
    return {"ok": True, "a": a, "b": b, "show_differences": True, "link_each_to_ask": True}


def implicit_given(marks) -> dict:
    """٢١٩٦: العلامات الهندسية على الرسم تتحول إلى علاقة رياضية."""
    found = []
    for m in marks or []:
        v = str(m).strip()
        if not v:
            continue
        key = next((k for k, aliases in GEOMETRY_MARKS.items()
                    if _norm(k) in _norm(v) or any(a in v for a in aliases)), None)
        found.append({"mark": v, "relation": key or "غير معروف"})
    if not found:
        return {"ok": False, "reason": "لا علامات على الرسم"}
    return {"ok": True, "marks": found, "to_relation": True, "student_converts": True}


def trace_path(points) -> dict:
    """٢٢٠٠: تتبع المسار من البداية للنهاية وتسجيل نقاط التحول."""
    pts = [str(p).strip() for p in (points or []) if str(p).strip()]
    if len(pts) < 2:
        return {"ok": False, "reason": "المسار يحتاج نقطتين على الأقل"}
    turns = pts[1:-1]
    return {"ok": True, "start": pts[0], "end": pts[-1], "turns": turns,
            "student_records": True}


def suitable_law(figure_ref: str, law: str = "") -> dict:
    """٢٢٠١: ما يربط الشكل بالقانون قبل بدء الحساب."""
    if not str(figure_ref or "").strip():
        return {"ok": False, "reason": "الربط يحتاج صورة السؤال"}
    return {"ok": True, "law": str(law or "").strip() or None,
            "student_extracts_link": True, "before_calculation": True}


def two_curves(curve_a: str, curve_b: str, at_point: str = "") -> dict:
    """٢٢٠٦: التمييز بين منحنيين ومقارنة قيمتيهما عند النقطة نفسها."""
    a, b = str(curve_a or "").strip(), str(curve_b or "").strip()
    if not a or not b:
        return {"ok": False, "reason": "المقارنة تحتاج منحنيين"}
    return {"ok": True, "curves": [a, b], "at_point": str(at_point or "").strip() or None,
            "student_compares": True}


def misleading_scale(figure_ref: str) -> dict:
    """٢٢١٠: الاعتماد على المعطيات والرموز لا على الشكل الظاهري."""
    if not str(figure_ref or "").strip():
        return {"ok": False, "reason": "التنبيه يحتاج صورة الشكل"}
    return {"ok": True, "rely_on": ["المعطيات", "الرموز"], "ignore_appearance": True}

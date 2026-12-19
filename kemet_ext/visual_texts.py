"""قراءة الجداول والخرائط والمخططات: سجل أخطاء الفهم، جدول الكتاب إلى أسئلة مقارنة، الخريطة التاريخية
ومحاور التغير، مقارنة خريطتين، تفكيك المخطط إلى مدخلات ومخرجات، مفتاح الخريطة قبل الرموز، رموز المخطط،
استعادة مخطط من الذاكرة الطويلة، والحواشي أسفل الجدول.

بنود دفعة ١٧ جيميناي (high): ٢١٥٣–٢١٧١.
"""
from __future__ import annotations

import re

READING_ERRORS = {
    "خلط_العلة_بالحكم": "خلط العلة بالحكم",
    "إغفال_النفي": "إغفال النفي",
    "خلط_الرأي_بالكاتب": "نسبة الرأي إلى الكاتب",
    "إغفال_الاستثناء": "إغفال الاستثناء",
    "قراءة_جزء_كعكل": "قراءة جزء كأنه النص كله",
}

MAP_ELEMENTS = ("الاتجاهات", "الحدود", "المسطحات", "المدن")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def log_reading_error(error_type: str, note: str = "") -> dict:
    """٢١٥٣: نوع خطأ الفهم يُسجَّل في الذاكرة الطويلة."""
    key = str(error_type or "").strip()
    if not key:
        return {"ok": False, "reason": "السجل يحتاج نوع الخطأ"}
    label = READING_ERRORS.get(key) or READING_ERRORS.get(_norm(key).replace(" ", "_"))
    if not label:
        return {"ok": False, "reason": "نوع خطأ غير معروف", "known": list(READING_ERRORS)}
    return {"ok": True, "error_type": key, "label": label,
            "note": str(note or "").strip() or None, "remember": True}


def table_to_comparisons(columns, criterion: str = "") -> dict:
    """٢١٥٤: أعمدة الجدول تتحول إلى أسئلة مقارنة بين عنصرين وفق معيار."""
    cols = [str(c).strip() for c in (columns or []) if str(c).strip()]
    if len(cols) < 2:
        return {"ok": False, "reason": "المقارنة تحتاج عمودين على الأقل"}
    crit = str(criterion or "").strip()
    questions = [f"قارن بين {cols[0]} و{cols[1]} في {crit or cols[-1]}" for _ in [0]]
    pairs = [(cols[i], cols[j]) for i in range(len(cols)) for j in range(i + 1, len(cols))]
    return {"ok": True, "columns": cols, "criterion": crit or cols[-1],
            "pairs": pairs, "questions": questions}


def historical_map(image_ref: str, event: str = "") -> dict:
    """٢١٥٦: الاتجاهات والحدود أولًا، ثم ربطها بالحدث التاريخي."""
    if not str(image_ref or "").strip():
        return {"ok": False, "reason": "القراءة تحتاج صورة خريطة"}
    return {"ok": True, "image": str(image_ref).strip(), "order": list(MAP_ELEMENTS),
            "event": str(event or "").strip() or None, "link_to_event": True}


def compare_maps(first_ref: str, second_ref: str) -> dict:
    """٢١٥٧: فروق جغرافية وحدودية، وسؤال عن سبب التغير."""
    a, b = str(first_ref or "").strip(), str(second_ref or "").strip()
    if not a or not b:
        return {"ok": False, "reason": "المقارنة تحتاج خريطتين"}
    return {"ok": True, "maps": [a, b], "compare": ["الحدود", "المساحة", "الأسماء"],
            "ask_reason_of_change": True}


def diagram_io(steps) -> dict:
    """٢١٥٨: تتبع الأسهم خطوة بخطوة، ودور كل مرحلة يُطلب من الطالب."""
    seq = [str(s).strip() for s in (steps or []) if str(s).strip()]
    if not seq:
        return {"ok": False, "reason": "التفكيك يحتاج مراحل المخطط"}
    trace = []
    for i, s in enumerate(seq):
        trace.append({"from": s, "to": seq[i + 1] if i + 1 < len(seq) else None})
    return {"ok": True, "input": seq[0], "output": seq[-1], "trace": trace,
            "ask_role_each": True}


def map_legend_first(image_ref: str, symbol: str = "") -> dict:
    """٢١٦٢: المفتاح والرموز تُقرأ قبل أي سؤال."""
    if not str(image_ref or "").strip():
        return {"ok": False, "reason": "القراءة تحتاج صورة خريطة"}
    return {"ok": True, "legend_first": True, "symbol": str(symbol or "").strip() or None,
            "ask_symbol_meaning": True}


def diagram_symbols(symbols) -> dict:
    """٢١٦٦: حصر الرموز الظاهرة، وسؤال عن مدلول كل رمز."""
    seen = []
    for s in symbols or []:
        v = str(s).strip()
        if v and v not in seen:
            seen.append(v)
    if not seen:
        return {"ok": False, "reason": "لا رموز في المخطط"}
    return {"ok": True, "symbols": seen, "ask_each_meaning": True}


def recall_diagram(memory_items, new_ref: str = "") -> dict:
    """٢١٧٠: استرجاع مخطط مشابه من الذاكرة الطويلة وسؤال عن التشابه والاختلاف."""
    matches = [str(m).strip() for m in (memory_items or []) if str(m).strip()]
    if not matches:
        return {"ok": False, "reason": "لا مخطط مشابه في الذاكرة"}
    return {"ok": True, "recalled": matches, "new": str(new_ref or "").strip() or None,
            "ask_similarities_and_differences": True}


def table_footnote(footnote: str, table_rows: int = 0) -> dict:
    """٢١٧١: الحاشية السفلية تُقرأ، وأثرها على قراءة الجدول يُختبر."""
    f = str(footnote or "").strip()
    if not f:
        return {"ok": False, "reason": "الجدول بلا حاشية"}
    try:
        rows = int(table_rows)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد الصفوف غير صالح"}
    if rows < 0:
        return {"ok": False, "reason": "عدد الصفوف غير صالح"}
    return {"ok": True, "footnote": f, "rows": rows, "read_before_rows": True,
            "test_effect": True}

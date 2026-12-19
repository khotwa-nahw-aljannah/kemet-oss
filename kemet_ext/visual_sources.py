"""قراءة الجداول والمخططات والصور (gemini 17، ١٧ بندًا): تناقض ظاهري في نص طويل، افتراض
غير مصرح به، شجرة قرار من مخطط تصنيف، خطوة مفقودة في مخطط عملية، اتساق العنوان مع
الجدول، عكس سؤال الجدول، أثر تغيير قيمة على الرسم، الأعمدة المزدوجة والمكدسة، صورة أثرية
أو معمارية، التماثل والتكرار، صور قبل/بعد، سؤال مصور متعدد الفروع، وحدود الصورة
(نص بديل، ظل، وضوح مقابل غموض السؤال، تأخر الخدمة، ووقف التصحيح).

القاعدة: الصورة اللي مش واضحة ما تتخمّنش، والجداول بتتقري بالاتجاهين.
"""
from __future__ import annotations

import re


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def apparent_contradiction(first: str, second: str, context: str = "") -> dict:
    """٢١٣٤: تناقض ظاهري بسبب عدم قراءة السياق."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج الجملتين"}
    if a == b:
        return {"ok": False, "verdict": "الجملتين متطابقتين — مفيش تناقض"}
    c = _w(context)
    if not c:
        return {"ok": True, "contradiction": None,
                "verdict": "مفيش سياق — ما نحكمش بتعارض قبل قراءة الجمل اللي بينهم"}
    return {"ok": True, "contradiction": False, "context": c,
            "verdict": "التعارض ظاهري — السياق بيوضّح إنهم مش متعارضين"}


def unstated_assumption(text: str, assumption: str = "") -> dict:
    """٢١٤٩: الافتراض غير المصرح به في النص."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج النص"}
    a = _w(assumption)
    if not a:
        return {"ok": True, "assumption": None,
                "verdict": "محتاج تحديد الافتراض المضمّر اللي النتيجة مبنية عليه"}
    return {"ok": True, "assumption": a,
            "verdict": f"النتيجة مبنية على افتراض غير مصرح به: {a}"}


def classification_tree(chart) -> dict:
    """٢١٦٣: تحويل مخطط تصنيف متفرع لشجرة قرار."""
    rows = [r for r in (chart or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش مخطط"}
    tree = {}
    for r in rows:
        node = _w(r.get("node")) or "جذر"
        cond = _w(r.get("condition"))
        if not cond:
            return {"ok": False, "verdict": f"العقدة «{node}» بلا شرط — الشجرة ناقصة"}
        tree.setdefault(node, []).append(cond)
    return {"ok": True, "tree": tree,
            "verdict": f"شجرة قرار بـ{len(tree)} عقدة وشروطها"}


def missing_step(diagram_steps, expected_steps) -> dict:
    """٢١٦٥: الخطوة المفقودة في مخطط العملية."""
    ds = [_w(x) for x in (diagram_steps or []) if _w(x)]
    es = [_w(x) for x in (expected_steps or []) if _w(x)]
    if not ds or not es:
        return {"ok": False, "verdict": "محتاج خطوات المخطط والخطوات المتوقعة"}
    missing = [x for x in es if x not in ds]
    return {"ok": not missing, "missing": missing,
            "verdict": (f"ناقص {len(missing)} خطوة: {'، '.join(missing)}" if missing
                        else "كل الخطوات موجودة")}


def title_vs_chart(title: str, chart_summary: str, matches: bool = True) -> dict:
    """٢١٧٧: اتساق العنوان مع محتوى الجدول أو المخطط."""
    t, c = _w(title), _w(chart_summary)
    if not t or not c:
        return {"ok": False, "verdict": "محتاج العنوان ومحتوى المخطط"}
    return {"ok": bool(matches), "title": t,
            "verdict": ("العنوان مطابق للمحتوى" if matches
                        else "العنوان مش مطابق للمحتوى — راجع أرقام المخطط")}


def reverse_table_question(cause: str, result: str) -> dict:
    """٢١٨٠: عكس سؤال الجدول — من النتيجة للسبب."""
    c, r = _w(cause), _w(result)
    if not c or not r:
        return {"ok": False, "verdict": "محتاج السبب والنتيجة"}
    return {"ok": True, "forward": f"لو {c} إيه النتيجة؟", "reverse": f"النتيجة {r} — إيه السبب؟",
            "verdict": "السؤال بالاتجاهين جاهز"}


def change_one_value(baseline: float, changed: float, direction: str = "زيادة") -> dict:
    """٢١٨٩: أثر تغيير قيمة واحدة على الرسم."""
    try:
        b, c = float(baseline), float(changed)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "القيم لازم أرقام"}
    d = _w(direction)
    if d not in ("زيادة", "نقص"):
        return {"ok": False, "directions": ["زيادة", "نقص"], "verdict": "اتجاه غير معروف"}
    delta = c - b
    trend = "أعلى" if delta > 0 else ("أوطى" if delta < 0 else "ثابت")
    return {"ok": True, "delta": delta, "trend": trend,
            "verdict": f"{d} القيمة من {b} لـ{c} → المنحنى {trend}"}


def stacked_columns(columns) -> dict:
    """٢١٩٧: قراءة الأعمدة المزدوجة أو المكدسة."""
    rows = [r for r in (columns or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش أعمدة"}
    missing = [i + 1 for i, r in enumerate(rows) if r.get("value") is None]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": f"{len(missing)} عمود بلا قيمة — القراءة ناقصة"}
    try:
        total = sum(float(r["value"]) for r in rows)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "قيم الأعمدة لازم أرقام"}
    return {"ok": True, "parts": len(rows), "total": total,
            "verdict": f"{len(rows)} جزء والمجموع {total}"}


def historical_image(image_desc: str, observations=()) -> dict:
    """٢١٩٩: قراءة صورة أثرية أو معمارية في سؤال تاريخ أو فن."""
    i = _w(image_desc)
    ob = [_w(x) for x in (observations or []) if _w(x)]
    if not i:
        return {"ok": False, "verdict": "محتاج وصف الصورة"}
    if not ob:
        return {"ok": False, "verdict": "مفيش ملاحظات موصوفة من الصورة — ما نتخيلش تفاصيل"}
    return {"ok": True, "image": i, "observations": ob,
            "verdict": f"{len(ob)} ملاحظة موصوفة من الصورة"}


def symmetry_shortcut(shape: str, symmetric: bool) -> dict:
    """٢٢٠٣: التماثل أو التكرار لتقليل الجهد."""
    s = _w(shape)
    if not s:
        return {"ok": False, "verdict": "محتاج وصف الشكل"}
    if symmetric:
        return {"ok": True, "shortcut": True,
                "verdict": "الشكل متماثل — احسب جزء وضاعفه بدل الحساب الكامل"}
    return {"ok": True, "shortcut": False, "verdict": "مفيش تماثل — الحساب كامل"}


def before_after(states) -> dict:
    """٢٢٠٤: صورة قبل وبعد التغيير."""
    st = [_w(x) for x in (states or []) if _w(x)]
    if len(st) < 2:
        return {"ok": False, "verdict": "محتاج الحالتين (قبل وبعد)"}
    return {"ok": True, "before": st[0], "after": st[1],
            "verdict": f"قبل: {st[0]} → بعد: {st[1]}"}


def multi_branch_image(branches) -> dict:
    """٢٢٠٨: سؤال مصور يجمع أكثر من فرع."""
    bs = [_w(x) for x in (branches or []) if _w(x)]
    if len(bs) < 2:
        return {"ok": False, "verdict": "محتاج فرعين على الأقل من الدرس"}
    return {"ok": True, "branches": bs,
            "verdict": f"السؤال بيربط {len(bs)} فروع: {'، '.join(bs)}"}


def ask_text_instead(image_quality: float) -> dict:
    """٢٢٥٦: توجيه الطالب لمشاركة النص مكتوبًا عند تعثر الصورة."""
    try:
        q = float(image_quality)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "جودة الصورة لازم رقم"}
    if not 0 <= q <= 1:
        return {"ok": False, "verdict": "الجودة بين ٠ و١"}
    if q < 0.5:
        return {"ok": True, "ask_text": True,
                "verdict": "الصورة مش واضحة — اكتب النص وأنا أكمّل"}
    return {"ok": True, "ask_text": False, "verdict": "الصورة كفاية"}


def shadow_notice(shadow_areas) -> dict:
    """٢٢٥٩: ظل بيغطي جزء من النص."""
    sa = [_w(x) for x in (shadow_areas or []) if _w(x)]
    if not sa:
        return {"ok": True, "shadow": False, "verdict": "مفيش ظل مؤثر"}
    return {"ok": True, "shadow": True, "areas": sa,
            "notice": f"في ظل بيغطي: {'، '.join(sa)} — الجزء ده مش مقروء",
            "verdict": "إشعار ظل واضح للطالب"}


def blur_vs_vague(image_ok: bool, question_ok: bool) -> dict:
    """٢٢٦١: الفرق بين عدم وضوح الصورة وغموض صياغة السؤال."""
    if not image_ok:
        return {"ok": True, "cause": "الصورة", "ask": "صور تاني بإضاءة أفضل",
                "verdict": "المشكلة في وضوح الصورة"}
    if not question_ok:
        return {"ok": True, "cause": "السؤال", "ask": "وضّح المطلوب: إيه اللي تتوقع مني أعمله؟",
                "verdict": "الصورة واضحة والسؤال هو الغامض"}
    return {"ok": True, "cause": None, "verdict": "الصورة والسؤال واضحين"}


def ocr_delay(seconds: float, limit: float = 15) -> dict:
    """٢٢٦٩: إشعار عند تعطل قراءة الصورة أو تأخرها."""
    try:
        s, l = float(seconds), float(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الزمن لازم رقم"}
    if s < 0 or l <= 0:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    if s > l:
        return {"ok": True, "notice": f"قراءة الصورة اتأخرت ({s} ثانية) — جرّب تاني أو اكتب النص",
                "verdict": "إشعار تأخر القراءة"}
    return {"ok": True, "notice": None, "verdict": "القراءة في الوقت الطبيعي"}


def stop_grading(unreadable: bool) -> dict:
    """٢٢٧٠: وقف التصحيح النهائي لو الإجابة في الصورة غير مقروءة."""
    if unreadable:
        return {"ok": True, "grade": False,
                "verdict": "الإجابة غير مقروءة — ما نصحّحش نهائيًا، اطلب صورة أوضح"}
    return {"ok": True, "grade": True, "verdict": "الإجابة مقروءة — التصحيح يمشي"}

"""مختبرات العلوم (chatgpt batch 03 medium): حساب ذهني، جبر ذهني، هندسة إنشائية، مختبر متغيرات،
نقاط رسم الدوال، تحليل الرسوم البيانية، الاحتمالات، المتجهات، محاكي الحركة، مختبر الكهرباء،
العدسات، التفاعلات، جدول دوري محدود، التفاعلات الأيونية، الوراثة، الخلية، تحويل الوحدات،
تجربة افتراضية، قاموس الرموز العلمية، والتقدير العلمي.

بنود: ١٩١–٢١٠ (chatgpt 03). الجداول هنا محدودة ومعلنة الحدود، وأي قيمة بره الجدول بترجع
«مش متأكد» بدل تخمين.
"""
from __future__ import annotations

import math
import re

ELEMENTS = {"H": ("هيدروجين", 1), "He": ("هيليوم", 2), "C": ("كربون", 6),
            "N": ("نيتروجين", 7), "O": ("أكسجين", 8), "Na": ("صوديوم", 11),
            "Mg": ("ماغنسيوم", 12), "Al": ("ألومنيوم", 13), "Cl": ("كلور", 17),
            "K": ("بوتاسيوم", 19), "Ca": ("كالسيوم", 20), "Fe": ("حديد", 26),
            "Cu": ("نحاس", 29), "Zn": ("زنك", 30)}

SYMBOLS = {"ρ": "الكثافة", "Δ": "التغير في مقدار", "v": "السرعة", "F": "القوة",
           "E": "الطاقة", "P": "القدرة", "I": "شدة التيار", "V": "فرق الجهد",
           "R": "المقاومة", "n": "عدد المولات", "m": "الكتلة", "λ": "الطول الموجي"}

UNITS = {("كم", "م"): 1000.0, ("م", "سم"): 100.0, ("سم", "مم"): 10.0,
         ("كجم", "جم"): 1000.0, ("جم", "مجم"): 1000.0, ("ساعة", "دقيقة"): 60.0,
         ("دقيقة", "ثانية"): 60.0, ("لتر", "مل"): 1000.0}

ORGANELLES = {"النواة": "تحفظ المادة الوراثية", "الميتوكوندريا": "إنتاج الطاقة",
              "الرايبوسوم": "بناء البروتين", "الغشاء البلازمي": "تنظيم الدخول والخروج",
              "البلاستيدات": "البناء الضوئي", "الفجوة": "تخزين الماء والأملاح"}


def _w(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _num(value, label: str = "قيمة") -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} لازم رقم")


def mental_math(expression: str, answer, seconds: float = 0) -> dict:
    """١٩١: حساب ذهني — تصحيح فوري وسرعة مسجلة، والسرعة مش بديل عن الصحة."""
    e = _w(expression)
    if not e:
        return {"ok": False, "verdict": "محتاج التمرين الحسابي"}
    if not re.fullmatch(r"[0-9+\-*/×÷().\s]+", e):
        return {"ok": False, "verdict": "التمرين فيه رموز غير حسابية"}
    try:
        expr = e.replace("×", "*").replace("÷", "/")
        expected = eval(expr, {"__builtins__": {}}, {})  # تعبير حسابي مقيّد بالرموز المسموحة
    except Exception:
        return {"ok": False, "verdict": "التمرين مش قابل للحساب"}
    try:
        got = _num(answer)
    except ValueError as err:
        return {"ok": False, "verdict": str(err)}
    return {"ok": True, "expected": expected, "correct": abs(got - expected) < 1e-9,
            "seconds": float(seconds),
            "verdict": ("صح" if abs(got - expected) < 1e-9 else f"غلط — الصح {expected}")}


def mental_algebra(equation: str, solution) -> dict:
    """١٩٢: جبر ذهني — معادلة من الدرجة الأولى بمتغير واحد."""
    eq = _w(equation).replace(" ", "")
    m = re.fullmatch(r"(-?\d*)x([+-]\d+)=(-?\d+)", eq)
    if not m:
        return {"ok": False, "verdict": "المعادلة لازم بالشكل ax+b=c بمتغير واحد"}
    a = m.group(1)
    a = -1.0 if a == "-" else (1.0 if a in ("", "+") else float(a))
    b, c = float(m.group(2)), float(m.group(3))
    if a == 0:
        return {"ok": False, "verdict": "معامل x ما ينفعش يكون صفر"}
    try:
        got = _num(solution)
    except ValueError as err:
        return {"ok": False, "verdict": str(err)}
    x = (c - b) / a
    return {"ok": True, "solution": x, "correct": abs(got - x) < 1e-9,
            "verdict": ("صح" if abs(got - x) < 1e-9 else f"الصح x = {x}")}


def structural_geometry(shape: str, given, asked: str = "") -> dict:
    """١٩٣: هندسة إنشائية — الشكل والمعطيات والمطلوب، والناقص يتقال."""
    s = _w(shape)
    gs = [k for k in (given or {}) if _w(k)]
    if not s:
        return {"ok": False, "verdict": "محتاج نوع الشكل"}
    if not gs:
        return {"ok": False, "verdict": "محتاج معطيات الشكل"}
    a = _w(asked)
    if not a:
        return {"ok": False, "verdict": "محتاج المطلوب (مساحة/محيط/حجم)"}
    return {"ok": True, "shape": s, "given": gs, "asked": a,
            "verdict": f"{s}: معطى {len(gs)} والمطلوب {a}"}


def variable_lab(expression: str, variable: str, value) -> dict:
    """١٩٤: مختبر المتغيرات — تعويض قيمة في تعبير ومقارنة النتيجة."""
    e, v = _w(expression), _w(variable)
    if not e or not v:
        return {"ok": False, "verdict": "محتاج التعبير واسم المتغير"}
    if not re.fullmatch(r"[A-Za-z]", v):
        return {"ok": False, "verdict": "اسم المتغير حرف واحد إنجليزي"}
    if not re.fullmatch(r"[0-9+\-*/().\sA-Za-z]+", e):
        return {"ok": False, "verdict": "التعبير فيه رموز غير مسموحة"}
    try:
        val = _num(value)
    except ValueError as err:
        return {"ok": False, "verdict": str(err)}
    try:
        out = eval(e, {"__builtins__": {}}, {v: val})
    except Exception:
        return {"ok": False, "verdict": "التعبير مش قابل للحساب بالقيمة دي"}
    return {"ok": True, "value": val, "result": out,
            "verdict": f"{v}={val} ⇒ {out}"}


def function_points(a, b, c, xs=(-2, -1, 0, 1, 2)) -> dict:
    """١٩٥: نقاط رسم الدالة التربيعية y=ax²+bx+c على مدى نقاط محدد."""
    try:
        aa, bb, cc = _num(a, "a"), _num(b, "b"), _num(c, "c")
    except ValueError as err:
        return {"ok": False, "verdict": str(err)}
    pts = [(x, aa * x * x + bb * x + cc) for x in xs]
    return {"ok": True, "points": pts, "vertex_x": -bb / (2 * aa) if aa else None,
            "verdict": f"{len(pts)} نقطة لرسم الدالة"}


def chart_analysis(values) -> dict:
    """١٩٦: تحليل رسم بياني — المتوسط وأعلى وأقل قيمة والاتجاه."""
    try:
        vs = [float(v) for v in (values or [])]
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "قيم الرسم لازم أرقام"}
    if len(vs) < 2:
        return {"ok": False, "verdict": "محتاج قيمتين على الأقل"}
    trend = "صاعد" if vs[-1] > vs[0] else "هابط" if vs[-1] < vs[0] else "ثابت"
    return {"ok": True, "mean": round(sum(vs) / len(vs), 2), "max": max(vs),
            "min": min(vs), "trend": trend,
            "verdict": f"المتوسط {round(sum(vs) / len(vs), 2)} والاتجاه {trend}"}


def probability_lab(favorable: int, total: int) -> dict:
    """١٩٧: مختبر الاحتمالات — كسر عادي وعشري، ومقام ما يكونش صفر."""
    try:
        f, t = int(favorable), int(total)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الاحتمالات لازم أعداد صحيحة"}
    if t <= 0 or f < 0 or f > t:
        return {"ok": False, "verdict": "عدد النواتج لازم موجب والمواتي في مداه"}
    g = math.gcd(f, t) or 1
    return {"ok": True, "fraction": f"{f // g}/{t // g}", "decimal": round(f / t, 4),
            "verdict": f"الاحتمال {f // g}/{t // g} = {round(f / t, 4)}"}


def vectors_lab(x1, y1, x2, y2) -> dict:
    """١٩٨: مختبر المتجهات — الجمع والطول والضرب القياسي."""
    try:
        a = (_num(x1, "x1"), _num(y1, "y1"))
        b = (_num(x2, "x2"), _num(y2, "y2"))
    except ValueError as err:
        return {"ok": False, "verdict": str(err)}
    return {"ok": True, "sum": (a[0] + b[0], a[1] + b[1]),
            "dot": a[0] * b[0] + a[1] * b[1],
            "magnitude_a": round(math.hypot(*a), 3),
            "verdict": f"الجمع ({a[0] + b[0]}، {a[1] + b[1]}) والضرب القياسي {a[0] * b[0] + a[1] * b[1]}"}


def motion_sim(u, a, t) -> dict:
    """١٩٩: محاكي الحركة — s = ut + ½at² و v = u + at."""
    try:
        uu, aa, tt = _num(u, "السرعة الابتدائية"), _num(a, "التسارع"), _num(t, "الزمن")
    except ValueError as err:
        return {"ok": False, "verdict": str(err)}
    if tt < 0:
        return {"ok": False, "verdict": "الزمن مش سالب"}
    s = uu * tt + 0.5 * aa * tt * tt
    return {"ok": True, "distance": round(s, 3), "final_velocity": round(uu + aa * tt, 3),
            "verdict": f"المسافة {round(s, 3)} م والسرعة النهائية {round(uu + aa * tt, 3)} م/ث"}


def circuit_lab(voltage, resistance) -> dict:
    """٢٠٠: مختبر الكهرباء — قانون أوم والقدرة."""
    try:
        v, r = _num(voltage, "فرق الجهد"), _num(resistance, "المقاومة")
    except ValueError as err:
        return {"ok": False, "verdict": str(err)}
    if r == 0:
        return {"ok": False, "verdict": "المقاومة ما ينفعش تكون صفر (قصر)"}
    i = v / r
    return {"ok": True, "current": round(i, 4), "power": round(v * i, 4),
            "verdict": f"التيار {round(i, 4)} أمبير والقدرة {round(v * i, 4)} واط"}


def lens_lab(focal, object_distance) -> dict:
    """٢٠١: محاكي العدسات — 1/f = 1/do + 1/di والتكبير."""
    try:
        f, do = _num(focal, "البعد البؤري"), _num(object_distance, "بعد الجسم")
    except ValueError as err:
        return {"ok": False, "verdict": str(err)}
    if f == 0 or do == 0:
        return {"ok": False, "verdict": "البعد البؤري وبعد الجسم لازم غير صفر"}
    di = 1.0 / (1.0 / f - 1.0 / do) if (1.0 / f - 1.0 / do) != 0 else None
    if di is None:
        return {"ok": True, "image_distance": None,
                "verdict": "الصورة في ما لا نهاية — الجسم في البؤرة"}
    return {"ok": True, "image_distance": round(di, 3), "magnification": round(-di / do, 3),
            "verdict": f"بعد الصورة {round(di, 3)} والتكبير {round(-di / do, 3)}"}


def reaction_balance(left: str, right: str) -> dict:
    """٢٠٢: مختبر التفاعلات — عدّ ذرات كل عنصر في الطرفين ومقارنتهم."""
    def counts(side: str) -> dict:
        out = {}
        for sym, n in re.findall(r"([A-Z][a-z]?)(\d*)", side):
            if not sym:
                continue
            out[sym] = out.get(sym, 0) + (int(n) if n else 1)
        return out
    l, r = _w(left), _w(right)
    if not l or not r:
        return {"ok": False, "verdict": "محتاج طرفي التفاعل"}
    cl, cr = counts(l), counts(r)
    if not cl or not cr:
        return {"ok": False, "verdict": "صيغة غير مفهومة — اكتب بالرموز الكيميائية"}
    diff = {k: (cl.get(k, 0), cr.get(k, 0)) for k in set(cl) | set(cr)
            if cl.get(k, 0) != cr.get(k, 0)}
    return {"ok": True, "balanced": not diff, "left": cl, "right": cr, "difference": diff,
            "verdict": ("المعادلة متزنة" if not diff
                        else "مش متزنة: " + "، ".join(f"{k} {a}→{b}" for k, (a, b) in diff.items()))}


def periodic_lookup(symbol: str) -> dict:
    """٢٠٣: جدول دوري محدود — العدد الذري من جدول معلن، وبره الجدول «مش متأكد»."""
    s = _w(symbol)
    if not s:
        return {"ok": False, "verdict": "محتاج رمز العنصر"}
    s = s[0].upper() + s[1:].lower() if len(s) > 1 else s.upper()
    if s not in ELEMENTS:
        return {"ok": True, "known": False, "table_size": len(ELEMENTS),
                "verdict": "العنصر بره الجدول المحدود عندي — مش هخترع رقمه"}
    name, number = ELEMENTS[s]
    return {"ok": True, "known": True, "symbol": s, "name": name, "number": number,
            "verdict": f"{s} = {name}، عدده الذري {number}"}


def ionic_formula(cation: str, anion: str, cation_charge: int = 0,
                  anion_charge: int = 0) -> dict:
    """٢٠٤: التفاعلات الأيونية — الصيغة بالشحنات، وبلا شحنات مفيش صيغة."""
    c, a = _w(cation), _w(anion)
    if not c or not a:
        return {"ok": False, "verdict": "محتاج اسم أو رمز الأيون الموجب والسالب"}
    try:
        cc, ac = int(cation_charge), int(anion_charge)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الشحنات لازم أعداد صحيحة"}
    if cc <= 0 or ac >= 0:
        return {"ok": False, "verdict": "شحنة الموجب موجبة والسالب سالبة"}
    lcm = abs(cc * ac) // math.gcd(abs(cc), abs(ac))
    nc, na = lcm // abs(cc), lcm // abs(ac)
    return {"ok": True, "cation_count": nc, "anion_count": na,
            "formula": f"{c}{'' if nc == 1 else nc}{a}{'' if na == 1 else na}",
            "verdict": "الصيغة مبنية على تعادل الشحنات"}


def genetics_cross(parent1: str, parent2: str) -> dict:
    """٢٠٥: محاكي الوراثة — تزاوج جين واحد (Aa × Aa) ونسب الطرز."""
    p1, p2 = _w(parent1), _w(parent2)
    for p in (p1, p2):
        if not re.fullmatch(r"[A-Za-z]{1,2}", p):
            return {"ok": False, "verdict": "كل أب لازم يكون جينًا من حرف أو حرفين (Aa)"}
    a1, a2 = p1, p2
    combos = sorted(x + y for x in a1 for y in a2)
    dominant = sum(1 for c in combos if any(ch.isupper() for ch in c))
    total = len(combos)
    return {"ok": True, "outcomes": combos, "dominant": f"{dominant}/{total}",
            "recessive": f"{total - dominant}/{total}",
            "verdict": f"السائد {dominant}/{total} والمتنحي {total - dominant}/{total}"}


def cell_lab(organelle: str) -> dict:
    """٢٠٦: مختبر الخلية — وظيفة العضية من جدول معلن."""
    o = _w(organelle)
    if not o:
        return {"ok": False, "verdict": "محتاج اسم العضية"}
    if o not in ORGANELLES:
        return {"ok": True, "known": False,
                "verdict": "العضية بره الجدول المحدود — محتاج مصدر قبل الحكم"}
    return {"ok": True, "known": True, "organelle": o, "function": ORGANELLES[o],
            "verdict": f"{o}: {ORGANELLES[o]}"}


def unit_convert(value, from_unit: str, to_unit: str) -> dict:
    """٢٠٧: تحويل الوحدات — من جدول تحويلات معلن، والوحدة الغريبة مرفوضة."""
    f, t = _w(from_unit), _w(to_unit)
    if not f or not t:
        return {"ok": False, "verdict": "محتاج الوحدة الأصلية والمطلوبة"}
    if f == t:
        return {"ok": True, "value": value, "verdict": "نفس الوحدة — مفيش تحويل"}
    if (f, t) not in UNITS:
        return {"ok": False, "verdict": "التحويل ده مش في جدول الوحدات — مش هخترع معامل"}
    try:
        v = _num(value)
    except ValueError as err:
        return {"ok": False, "verdict": str(err)}
    out = v * UNITS[(f, t)]
    return {"ok": True, "result": round(out, 6), "factor": UNITS[(f, t)],
            "verdict": f"{v} {f} = {round(out, 6)} {t}"}


def virtual_experiment(hypothesis: str, steps, variables=None) -> dict:
    """٢٠٨: تجربة افتراضية — فرض وخطوات ومتغيرات مضبوطة."""
    h = _w(hypothesis)
    st = [_w(s) for s in (steps or []) if _w(s)]
    if not h:
        return {"ok": False, "verdict": "محتاج الفرض"}
    if len(st) < 2:
        return {"ok": False, "verdict": "محتاج خطوتين على الأقل"}
    vs = [v for v in (variables or {}) if _w(v)]
    if not vs:
        return {"ok": False, "verdict": "محتاج تحديد المتغير المستقل والتابع والثابت"}
    return {"ok": True, "hypothesis": h, "steps": st, "variables": vs,
            "verdict": f"تجربة بـ{len(st)} خطوة و{len(vs)} متغير"}


def science_symbols(symbol: str) -> dict:
    """٢٠٩: قاموس الرموز العلمية — الرمز بمعناه من جدول معلن."""
    s = _w(symbol)
    if not s:
        return {"ok": False, "verdict": "محتاج الرمز"}
    if s not in SYMBOLS:
        return {"ok": True, "known": False,
                "verdict": "الرمز بره الجدول — محتاج تحديده من الكتاب"}
    return {"ok": True, "known": True, "symbol": s, "meaning": SYMBOLS[s],
            "verdict": f"{s} = {SYMBOLS[s]}"}


def estimation_check(value, unit: str = "", expected_order: int = 0) -> dict:
    """٢١٠: التقدير العلمي — هل الرقم في رتبة الحجم المعقولة؟"""
    try:
        v = _num(value)
        order = int(expected_order)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "القيمة والرتبة لازم أرقام"}
    if v <= 0:
        return {"ok": False, "verdict": "التقدير يحتاج قيمة موجبة"}
    actual = math.floor(math.log10(v))
    sane = abs(actual - order) <= 1
    return {"ok": True, "order": actual, "expected": order, "sane": sane,
            "unit": _w(unit),
            "verdict": (f"الرقم في رتبة {actual}" +
                        (" — معقول" if sane else f" — مش معقول مقابل {order}"))}

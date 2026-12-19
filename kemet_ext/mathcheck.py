"""فحص الإجابات الرياضية: القيمة، الوحدة، التقريب، التكافؤ، الإشارة، المجال، وخطوات الحل.

البنود ٧٨٣–٧٩٢ من دفعة ٧. كل الدوال هنا تحكم على القيمة الرياضية لا على شكل الكتابة،
وترجّع حكمًا عربيًا جاهزًا للعرض مع درجة ومجموعها.
"""
from __future__ import annotations

import math
import re
from fractions import Fraction

# ---------------------------------------------------------------- أرقام عربية

_DIGIT_MAP = {}
for _i in range(10):
    _DIGIT_MAP[ord("\u0660") + _i] = str(_i)   # ٠١٢٣٤٥٦٧٨٩
    _DIGIT_MAP[ord("\u06f0") + _i] = str(_i)   # ۰۱۲۳۴۵۶۷۸۹
_DIGIT_MAP[ord("\u066b")] = "."                # الفاصلة العشرية العربية
_DIGIT_MAP[ord("\u066c")] = ""                 # فاصل الآلاف العربي


def to_western(text: str) -> str:
    """يرجّع النص بأرقام غربية وفاصلة عشرية نقطية."""
    out = str(text).translate(_DIGIT_MAP)
    out = re.sub(r"(?<=\d),(?=\d{3}\b)", "", out)
    return out


class DomainError(ValueError):
    """التعبير غير معرّف عند القيمة المعطاة."""


class NotSupported(ValueError):
    """صيغة خارج ما يفهمه المحلل الرمزي."""


# ---------------------------------------------------------------- المحلل

def _tokens(src: str) -> list[tuple[str, object]]:
    s = to_western(src)
    for a, b in (("×", "*"), ("·", "*"), ("÷", "/"), ("−", "-"), ("–", "-"),
                 ("\u060c", ","), ("،", ",")):
        s = s.replace(a, b)
    toks: list[tuple[str, object]] = []
    i = 0
    while i < len(s):
        ch = s[i]
        if ch.isspace():
            i += 1
            continue
        if ch.isdigit() or (ch == "." and i + 1 < len(s) and s[i + 1].isdigit()):
            j = i
            while j < len(s) and (s[j].isdigit() or s[j] == "."):
                j += 1
            toks.append(("num", Fraction(s[i:j])))
            i = j
            continue
        if ch.isalpha():
            j = i
            while j < len(s) and s[j].isalpha():
                j += 1
            name = s[i:j]
            if len(name) > 1:
                # اسم متغير من أكتر من حرف أو دالة (sin، log، xy) — مش بنخمّن معناها
                raise NotSupported(f"رمز مش واضح: {name}")
            toks.append(("var", name))
            i = j
            continue
        if s.startswith("**", i):
            toks.append(("op", "^"))
            i += 2
            continue
        if ch in "+-*/^()":
            toks.append(("op", ch))
            i += 1
            continue
        if ch in "√":
            toks.append(("op", "√"))
            i += 1
            continue
        raise NotSupported(f"رمز غير مفهوم: {ch}")
    return toks


class _Parser:
    def __init__(self, toks):
        self.t = toks
        self.i = 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else (None, None)

    def eat(self):
        tok = self.peek()
        self.i += 1
        return tok

    def parse(self):
        node = self.expr()
        if self.i != len(self.t):
            raise NotSupported("زائد في آخر التعبير")
        return node

    def expr(self):
        node = self.term()
        while True:
            k, v = self.peek()
            if k == "op" and v in "+-":
                self.eat()
                node = ("add" if v == "+" else "sub", node, self.term())
            else:
                return node

    def term(self):
        node = self.unary()
        while True:
            k, v = self.peek()
            if k == "op" and v in "*/":
                self.eat()
                node = ("mul" if v == "*" else "div", node, self.unary())
            elif k in ("num", "var") or (k == "op" and v in "(" "√"):
                node = ("mul", node, self.unary())
            else:
                return node

    def unary(self):
        k, v = self.peek()
        if k == "op" and v == "-":
            self.eat()
            return ("neg", self.unary())
        if k == "op" and v == "+":
            self.eat()
            return self.unary()
        return self.power()

    def power(self):
        base = self.atom()
        k, v = self.peek()
        if k == "op" and v == "^":
            self.eat()
            return ("pow", base, self.unary())
        return base

    def atom(self):
        k, v = self.eat()
        if k == "num":
            return ("num", v)
        if k == "var":
            return ("var", "x")
        if k == "op" and v == "(":
            node = self.expr()
            k2, v2 = self.eat()
            if v2 != ")":
                raise NotSupported("قوس غير مقفول")
            return node
        if k == "op" and v == "√":
            return ("sqrt", self.atom())
        raise NotSupported("تعبير ناقص")


def parse(expr) -> tuple:
    """يحوّل نصًا رياضيًا إلى شجرة. يرفع NotSupported لو الصيغة خارج المدى."""
    if isinstance(expr, (int, float, Fraction)):
        return ("num", Fraction(expr))
    toks = _tokens(str(expr))
    if not toks:
        raise NotSupported("تعبير فاضي")
    return _Parser(toks).parse()


# ---------------------------------------------------------------- رمزي

_Poly = dict  # {أس: معامل}


def _p_add(a: _Poly, b: _Poly) -> _Poly:
    out = dict(a)
    for e, c in b.items():
        out[e] = out.get(e, Fraction(0)) + c
    return {e: c for e, c in out.items() if c != 0}


def _p_mul(a: _Poly, b: _Poly) -> _Poly:
    out: _Poly = {}
    for e1, c1 in a.items():
        for e2, c2 in b.items():
            out[e1 + e2] = out.get(e1 + e2, Fraction(0)) + c1 * c2
    return {e: c for e, c in out.items() if c != 0}


def _p_scale(a: _Poly, k: Fraction) -> _Poly:
    if k == 0:
        return {}
    return {e: c * k for e, c in a.items() if c * k != 0}


def _p_pow(a: _Poly, n: int) -> _Poly:
    out: _Poly = {0: Fraction(1)}
    for _ in range(n):
        out = _p_mul(out, a)
    return out


def _to_rational(node) -> tuple[_Poly, _Poly]:
    kind = node[0]
    if kind == "num":
        return ({0: node[1]}, {0: Fraction(1)})
    if kind == "var":
        return ({1: Fraction(1)}, {0: Fraction(1)})
    if kind == "neg":
        n, d = _to_rational(node[1])
        return (_p_scale(n, Fraction(-1)), d)
    if kind in ("add", "sub"):
        n1, d1 = _to_rational(node[1])
        n2, d2 = _to_rational(node[2])
        sign = 1 if kind == "add" else -1
        return (_p_add(_p_mul(n1, d2), _p_scale(_p_mul(n2, d1), Fraction(sign))),
                _p_mul(d1, d2))
    if kind == "mul":
        n1, d1 = _to_rational(node[1])
        n2, d2 = _to_rational(node[2])
        return (_p_mul(n1, n2), _p_mul(d1, d2))
    if kind == "div":
        n1, d1 = _to_rational(node[1])
        n2, d2 = _to_rational(node[2])
        if not n2:
            raise NotSupported("قسمة على صفر")
        return (_p_mul(n1, d2), _p_mul(d1, n2))
    if kind == "pow":
        n1, d1 = _to_rational(node[1])
        exp = node[2]
        if exp[0] != "num":
            raise NotSupported("أس غير رقمي")
        e = exp[1]
        if e.denominator != 1 or e < 0:
            raise NotSupported("أس غير صحيح موجب")
        return (_p_pow(n1, int(e)), _p_pow(d1, int(e)))
    raise NotSupported("دالة غير مدعومة رمزيًا")


def _eval(node, x: float) -> float:
    kind = node[0]
    if kind == "num":
        return float(node[1])
    if kind == "var":
        return float(x)
    if kind == "neg":
        return -_eval(node[1], x)
    if kind in ("add", "sub", "mul", "div"):
        a = _eval(node[1], x)
        b = _eval(node[2], x)
        if kind == "add":
            return a + b
        if kind == "sub":
            return a - b
        if kind == "mul":
            return a * b
        if b == 0:
            raise DomainError("قسمة على صفر")
        return a / b
    if kind == "pow":
        a = _eval(node[1], x)
        e = _eval(node[2], x)
        if a < 0 and abs(e - round(e)) > 1e-12:
            raise DomainError("جذر لعدد سالب")
        try:
            return a ** e
        except (OverflowError, ZeroDivisionError):
            raise DomainError("أس غير معرّف")
    if kind == "sqrt":
        a = _eval(node[1], x)
        if a < 0:
            raise DomainError("جذر لعدد سالب")
        return math.sqrt(a)
    raise NotSupported("دالة غير مدعومة عدديًا")


_SAMPLES = (Fraction(1, 3), Fraction(7, 5), Fraction(-9, 4),
            Fraction(5, 2), Fraction(11, 7), Fraction(-2, 9))


def _close(a: float, b: float, tol: float | None = None) -> bool:
    if tol is None:
        tol = 1e-9 * max(1.0, abs(a), abs(b))
    return abs(a - b) <= tol


def equivalent(a, b) -> bool:
    """هل التعبيران متكافئان رياضيًا؟ رمزيًا لو أمكن، وعدديًا كبديل."""
    try:
        na, da = _to_rational(parse(a))
        nb, db = _to_rational(parse(b))
    except NotSupported:
        pass
    else:
        return _p_mul(na, db) == _p_mul(nb, da)
    ta, tb = parse(a), parse(b)
    valid = 0
    for s in _SAMPLES:
        try:
            va, vb = _eval(ta, s), _eval(tb, s)
        except DomainError:
            continue
        valid += 1
        if not _close(va, vb, 1e-9 * max(1.0, abs(va), abs(vb))):
            return False
    return valid >= 3


# ---------------------------------------------------------------- قيمة ووحدة

_UNIT_ALIASES = {
    "m": "m", "meter": "m", "meters": "m", "metre": "m", "متر": "m", "م": "m",
    "cm": "cm", "سم": "cm", "سنتيمتر": "cm",
    "mm": "mm", "مم": "mm", "مليمتر": "mm",
    "km": "km", "كم": "km", "كيلومتر": "km",
    "s": "s", "sec": "s", "second": "s", "seconds": "s", "ث": "s",
    "ثانية": "s", "ثواني": "s",
    "min": "min", "minute": "min", "minutes": "min", "دقيقة": "min", "دقائق": "min",
    "h": "h", "hr": "h", "hour": "h", "hours": "h", "ساعة": "h", "ساعات": "h",
    "kg": "kg", "كجم": "kg", "كيلوجرام": "kg", "كغ": "kg",
    "g": "g", "gram": "g", "grams": "g", "جرام": "g", "جم": "g",
    "mg": "mg", "مجم": "mg",
    "l": "L", "liter": "L", "litre": "L", "liters": "L", "لتر": "L",
    "ml": "mL", "مل": "mL", "مللي": "mL",
    "m/s": "m/s", "م/ث": "m/s", "متر/ثانية": "m/s",
    "km/h": "km/h", "كم/س": "km/h",
    "m/s^2": "m/s2", "m/s2": "m/s2", "م/ث2": "m/s2", "م/ث^2": "m/s2",
    "n": "N", "newton": "N", "نيوتن": "N",
    "j": "J", "joule": "J", "جول": "J",
    "w": "W", "watt": "W", "واط": "W",
    "v": "V", "volt": "V", "فولت": "V",
    "a": "A", "ampere": "A", "أمبير": "A", "امبير": "A",
    "pa": "Pa", "باسكال": "Pa",
    "hz": "Hz", "هرتز": "Hz",
    "mol": "mol", "مول": "mol",
    "c": "C", "coulomb": "C", "كولوم": "C",
    "°c": "°C", "c°": "°C", "مئوية": "°C",
    "k": "K", "كلفن": "K",
    "rad": "rad", "راديان": "rad",
}


def parse_value(text) -> dict:
    """يفصل القيمة العددية عن الوحدة. يرجّع value (Fraction أو None) وunit."""
    if isinstance(text, (int, float, Fraction)):
        return {"value": Fraction(text), "unit": None, "percent": False, "ok": True}
    s = to_western(str(text)).strip().replace("٪", "%")
    if not s:
        return {"value": None, "unit": None, "percent": False, "ok": False}
    percent = s.endswith("%")
    if percent:
        s = s[:-1].strip()
    m = re.match(r"^([-+]?\d+(?:\.\d+)?(?:\s+\d+\s*/\s*\d+)?(?:\s*/\s*\d+(?:\.\d+)?)?)\s*(.*)$", s)
    if not m:
        return {"value": None, "unit": None, "percent": percent, "ok": False}
    raw_num, rest = m.group(1).strip(), m.group(2).strip()
    try:
        if re.match(r"^[-+]?\d+\s+\d+\s*/\s*\d+$", raw_num):
            whole, frac = raw_num.split(None, 1)
            sign = -1 if whole.strip().startswith("-") else 1
            whole = whole.strip().lstrip("+-")
            num, den = frac.split("/")
            value = sign * (Fraction(int(whole)) + Fraction(int(num), int(den)))
        else:
            value = Fraction(raw_num.replace(" ", ""))
    except (ValueError, ZeroDivisionError):
        return {"value": None, "unit": None, "percent": percent, "ok": False}
    if percent:
        value = value / 100
    unit = None
    unit_raw = None
    if rest:
        unit_raw = rest
        key = re.sub(r"\s+", "", rest).lower().replace("²", "^2")
        unit = _UNIT_ALIASES.get(key, rest)
    return {"value": value, "unit": unit, "unit_raw": unit_raw,
            "percent": percent, "ok": True}


def _numbers_equal(a: Fraction, b: Fraction, tol: float | None = None) -> bool:
    if tol is None:
        return a == b
    return abs(float(a) - float(b)) <= tol


# ---------------------------------------------------------------- ٧٨٦ الوحدة

def unit_score(student, expected_value, expected_unit, unit_weight: float = 0.25) -> dict:
    """يفصل درجة القيمة عن درجة الوحدة (البند ٧٨٦)."""
    got = parse_value(student)
    want = Fraction(expected_value)
    of = 1.0 + unit_weight
    if not got["ok"]:
        return {"value_ok": False, "unit_ok": False, "score": 0.0, "of": of,
                "verdict": "مش قادر أقرأ قيمة رقمية في الإجابة"}
    value_ok = _numbers_equal(got["value"], want)
    want_unit = _UNIT_ALIASES.get(str(expected_unit).lower().replace(" ", ""), expected_unit)
    shown = got.get("unit_raw") or got["unit"]
    if got["unit"] is None:
        unit_ok, unit_note = False, "الوحدة ناقصة"
    elif got["unit"] == want_unit:
        unit_ok, unit_note = True, "الوحدة صح"
    else:
        unit_ok, unit_note = False, f"الوحدة {shown} مش {want_unit}"
    score = (1.0 if value_ok else 0.0) + (unit_weight if unit_ok else 0.0)
    if value_ok and unit_ok:
        verdict = "القيمة والوحدة صح"
    elif value_ok:
        verdict = f"القيمة صح، {unit_note} — الدرجة ناقصة وزن الوحدة بس"
    elif unit_ok:
        verdict = "الوحدة صح، القيمة غلط"
    else:
        verdict = f"القيمة غلط، و{unit_note}"
    return {"value_ok": value_ok, "unit_ok": unit_ok, "score": round(score, 4),
            "of": of, "unit": got["unit"], "unit_raw": got.get("unit_raw"),
            "verdict": verdict}


# ---------------------------------------------------------------- ٧٨٧ التقريب

_TENTH = r"(?:منزلة\s+عشرية|خانة\s+عشرية|رقم\s+عشري|خانة\s+واحدة)"
_ROUND_RULES = (
    (r"(?:عدد\s+صحيح|رقم\s+صحيح)", Fraction(1, 2)),
    (r"(?:عشرة|العشرات)", Fraction(5)),
    (r"(?:مئة|المئات|مائة)", Fraction(50)),
    (r"(?:جزء\s+من\s+مئة|خانتين\s+عشريتين|منزلتين\s+عشريتين|رقمين\s+عشريين|"
     r"خانتان\s+عشريتان|٢\s*خان)", Fraction(1, 200)),
    (r"(?:جزء\s+من\s+ألف|ثلاث\s+خانات|٣\s*خان|ثلاث\s+منازل)", Fraction(1, 2000)),
    (_TENTH, Fraction(1, 20)),
)


def rounding_tolerance(question: str) -> dict:
    """يستخرج هامش التقريب المطلوب في السؤال (البند ٧٨٧)."""
    q = to_western(str(question))
    m = re.search(r"(\d+)\s*(?:أرقام|ارقام)\s*معنوية", q)
    if m:
        return {"kind": "sigfigs", "sigfigs": int(m.group(1)), "tol": None,
                "label": f"{m.group(1)} أرقام معنوية"}
    for pattern, tol in _ROUND_RULES:
        if re.search(pattern, q):
            return {"kind": "absolute", "sigfigs": None, "tol": float(tol),
                    "label": f"هامش ±{float(tol):g}"}
    return {"kind": "none", "sigfigs": None, "tol": None, "label": "السؤال مطلبش تقريب"}


def rounding_check(student, model, question: str = "") -> dict:
    """يفرّق بين فرق التقريب المسموح والخطأ الحقيقي (البند ٧٨٧)."""
    got = parse_value(student)
    if not got["ok"]:
        return {"close": False, "kind": "unreadable", "verdict": "مش قادر أقرأ الرقم"}
    want = parse_value(model)
    if not want["ok"]:
        return {"close": False, "kind": "unreadable", "verdict": "النموذج مش رقم"}
    rule = rounding_tolerance(question)
    if rule["kind"] == "sigfigs":
        magnitude = abs(float(want["value"])) or 1.0
        step = 10 ** (math.floor(math.log10(magnitude)) - rule["sigfigs"] + 1)
        tol = 0.5 * step
    elif rule["kind"] == "absolute":
        tol = rule["tol"]
    else:
        tol = 1e-9 * max(1.0, abs(float(want["value"])))
    diff = abs(float(got["value"]) - float(want["value"]))
    if got["value"] == want["value"]:
        return {"close": True, "kind": "exact", "tol": tol, "diff": 0.0,
                "verdict": "النتيجة مطابقة"}
    if diff <= tol + 1e-12:
        return {"close": True, "kind": "rounding", "tol": tol, "diff": diff,
                "verdict": f"الفرق {diff:g} جوه هامش التقريب ({rule['label']}) — مقبول"}
    return {"close": False, "kind": "error", "tol": tol, "diff": diff,
            "verdict": f"الفرق {diff:g} أكبر من هامش التقريب ({rule['label']}) — خطأ مش تقريب"}


# ---------------------------------------------------------------- ٧٨٨–٧٩١

def numeric_form(student, model) -> dict:
    """تكافؤ الصيغ العددية: كسور، أعداد عشرية، نسب مئوية (البند ٧٨٨)."""
    got = parse_value(student)
    want = parse_value(model)
    if not got["ok"] or not want["ok"]:
        if equivalent(student, model):
            return {"equal": True, "same_text": str(student).strip() == str(model).strip(),
                    "verdict": "متكافئين"}
        return {"equal": False, "same_text": False, "verdict": "مش متكافئين"}
    equal = got["value"] == want["value"] or _close(
        float(got["value"]), float(want["value"]), 1e-9 * max(1.0, abs(float(want["value"]))))
    same_text = to_western(str(student)).strip() == to_western(str(model)).strip()
    if equal and not same_text:
        verdict = "نفس القيمة بصيغة مختلفة — تتحسب صح"
    elif equal:
        verdict = "مطابقة"
    else:
        verdict = "القيمتين مختلفتين"
    return {"equal": equal, "same_text": same_text, "verdict": verdict}


def sign_audit(student, model) -> dict:
    """فحص الإشارة: اختلاف إشارة فرق جوهري لا تنسيق (البند ٧٨٩)."""
    try:
        same = equivalent(student, model)
    except NotSupported:
        same = False
    if same:
        return {"equal": True, "sign_flip": False, "verdict": "نفس القيمة"}
    try:
        flipped = equivalent(student, f"-({model})")
    except NotSupported:
        flipped = False
    if flipped:
        return {"equal": False, "sign_flip": True,
                "verdict": "الإشارة معكوسة — ده فرق في القيمة مش في الشكل"}
    return {"equal": False, "sign_flip": False, "verdict": "القيمتين مختلفتين"}


def terms_equivalent(student, model) -> dict:
    """ترتيب الحدود مش بيفرق (البند ٧٩٠)."""
    same = equivalent(student, model)
    same_text = re.sub(r"\s+", "", to_western(str(student))) == re.sub(
        r"\s+", "", to_western(str(model)))
    if same and not same_text:
        return {"equal": True, "reordered": True,
                "verdict": "التعبير صح وترتيب الحدود مختلف — مفيش خصم"}
    if same:
        return {"equal": True, "reordered": False, "verdict": "مطابق"}
    return {"equal": False, "reordered": False, "verdict": "التعبير مش مكافئ"}


def equivalent_answer(student, model) -> dict:
    """التكافؤ الجبري بدل المقارنة النصية (البند ٧٩١)."""
    try:
        same = equivalent(student, model)
    except NotSupported:
        return {"equal": False, "known": False,
                "verdict": "الصيغة خارج اللي أقدر أتحقق منه — محتاج مراجعة بشرية"}
    if same:
        return {"equal": True, "known": True, "verdict": "الإجابة مكافئة للنموذج"}
    return {"equal": False, "known": True, "verdict": "الإجابة مش مكافئة للنموذج"}


# ---------------------------------------------------------------- ٧٩٢ المجال

def defined_at(expr, value) -> bool:
    """هل التعبير معرّف عند القيمة دي؟ (مقام ≠ ٠، جذر ≥ ٠)"""
    try:
        _eval(parse(expr), float(value))
    except (DomainError, NotSupported, ZeroDivisionError, OverflowError):
        return False
    return True


def domain_check(problem_expr, solutions) -> dict:
    """يستبعد الحلول الدخيلة اللي مش معرّفة في المسألة الأصلية (البند ٧٩٢)."""
    if isinstance(solutions, (str, int, float, Fraction)):
        solutions = [solutions]
    accepted, rejected = [], []
    for s in solutions:
        got = parse_value(s)
        if not got["ok"]:
            continue
        (accepted if defined_at(problem_expr, got["value"]) else rejected).append(
            {"value": s, "numeric": got["value"]})
    if rejected:
        names = "، ".join(str(r["value"]) for r in rejected)
        verdict = f"الحل {names} خارج المجال (بيخلي التعبير غير معرّف) — مرفوض"
    elif accepted:
        verdict = "كل الحلول جوه المجال"
    else:
        verdict = "مفيش حلول قابلة للفحص"
    return {"accepted": accepted, "rejected": rejected, "verdict": verdict}


# ---------------------------------------------------------------- ٧٨٣–٧٨٥ الخطوات

def grade_steps(steps, weights: dict | None = None) -> dict:
    """يحكم على كل خطوة لوحدها ويكشف أول انحراف والأخطاء المترتبة (٧٨٣/٧٨٤/٧٨٥).

    كل خطوة: {"written": قيمة الطالب, "expected": القيمة الصح, "carried": اختياري}
    """
    marks = []
    first_bad = None
    propagated = []
    prev_written = None
    for i, step in enumerate(steps):
        got = parse_value(step.get("written"))
        want = parse_value(step.get("expected"))
        ok = bool(got["ok"] and want["ok"] and got["value"] == want["value"])
        if ok:
            marks.append(1.0)
            prev_written = got["value"]
            continue
        if first_bad is None:
            first_bad = i
            marks.append(0.0)
            note = "أول خطأ في الطريق"
        else:
            carried = step.get("carried")
            carried = parse_value(carried)["value"] if carried is not None else None
            same_carry = carried is not None and got["ok"] and carried == got["value"]
            same_as_prev = (got["ok"] and prev_written is not None and got["value"] == prev_written)
            if same_carry or same_as_prev:
                propagated.append(i)
                marks.append(1.0)
                note = "نقل قيمة الخطأ السابق — مش خصم جديد"
            else:
                marks.append(0.0)
                note = "خطأ مستقل جديد"
        prev_written = got["value"] if got["ok"] else prev_written
        steps[i] = dict(step, _note=note)
    of = float(len(steps)) or 1.0
    score = float(sum(marks))
    if first_bad is None:
        verdict = "كل الخطوات صح"
    elif propagated:
        verdict = (f"أول انحراف في الخطوة {first_bad + 1}، و{len(propagated)} خطوة بعدها "
                   f"نقلت نفس القيمة فمتخصمتش مرتين")
    else:
        verdict = f"أول انحراف في الخطوة {first_bad + 1} من {len(steps)}"
    return {"first_bad": first_bad, "propagated": propagated, "marks": marks,
            "score": score, "of": of, "notes": [s.get("_note") for s in steps],
            "verdict": verdict}


def grade_result_and_path(result_ok: bool, path_ok: bool,
                          weights: dict | None = None) -> dict:
    """النتيجة الصحيحة بطريق فيه خطأ بتاخد درجة النتيجة بس (البند ٧٨٣)."""
    w = {"result": 2.0, "path": 1.0}
    if weights:
        w.update(weights)
    score = (w["result"] if result_ok else 0.0) + (w["path"] if path_ok else 0.0)
    of = w["result"] + w["path"]
    if result_ok and path_ok:
        verdict = "النتيجة والطريق صح"
    elif result_ok:
        verdict = "النتيجة صح بس الطريق فيه خطأ — درجة الطريق ناقصة"
    elif path_ok:
        verdict = "الطريق سليم بس الناتج النهائي غلط — غلطة حسابية في الآخر"
    else:
        verdict = "النتيجة والطريق غلط"
    return {"score": score, "of": of, "result_ok": result_ok, "path_ok": path_ok,
            "verdict": verdict}


def first_deviation(steps) -> dict:
    """أول موضع انحراف حسابي، والخطوات بعده تُقيّم بتطبيقها على قيمتها (البند ٧٨٤)."""
    out = grade_steps(steps)
    idx = out["first_bad"]
    return {"index": idx,
            "label": (None if idx is None else f"الخطوة {idx + 1}"),
            "later_steps_judged_on_own_application": True,
            "verdict": out["verdict"]}


def penalize_once(errors, penalty: float = 1.0) -> dict:
    """خصم واحد لكل سبب أصلي مهما امتدت آثاره (البند ٧٨٥)."""
    seen = {}
    deductions = []
    for err in errors:
        cause = err.get("cause") or f"step-{err.get('step')}"
        if cause in seen:
            continue
        seen[cause] = True
        deductions.append({"cause": cause, "step": err.get("step"), "amount": penalty})
    total = penalty * len(deductions)
    repeats = len(errors) - len(deductions)
    if repeats > 0:
        verdict = f"خصم {total:g} مرة واحدة بس؛ {repeats} خطأ مترتب على نفس السبب متخصمش تاني"
    else:
        verdict = f"خصم {total:g} على {len(deductions)} خطأ مستقل"
    return {"deductions": deductions, "total": total, "repeats_skipped": repeats,
            "verdict": verdict}

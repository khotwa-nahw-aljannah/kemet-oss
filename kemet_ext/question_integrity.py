"""سلامة السؤال: المطلوبات المتعددة، استقلال الاختيارات، نطاق المقالي، الافتراضات
غير المسندة، اختلاف المصطلح، وحدات الفيزياء، اتساق الأرقام، الشروط الخفية،
تطبيع المعادلات، قابلية الحل، اتزان الصيغة الكيميائية، سياق الإعراب، الشاهد
النحوي، ووزن الشاهد العروضي.

بنود دفعة ٩ (high): ١٠٧٢–١٠٩١.
"""
from __future__ import annotations

import re

DEMAND_VERBS = ("اذكر", "عدد", "علل", "فسر", "قارن", "وضح", "اشرح", "حلل", "بين",
                "اذكر", "استنتج", "احسب", "صنف", "ميز", "اكتب")

# ------------------------------------------------------------- ١٠٧٢ المطلوبات

_VERB_RE = re.compile(
    r"(?:^|[\s،.:؛]|[وف])(" + "|".join(DEMAND_VERBS) + r")(?![\u0621-\u064a])")


def multi_demands(stem: str) -> dict:
    """أكتر من فعل طلب في سؤال واحد محتاج تحديد درجات كل جزء (البند ١٠٧٢)."""
    verbs = _VERB_RE.findall(str(stem or ""))
    unique = sorted(set(verbs))
    if len(unique) >= 2:
        return {"ok": False, "verbs": unique, "count": len(unique), "warn": True,
                "verdict": f"السؤال فيه {len(unique)} مطلوب ({'، '.join(unique)}) — حدد درجات كل جزء"}
    return {"ok": True, "verbs": unique, "count": len(unique),
            "verdict": ("مطلوب واحد واضح" if unique else "مفيش فعل طلب صريح")}


# ------------------------------------------------------------- ١٠٧٤ الاختيارات

def choice_independence(choices) -> dict:
    """كل اختيار عبارة مستقلة، والتداخل في الشروط بيتحسم قبل النشر (البند ١٠٧٤)."""
    rows = [str(c or "").strip() for c in choices or []]
    if len(rows) < 2:
        return {"ok": False, "verdict": "أقل من اختيارين — مش سؤال اختيار متعدد"}
    empty = [i + 1 for i, r in enumerate(rows) if not r]
    if empty:
        return {"ok": False, "empty": empty,
                "verdict": f"اختيار فاضي في الموضع {empty[0]} — مرفوض"}
    overlaps = []
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            shared = set(re.findall(r"\S+", rows[i])) & set(re.findall(r"\S+", rows[j]))
            shared = {w for w in shared if len(w) > 3}
            if len(shared) >= 3:
                overlaps.append({"pair": [i + 1, j + 1], "shared": sorted(shared)[:4]})
    if overlaps:
        return {"ok": False, "overlaps": overlaps, "needs_decision": True,
                "verdict": f"{len(overlaps)} زوج اختيارات شروطهم متداخلة — محتاج حسم قبل النشر"}
    return {"ok": True, "overlaps": [], "verdict": f"{len(rows)} اختيار مستقل"}


# ------------------------------------------------------------- ١٠٧٩ المقالي

def essay_scope(question: dict) -> dict:
    """السؤال المقالي الطويل لازم حدود إجابة وعدد عناصر ونطاق مصدر (البند ١٠٧٩)."""
    stem = str(question.get("stem", ""))
    long_essay = question.get("type") == "مقالي" and len(stem) > 120
    if not long_essay:
        return {"ok": True, "verdict": "مش مقالي طويل — مش محتاج الحقول دي"}
    missing = [f for f in ("answer_bounds", "expected_items", "source_scope")
               if question.get(f) in (None, "", [], 0)]
    if missing:
        return {"ok": False, "missing": missing, "blocked": True,
                "verdict": "ناقص: " + "، ".join(missing) + " — مرفوض للنشر"}
    return {"ok": True, "missing": [], "verdict": "حدود الإجابة والعناصر والنطاق محددة"}


# ------------------------------------------------------------- ١٠٨٠ الافتراضات

def assumption_check(givens, sources) -> dict:
    """كل معطى لازم موضع مصدر مسجل، والافتراض غير المسند بيرفض السؤال (البند ١٠٨٠)."""
    index = {s["id"]: s for s in sources or []}
    unsourced = []
    for given in givens or []:
        if not isinstance(given, dict):
            unsourced.append({"given": str(given), "why": "معطى من غير موضع"})
            continue
        ref = given.get("source_id")
        if not ref or ref not in index:
            unsourced.append({"given": given.get("text", ""), "why": "مفيش موضع مصدر مسجل"})
    if unsourced:
        return {"ok": False, "unsourced": unsourced,
                "verdict": f"{len(unsourced)} معطى محتاج افتراض مش مسند — مرفوض"}
    return {"ok": True, "unsourced": [],
            "verdict": f"كل المعطيات ({len(list(givens or []))}) مسندة لموضع"}


# ------------------------------------------------------------- ١٠٨١ المصطلح

def term_consistency(question: dict, dictionary: dict) -> dict:
    """أسماء المفهوم المعتمدة في المادة، والاختلاف غير الموثق تنبيه (البند ١٠٨١)."""
    approved = {str(v) for v in (dictionary or {}).values()}
    if not approved:
        return {"ok": True, "verdict": "قاموس المادة فاضي — مفيش مقارنة"}
    text = " ".join([str(question.get("stem", ""))] +
                    [str(c) for c in question.get("choices") or []])
    documented = set(question.get("documented_aliases") or [])
    unknown = []
    for term in dictionary or {}:
        variants = [term, str(dictionary[term])]
        for variant in variants:
            if variant in text and variant not in approved and variant not in documented:
                unknown.append(variant)
    if unknown:
        return {"ok": False, "terms": sorted(set(unknown)), "warn": True,
                "verdict": "مصطلح مش معتمد: " + "، ".join(sorted(set(unknown)))}
    return {"ok": True, "terms": [], "verdict": "المصطلحات مطابقة للقاموس"}


# ------------------------------------------------------------- ١٠٨٢–١٠٨٥ الفيزياء

UNIT_KINDS = {
    "سرعة": ("m/s", "km/h", "m s^-1"),
    "تسارع": ("m/s^2", "m s^-2"),
    "قوة": ("N", "newton", "نيوتن"),
    "شغل": ("J", "joule", "جول"),
    "طاقة": ("J", "joule", "جول"),
    "قدرة": ("W", "watt", "واط"),
    "ضغط": ("Pa", "pascal", "باسكال"),
    "كثافة": ("kg/m^3",),
    "كتلة": ("kg", "g", "كجم", "جرام"),
}


def physics_units(quantity: str, unit: str, answer_unit: str = "") -> dict:
    """وحدة الناتج لازم تطابق نوع الكمية المطلوبة (البند ١٠٨٢)."""
    allowed = UNIT_KINDS.get(str(quantity or "").strip())
    if not allowed:
        return {"ok": False, "verdict": f"نوع كمية غير معروف: {quantity}"}
    check = str(answer_unit or unit or "").strip()
    if not check:
        return {"ok": False, "verdict": "مفيش وحدة للناتج — مرفوض"}
    if check not in allowed:
        return {"ok": False, "unit": check, "allowed": list(allowed),
                "verdict": f"وحدة {check} مش وحدة {quantity} (المسموح: {'، '.join(allowed)})"}
    return {"ok": True, "unit": check, "verdict": f"{check} وحدة صحيحة لـ{quantity}"}


def numeric_consistency(computed: float, stored: float, tolerance: float = 0.01) -> dict:
    """إعادة حساب الناتج محليًا ومقارنته بالمحفوظ بهامش (البند ١٠٨٣)."""
    try:
        diff = abs(float(computed) - float(stored))
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "قيمة غير رقمية — مفيش مقارنة"}
    limit = abs(float(tolerance)) * max(1.0, abs(float(stored))) if tolerance < 1 else float(tolerance)
    if diff > limit:
        return {"ok": False, "computed": computed, "stored": stored, "diff": round(diff, 6),
                "verdict": f"فرق {diff:.4g} أكبر من الهامش — الإجابة المحفوظة مش مطابقة"}
    return {"ok": True, "diff": round(diff, 6),
            "verdict": f"مطابق بهامش {diff:.4g}"}


TEMPLATE_CONDITIONS = {
    "سقوط حر": ("إهمال مقاومة الهواء",),
    "حركة على مستوى مائل": ("إهمال الاحتكاك",),
    "اتزان": ("محصلة القوى صفر",),
    "دائرة كهربية": ("إهمال المقاومة الداخلية",),
}


def hidden_conditions(template: str, stem: str, source_assumptions=()) -> dict:
    """شروط الحل الخفية لازم تكون في السؤال أو في فرضيات المصدر (البند ١٠٨٤)."""
    needed = TEMPLATE_CONDITIONS.get(str(template or "").strip())
    if not needed:
        return {"ok": True, "verdict": "قالب من غير شروط مسجلة"}
    declared = str(stem or "") + " " + " ".join(str(a) for a in source_assumptions or [])
    missing = [c for c in needed if c not in declared]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "شروط ناقصة: " + "، ".join(missing)}
    return {"ok": True, "missing": [], "verdict": "كل الشروط الخفية معلنة"}


def normalize_equation(text: str) -> dict:
    """تمثيل نصي منظم للمعادلة للمقارنة بين السؤال والإجابة والمرجع (البند ١٠٨٥)."""
    raw = str(text or "").strip()
    if not raw:
        return {"ok": False, "verdict": "معادلة فاضية"}
    out = raw.replace("×", "*").replace("·", "*").replace("÷", "/")
    out = out.replace("−", "-").replace("–", "-")
    out = re.sub(r"\s+", "", out)
    out = out.replace("*", "")
    return {"ok": True, "normalized": out, "verdict": f"المعادلة اتطبيعت لـ{out}"}


def equation_match(question_eq: str, answer_eq: str, reference_eq: str = "") -> dict:
    """المعادلة في السؤال والإجابة والمرجع لازم تكون نفس التمثيل (البند ١٠٨٥)."""
    a = normalize_equation(question_eq)
    b = normalize_equation(answer_eq)
    if not (a["ok"] and b["ok"]):
        return {"ok": False, "verdict": "معادلة ناقصة — مفيش مقارنة"}
    if a["normalized"] != b["normalized"]:
        return {"ok": False, "question": a["normalized"], "answer": b["normalized"],
                "verdict": "المعادلة في السؤال مختلفة عن الإجابة"}
    if reference_eq:
        c = normalize_equation(reference_eq)
        if c["ok"] and c["normalized"] != a["normalized"]:
            return {"ok": False, "reference": c["normalized"],
                    "verdict": "المعادلة مختلفة عن المرجع"}
    return {"ok": True, "normalized": a["normalized"], "verdict": "المعادلة متسقة"}


def solvability(unknowns: int, equations: int, constraints: int = 0) -> dict:
    """مجاهيل أكتر من معادلات = مفيش حل وحيد (البند ١٠٨٦)."""
    u, e, c = int(unknowns), int(equations), int(constraints)
    if u == 0:
        return {"ok": False, "state": "مفيش مجهول",
                "verdict": "المسألة من غير مجهول — مش مسألة"}
    if e + c < u:
        return {"ok": False, "state": "ناقص", "unknowns": u, "equations": e + c,
                "verdict": f"{u} مجهول مقابل {e + c} معادلة/قيد — مفيش حل وحيد"}
    if e + c > u:
        return {"ok": False, "state": "زائد", "unknowns": u, "equations": e + c,
                "verdict": "معادلات أكتر من المجاهيل — احتمال عدم اتساق"}
    return {"ok": True, "state": "حل وحيد", "verdict": f"{u} مجهول و{u} معادلة"}


# ------------------------------------------------------------- ١٠٨٧ الكيمياء

_ELEMENT = re.compile(r"([A-Z][a-z]?)(\d*)")


def parse_formula(formula: str) -> dict:
    """محلل محلي بسيط للصيغة الكيميائية بعدد الذرات والشحنة (البند ١٠٨٧)."""
    text = str(formula or "").replace(" ", "")
    if not text:
        return {"ok": False, "verdict": "صيغة فاضية"}
    charge = 0
    match = re.search(r"\^?(\d*)([+-])$", text)
    if match:
        charge = int(match.group(1) or 1) * (1 if match.group(2) == "+" else -1)
        text = text[:match.start()]
    atoms = {}
    stack = [atoms]
    index = 0
    while index < len(text):
        char = text[index]
        if char in "([":
            stack.append({})
            index += 1
            continue
        if char in ")]":
            group = stack.pop()
            index += 1
            count_match = re.match(r"\d+", text[index:])
            mult = int(count_match.group(0)) if count_match else 1
            if count_match:
                index += len(count_match.group(0))
            for element, number in group.items():
                stack[-1][element] = stack[-1].get(element, 0) + number * mult
            continue
        match = _ELEMENT.match(text, index)
        if not match:
            return {"ok": False, "verdict": f"رمز غير معروف عند {char}"}
        element, number = match.group(1), int(match.group(2) or 1)
        stack[-1][element] = stack[-1].get(element, 0) + number
        index = match.end()
    if len(stack) != 1:
        return {"ok": False, "verdict": "أقواس غير مقفولة"}
    return {"ok": True, "atoms": atoms, "charge": charge,
            "verdict": f"{len(atoms)} عنصر بشحنة {charge}"}


def chemistry_balance(left, right) -> dict:
    """عدد الذرات والشحنة متساوي على الجانبين (البند ١٠٨٧)."""
    totals_left, totals_right = {}, {}
    charge_left = charge_right = 0
    for side, target in ((left, totals_left), (right, totals_right)):
        for formula in side or []:
            parsed = parse_formula(formula)
            if not parsed["ok"]:
                return {"ok": False, "bad": formula, "verdict": parsed["verdict"]}
            for element, count in parsed["atoms"].items():
                target[element] = target.get(element, 0) + count
            if side is left:
                charge_left += parsed["charge"]
            else:
                charge_right += parsed["charge"]
    diff = {e: (totals_left.get(e, 0), totals_right.get(e, 0))
            for e in set(totals_left) | set(totals_right)
            if totals_left.get(e, 0) != totals_right.get(e, 0)}
    if diff:
        return {"ok": False, "diff": diff,
                "verdict": "المعادلة مش متزنة في: " + "، ".join(sorted(diff))}
    if charge_left != charge_right:
        return {"ok": False, "charge": (charge_left, charge_right),
                "verdict": f"الشحنة مش متزنة ({charge_left} مقابل {charge_right})"}
    return {"ok": True, "atoms": totals_left, "charge": charge_left,
            "verdict": "المعادلة متزنة ذرات وشحنة"}


# ------------------------------------------------------------- ١٠٨٩–١٠٩١ العربية

def irab_context(sentence: str, target: str, marked: bool = True) -> dict:
    """الجملة الأصلية كاملة والكلمة المستهدفة محددة، وإلا السؤال مرفوض (البند ١٠٨٩)."""
    text = str(sentence or "")
    word = str(target or "")
    if not word:
        return {"ok": False, "verdict": "مفيش كلمة مستهدفة"}
    if word not in text:
        return {"ok": False, "verdict": f"الكلمة {word} مش في الجملة المحفوظة"}
    if not marked:
        return {"ok": False, "verdict": "الكلمة مش محددة في الجملة — احتمال لبس"}
    if len(text.split()) < 3:
        return {"ok": False, "verdict": "الجملة أقصر من إنها تحدد الوظيفة الإعرابية"}
    return {"ok": True, "verdict": "الجملة كاملة والكلمة محددة"}


def grammar_witness(witness: dict) -> dict:
    """الشاهد النحوي: نص ومصدر وموضع الاستدلال المحدد (البند ١٠٩٠)."""
    missing = [f for f in ("text", "source", "evidence_position")
               if not str(witness.get(f) or "").strip()]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "الشاهد ناقص: " + "، ".join(missing)}
    return {"ok": True, "verdict": "الشاهد موثق بموضع استدلال"}


def prosody_check(verse: str, approved_variant: str, taqti: str) -> dict:
    """النص المضبوط مقابل الرواية المعتمدة والتقطيع (البند ١٠٩١)."""
    text = str(verse or "").strip()
    if not text:
        return {"ok": False, "verdict": "مفيش نص للبيت"}
    diacritics = sum(1 for ch in text if "\u064b" <= ch <= "\u0652")
    if diacritics < len(text) // 6:
        return {"ok": False, "verdict": "النص مش مضبوط بالشكل — مرفوض للعروض"}
    if approved_variant and text != approved_variant:
        return {"ok": False, "verdict": "النص مش مطابق للرواية المعتمدة"}
    units = [u for u in str(taqti or "").split() if u]
    if not units:
        return {"ok": False, "verdict": "مفيش تقطيع محفوظ — مفيش مقارنة"}
    bad = [u for u in units if u not in ("فعولن", "مفاعيلن", "مفاعلتن", "فاعلاتن",
                                         "مستفعلن", "متفاعلن", "فاعلن", "فعِلن", "مفعولن")]
    if bad:
        return {"ok": False, "bad": bad, "verdict": "تفعيلة مش معروفة: " + "، ".join(bad)}
    return {"ok": True, "units": len(units), "verdict": f"النص مضبوط ومقطّع على {len(units)} تفعيلة"}

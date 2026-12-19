"""فحص صحة الحل والبرهان، والمعادلات الكيميائية، وسند كل خصم، وأمانة الاقتباس والإحالة.

البنود ٧٩٣–٨٠٥ من دفعة ٧. القاعدة الحاكمة: مفيش خصم من غير سند، ومفيش اقتباس مش موجود
في نص الطالب حرفيًا، ومفيش إحالة صفحة مش متحقّقة من المصدر.
"""
from __future__ import annotations

import re
from fractions import Fraction

from .mathcheck import equivalent, parse_value, to_western

# ---------------------------------------------------------------- تطبيع نصي

_DIACRITICS = re.compile(r"[\u064b-\u0652\u0670\u0640]")


def _flat(text: str) -> str:
    """تطبيع للمقارنة: بدون تشكيل ولا علامات ولا فروق مسافات."""
    body = _DIACRITICS.sub("", str(text or ""))
    body = body.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    body = re.sub(r"[^\w\u0621-\u064a]+", " ", body)
    return re.sub(r"\s+", " ", body).strip().lower()


def _words(text: str) -> set[str]:
    return {w for w in _flat(text).split() if len(w) > 1}


_PREFIXES = ("وال", "بال", "كال", "فال", "ال", "و", "ب", "ل", "ف")


def _stems(text: str) -> set[str]:
    """جذور الكلمات بدون «ال» وحروف الجر الملتصقة — عشان «الوحدة» تلقى «بوحدة»."""
    out = set()
    for word in _flat(text).split():
        if len(word) < 3:
            continue
        stem = word
        for pre in _PREFIXES:
            if stem.startswith(pre) and len(stem) - len(pre) >= 3:
                stem = stem[len(pre):]
                break
        out.add(stem)
    return out


def _covered_by(words: set[str], text: str, threshold: float = 0.5) -> bool:
    """هل نص في الكلمات دي بنسبة threshold، مع تسامح في السوابق؟"""
    if not words:
        return False
    stems = _stems(text)
    hits = 0
    for word in words:
        stem = word
        for pre in _PREFIXES:
            if stem.startswith(pre) and len(stem) - len(pre) >= 3:
                stem = stem[len(pre):]
                break
        if stem in stems or any(stem in other or other in stem for other in stems if len(other) > 2):
            hits += 1
    return hits / len(words) >= threshold


# ---------------------------------------------------------------- ٧٩٣ الحلول الناقصة

def missing_solutions(student_solutions, model_solutions,
                      expected_count: int | None = None) -> dict:
    """يذكر جذر وينسى الباقي: بيقارن مجموعة الحلول لا أول حل (البند ٧٩٣)."""
    def values(items):
        out = []
        for item in items:
            got = parse_value(item)
            out.append(got["value"] if got["ok"] else str(item).strip())
        return out

    got = values(student_solutions)
    want = values(model_solutions)
    missing = [w for w in want if w not in got]
    extra = [g for g in got if g not in want]
    count = expected_count if expected_count is not None else len(want)
    if missing and got:
        verdict = (f"ذكر {len(got)} من {count} حل — ناقص: "
                   + "، ".join(str(m) for m in missing))
    elif missing:
        verdict = f"مفيش حلول — المطلوب {count}"
    elif extra:
        verdict = "الحلول كلها موجودة، وفيه حلول زيادة: " + "، ".join(str(e) for e in extra)
    else:
        verdict = f"الحلول كاملة ({len(want)} من {count})"
    return {"missing": missing, "extra": extra, "count": count,
            "complete": not missing, "verdict": verdict}


# ---------------------------------------------------------------- ٧٩٤ البرهان من بدايته

def first_unjustified(transitions) -> dict:
    """أول انتقال في البرهان مش مبني على قاعدة أو معطى (البند ٧٩٤).

    كل انتقال: {"claim": العبارة, "basis": القاعدة أو المعطى اللي بيسندها}
    """
    for i, step in enumerate(transitions):
        claim = str(step.get("claim") or "").strip()
        basis = str(step.get("basis") or "").strip()
        if not basis:
            return {"index": i, "claim": claim, "proven": False,
                    "verdict": f"الانتقال {i + 1} مش مبني على قاعدة ولا معطى — "
                               f"«{claim}» قفزة غير مبررة"}
    return {"index": None, "claim": "", "proven": True,
            "verdict": "كل انتقال في البرهان مسنود بقاعدة أو معطى"}


# ---------------------------------------------------------------- ٧٩٥ البرهان الدائري

def circular_proof(transitions, conclusion: str) -> dict:
    """هل استُخدم المطلوب إثباته كمسلمة وسط البرهان؟ (البند ٧٩٥)"""
    want = _words(conclusion)
    if not want:
        return {"circular": False, "index": None, "verdict": "مفيش عبارة مطلوب إثباتها"}
    for i, step in enumerate(transitions):
        claim = str(step.get("claim") or "")
        got = _words(claim)
        if not got:
            continue
        overlap = len(want & got) / max(1, len(want))
        if overlap >= 0.8:
            return {"circular": True, "index": i, "claim": claim,
                    "verdict": f"الانتقال {i + 1} بيفترض نفس النتيجة المطلوب إثباتها — "
                               f"البرهان دايري"}
    return {"circular": False, "index": None, "verdict": "مفيش افتراض للمطلوب داخل البرهان"}


# ---------------------------------------------------------------- ٧٩٧ الكيمياء

ELEMENTS = set("""H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni
Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd
Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U
Np Pu Am Cm Bk Cf Es Fm Md No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og""".split())

_FORMULA_GROUP = re.compile(r"\(([^()]*)\)(\d*)|([A-Z][a-z]?)(\d*)|(\d*)([+-])")


def _formula_atoms(formula: str) -> dict:
    """يعدّ ذرات الصيغة ويتحقق إن كل رمز عنصر حقيقي. يرفع ValueError لو الصيغة غلط."""
    body = str(formula).strip()
    if not body:
        raise ValueError("صيغة فاضية")
    counts: dict[str, int] = {}
    i = 0
    while i < len(body):
        ch = body[i]
        if ch in "()":
            if ch == "(":
                depth, j = 1, i + 1
                while j < len(body) and depth:
                    depth += {"(": 1, ")": -1}.get(body[j], 0)
                    j += 1
                if depth:
                    raise ValueError("قوس غير مقفول")
                inner = body[i + 1:j - 1]
                k = j
                while k < len(body) and body[k].isdigit():
                    k += 1
                mult = int(body[j:k] or 1)
                for sym, n in _formula_atoms(inner).items():
                    counts[sym] = counts.get(sym, 0) + n * mult
                i = k
                continue
            raise ValueError("قوس مقفول من غير فتح")
        m = re.match(r"[A-Z][a-z]?", body[i:])
        if not m:
            raise ValueError(f"رمز مش مفهوم: {body[i:]}")
        sym = m.group(0)
        if sym not in ELEMENTS:
            raise ValueError(f"{sym} مش عنصر كيميائي")
        i += len(sym)
        j = i
        while j < len(body) and body[j].isdigit():
            j += 1
        counts[sym] = counts.get(sym, 0) + int(body[i:j] or 1)
        i = j
    return counts


def _charge_of(species: str) -> int:
    """الشحنة في آخر الرمز: Fe^2+ أو Fe2+ أو SO4^2- (صفر لو مفيش)."""
    s = str(species).strip()
    m = re.search(r"\^\s*\{?\s*(\d*)\s*([+-])\s*\}?$", s)
    if m:
        value = int(m.group(1) or 1)
        return value if m.group(2) == "+" else -value
    m = re.search(r"(\d*)([+-])$", s)
    if m:
        value = int(m.group(1) or 1)
        return value if m.group(2) == "+" else -value
    return 0


def _split_side(side: str) -> list[str]:
    """يقسم طرف المعادلة على «+» مع تمييز علامة الشحنة عن علامة الجمع."""
    body = str(side).strip()
    if not body:
        raise ValueError("طرف فاضي")
    parts, buf, i = [], "", 0
    while i < len(body):
        ch = body[i]
        if ch != "+":
            buf += ch
            i += 1
            continue
        raw_before, before, after = body[:i], body[:i].rstrip(), body[i + 1:]
        # مسافة قبل «+» = علامة جمع، إلا لو الشحنة مكتوبة ^2+ (وقتها المسافة مش موجودة أصلاً)
        spaced = bool(raw_before) and raw_before[-1].isspace()
        tail = re.search(r"\^\s*\d*$", before) or before.endswith(("]", ")"))
        charge = bool(tail)
        if not charge and not spaced and before:
            at_end = not after.strip() or after.lstrip().startswith("+")
            charge = at_end and bool(re.search(r"[\w)\]]$", before))
        if charge:
            buf += ch
            i += 1
            continue
        parts.append(buf.strip())
        buf = ""
        i += 1
    parts.append(buf.strip())
    if any(not part for part in parts):
        raise ValueError("علامة + في غير موضعها أو طرف ناقص")
    return parts


def _species(text: str) -> tuple[str, int, int]:
    """(الصيغة, المعامل, الشحنة)"""
    body = text.strip()
    m = re.match(r"^(\d+)\s*(.+)$", body)
    coef = 1
    if m:
        coef, body = int(m.group(1)), m.group(2).strip()
    charge = _charge_of(body)
    body = re.sub(r"\^?\s*\{?\s*\d*\s*[+-]\s*\}?$", "", body).strip()
    return body, coef, charge


def chemical_check(equation: str) -> dict:
    """يتحقق من صيغ المواد الأول، وبعدين اتزان الذرات والشحنة (البند ٧٩٧)."""
    text = to_western(equation).replace("→", "->").replace("⟶", "->").replace("=", "->")
    if "->" not in text:
        return {"ok": False, "stage": "صيغة", "verdict": "المعادلة مكتوبة من غير سهم (->)"}
    left, right = text.split("->", 1)
    sides = {"left": [], "right": []}
    bad_formulas = []
    for side_name, side in (("left", left), ("right", right)):
        try:
            parts = _split_side(side)
        except ValueError as exc:
            return {"ok": False, "stage": "صيغة",
                    "verdict": f"المعادلة مكتوبة غلط في الطرف {'الأيسر' if side_name == 'left' else 'الأيمن'}: {exc}"}
        for raw in parts:
            formula, coef, charge = _species(raw)
            try:
                atoms = _formula_atoms(formula)
            except ValueError as exc:
                bad_formulas.append({"formula": formula, "why": str(exc)})
                continue
            sides[side_name].append({"raw": raw.strip(), "formula": formula,
                                     "coef": coef, "charge": charge, "atoms": atoms})
    if bad_formulas:
        names = "، ".join(b["formula"] for b in bad_formulas)
        return {"ok": False, "stage": "صيغة", "bad": bad_formulas,
                "verdict": f"صيغة المادة غلط: {names} — لازم تتصلّح قبل أي حساب اتزان"}
    counts = {}
    for side_name, sign in (("left", 1), ("right", -1)):
        for sp in sides[side_name]:
            for sym, n in sp["atoms"].items():
                counts[sym] = counts.get(sym, 0) + sign * n * sp["coef"]
    charge = 0
    for side_name, sign in (("left", 1), ("right", -1)):
        for sp in sides[side_name]:
            charge += sign * sp["charge"] * sp["coef"]
    unbalanced = {k: v for k, v in counts.items() if v != 0}
    if unbalanced:
        detail = "، ".join(f"{k} فرق {v:+d}" for k, v in sorted(unbalanced.items()))
        return {"ok": False, "stage": "اتزان", "unbalanced": unbalanced,
                "charge": charge, "sides": sides,
                "verdict": f"الذرات مش متزنة: {detail}"}
    if charge != 0:
        return {"ok": False, "stage": "شحنة", "unbalanced": {}, "charge": charge,
                "sides": sides,
                "verdict": f"الشحنة مش متزنة (فرق {charge:+d}) — الذرات متزنة بس الشحنة لا"}
    return {"ok": True, "stage": "تم", "unbalanced": {}, "charge": 0, "sides": sides,
            "verdict": "الصيغ صح والذرات والشحنة متزنة"}


# ---------------------------------------------------------------- ٧٩٩ القانون والتعويض

def law_substitution(law: str, values: dict, expected_units: dict) -> dict:
    """القانون صح مش معناه التعويض صح: كل قيمة في موضعها بوحدتها (البند ٧٩٩)."""
    used = set(re.findall(r"[A-Za-z]", law))
    rows, bad = [], []
    for var, raw in values.items():
        unit = expected_units.get(var)
        got = parse_value(raw)
        row = {"var": var, "raw": raw, "unit_ok": None, "in_law": var in used}
        if unit is None:
            row["unit_ok"] = None
        elif not got["ok"]:
            row["unit_ok"] = False
            bad.append(var)
        else:
            row["unit_ok"] = got["unit"] == unit
            if not row["unit_ok"]:
                bad.append(var)
        rows.append(row)
    missing = sorted(v for v in used if v not in values)
    law_ok = bool(used)
    if not law_ok:
        verdict = "مفيش قانون مكتوب"
    elif missing:
        verdict = "القانون مظبوط بس ناقص تعويض عن: " + "، ".join(missing)
    elif bad:
        detail = "، ".join(f"{v} (المطلوب {expected_units.get(v)})" for v in bad)
        verdict = f"القانون صح والتعويض غلط في: {detail}"
    else:
        verdict = "القانون صح وكل قيمة معوّضة في موضعها بوحدتها"
    return {"law_ok": law_ok, "rows": rows, "missing": missing, "bad_units": bad,
            "verdict": verdict}


# ---------------------------------------------------------------- ٨٠٠ الحل البديل

def accept_alternative(student_method: str, known_methods, result_ok: bool,
                       steps_consistent: bool = True) -> dict:
    """طريقة تانية صحيحة مش في النموذج: بتتقبل لو النتيجة صح والخطوات متسقة (٨٠٠)."""
    same_as_known = any(equivalent_free(student_method, m) for m in known_methods)
    if same_as_known:
        return {"accepted": True, "alternative": False,
                "verdict": "الطريقة مطابقة لواحدة من طرق النموذج"}
    if result_ok and steps_consistent:
        return {"accepted": True, "alternative": True,
                "verdict": "طريقة مختلفة عن النموذج، بس النتيجة صح والخطوات متسقة — مقبولة"}
    if result_ok:
        return {"accepted": False, "alternative": True,
                "verdict": "النتيجة صح بس الخطوات فيها تناقض — محتاجة مراجعة"}
    return {"accepted": False, "alternative": True,
            "verdict": "طريقة مختلفة والنتيجة مش صح — مش بتتقبل لكونها بديلة"}


def equivalent_free(a: str, b: str) -> bool:
    """مقارنة وصفية بين طريقتين مكتوبتين بالكلام."""
    wa, wb = _words(a), _words(b)
    if not wa or not wb:
        return False
    return len(wa & wb) / max(1, min(len(wa), len(wb))) >= 0.8


# ---------------------------------------------------------------- ٨٠١ سند الخصم

def require_basis(criterion: str, question: str = "", rubric: str = "") -> dict:
    """مفيش خصم على معيار مش مطلوب في السؤال ولا في مرجع التصحيح (البند ٨٠١)."""
    words = _words(criterion)
    if not words:
        return {"allowed": False, "verdict": "المعيار فاضي — مفيش خصم"}
    for source_name, source in (("السؤال", question), ("مرجع التصحيح", rubric)):
        if _covered_by(words, source):
            return {"allowed": True, "source": source_name,
                    "verdict": f"المعيار مسنود من {source_name}"}
    return {"allowed": False, "source": "",
            "verdict": "المعيار مش موجود في السؤال ولا في مرجع التصحيح — ممنوع الخصم بيه"}


def filter_deductions(criteria, question: str = "", rubric: str = "") -> dict:
    """يشيل المعايير اللي ملهاش سند قبل ما تتحوّل لخصم."""
    kept, dropped = [], []
    for item in criteria:
        text = item if isinstance(item, str) else str(item.get("text") or item.get("reason") or "")
        check = require_basis(text, question, rubric)
        (kept if check["allowed"] else dropped).append(
            text if check["allowed"] else {"text": text, "why": check["verdict"]})
    verdict = (f"خصم على {len(kept)} معيار مسنود؛ {len(dropped)} معيار اتشال لعدم وجود سند"
               if dropped else f"كل المعايير ({len(kept)}) مسنودة")
    return {"kept": kept, "dropped": dropped, "verdict": verdict}


# ---------------------------------------------------------------- ٨٠٢ بطاقة الدرجة الكاملة

def full_mark_card(rows, reference: str = "") -> dict:
    """الطالب اللي خد الدرجة الكاملة يعرف ليه (البند ٨٠٢)."""
    lines = []
    for row in rows:
        point = row.get("point") or row.get("text") or ""
        quote = row.get("quote") or ""
        ref = row.get("reference") or reference
        line = f"✔ {point}"
        if quote:
            line += f" — من إجابتك: «{quote}»"
        if ref:
            line += f" ({ref})"
        lines.append(line)
    verdict = ("درجتك كاملة لأن كل عنصر مطلوب موجود في إجابتك" if rows
               else "مفيش عناصر لعرضها")
    return {"lines": lines, "count": len(lines), "verdict": verdict}


# ---------------------------------------------------------------- ٨٠٣ أمانة الاقتباس

def freeze_answer(text: str) -> dict:
    """نسخة ثابتة من نص الطالب قبل أي معالجة، ببصمة."""
    import hashlib

    body = str(text or "")
    return {"text": body, "sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
            "length": len(body)}


def quote_in_answer(frozen: dict, quote: str) -> dict:
    """كل اقتباس لازم يكون موجود حرفيًا في النص المجمّد (البند ٨٠٣)."""
    original = frozen.get("text") if isinstance(frozen, dict) else str(frozen)
    original = original or ""
    q = str(quote or "")
    if not q.strip():
        return {"found": False, "exact": False, "verdict": "اقتباس فاضي"}
    if q in original:
        return {"found": True, "exact": True, "verdict": "الاقتباس موجود حرفيًا"}
    squashed = lambda s: re.sub(r"\s+", " ", s).strip()
    if squashed(q) in squashed(original):
        return {"found": True, "exact": False,
                "verdict": "الاقتباس موجود بس بمسافات مختلفة — مش حرفي"}
    if _flat(q) in _flat(original):
        return {"found": True, "exact": False,
                "verdict": "الاقتباس موجود بعد تجاهل التشكيل — مش حرفي، لازم يتحوّل لنص الطالب نفسه"}
    return {"found": False, "exact": False, "verdict": "الاقتباس مش موجود في إجابة الطالب — ممنوع يتعرض"}


def audit_quotes(frozen: dict, quotes) -> dict:
    """يفحص كل اقتباسات التقرير مرة واحدة."""
    bad = []
    for q in quotes:
        check = quote_in_answer(frozen, q)
        if not check["exact"]:
            bad.append({"quote": q, "why": check["verdict"]})
    verdict = ("كل الاقتباسات حرفية" if not bad
               else f"{len(bad)} اقتباس مش حرفي — لازم يتصلّح قبل عرض التقرير")
    return {"bad": bad, "clean": not bad, "verdict": verdict}


# ---------------------------------------------------------------- ٨٠٤ إحالة الصفحة

def verify_page_ref(file_id: str, page: int, quote: str, pages: dict) -> dict:
    """الإحالة للصفحة لازم تتأكد من المصدر نفسه، وإلا تتصلّح (البند ٨٠٤)."""
    text = (pages or {}).get(page)
    if text is None:
        return {"ok": False, "file_id": file_id, "page": page,
                "verdict": f"الصفحة {page} مش موجودة في الملف — الإحالة مش متحقّقة"}
    if quote_in_answer({"text": text}, quote)["exact"]:
        return {"ok": True, "file_id": file_id, "page": page,
                "verdict": f"الإحالة صح: صفحة {page} من {file_id}"}
    for other_page, other_text in (pages or {}).items():
        if quote_in_answer({"text": other_text or ""}, quote)["exact"]:
            return {"ok": False, "file_id": file_id, "page": page, "actual_page": other_page,
                    "verdict": f"المعلومة في صفحة {other_page} مش {page} — الإحالة بتتصحّح"}
    return {"ok": False, "file_id": file_id, "page": page, "actual_page": None,
            "verdict": "النص مش موجود في الملف — الإحالة مرفوضة"}


# ---------------------------------------------------------------- ٨٠٥ نسخة المنهج

def curriculum_stamp(name: str, edition: str, year: str, checksum: str = "") -> dict:
    """ترويسة إثبات نسخة المنهج اللي اتصحّح عليها (البند ٨٠٥)."""
    missing = [label for label, value in
               (("اسم الكتاب", name), ("الطبعة", edition), ("العام الدراسي", year))
               if not str(value or "").strip()]
    if missing:
        return {"proven": False, "missing": missing, "line": "",
                "verdict": "ناقص إثبات: " + "، ".join(missing) + " — مفيش تصحيح من غيرها"}
    line = f"{name} — طبعة {edition} — {year}"
    if checksum:
        line += f" (بصمة {str(checksum)[:12]})"
    return {"proven": True, "missing": [], "line": line,
            "verdict": f"التصحيح على {line}"}

# ---------------------------------------------------------------- ٧٩٦ اتساق الرموز

def symbol_consistency(definitions: dict, uses) -> dict:
    """كل رمز بيفضل بمعناه من أول خطوة لآخرها (البند ٧٩٦).

    definitions: {الرمز: معناه من السؤال أو المنهج}
    uses: [{"symbol": الرمز, "means": المعنى اللي استخدمه بيه, "step": رقم}]
    """
    conflicts = []
    for use in uses:
        sym = str(use.get("symbol") or "").strip()
        meant = str(use.get("means") or "").strip()
        expected = definitions.get(sym)
        if expected is None:
            conflicts.append({"symbol": sym, "step": use.get("step"),
                              "why": "الرمز مش معرّف في السؤال"})
            continue
        if meant and not _covered_by(_words(expected), meant, 0.5) and \
                not _covered_by(_words(meant), expected, 0.5):
            conflicts.append({"symbol": sym, "step": use.get("step"),
                              "why": f"الرمز {sym} معناه {expected} مش {meant}"})
    if not conflicts:
        return {"consistent": True, "conflicts": [], "verdict": "كل رمز مستعمل بمعناه"}
    first = conflicts[0]
    return {"consistent": False, "conflicts": conflicts,
            "verdict": f"الرمز {first['symbol']} اتغيّر معناه في الخطوة {first.get('step')} — "
                       f"{first['why']}"}


# ---------------------------------------------------------------- ٧٩٨ حالة المادة

STATES = {
    "ص": "صلب", "s": "صلب", "صلب": "صلب",
    "س": "سائل", "l": "سائل", "سائل": "سائل",
    "غ": "غاز", "g": "غاز", "غاز": "غاز",
    "م": "محلول مائي", "aq": "محلول مائي", "محلول": "محلول مائي",
}


def state_score(symbol, expected_state: str, state_weight: float = 0.25) -> dict:
    """الرمز صح والحالة غلط: درجة الرمز تفضل (البند ٧٩٨)."""
    got = STATES.get(str(expected_state or "").strip().lower(), str(expected_state or "").strip())
    raw = str(symbol or "").strip()
    m = re.match(r"^([A-Za-z0-9()\[\]+\-\u0621-\u064a]+?)\s*\(([^)]+)\)$", raw)
    shown_symbol, shown_state = (m.group(1), m.group(2)) if m else (raw, "")
    state = STATES.get(shown_state.strip().lower(), shown_state.strip())
    symbol_ok = bool(shown_symbol)
    state_ok = bool(state) and state == got
    of = 1.0 + state_weight
    score = (1.0 if symbol_ok else 0.0) + (state_weight if state_ok else 0.0)
    if not state:
        verdict = f"الرمز مكتوب من غير حالة مادة — المطلوب {got}"
    elif state_ok:
        verdict = f"الرمز والحالة ({got}) صح"
    else:
        verdict = f"الرمز صح بس الحالة {state} مش {got} — الدرجة ناقصة وزن الحالة بس"
    return {"symbol_ok": symbol_ok, "state_ok": state_ok, "state": state,
            "expected_state": got, "score": round(score, 4), "of": of, "verdict": verdict}

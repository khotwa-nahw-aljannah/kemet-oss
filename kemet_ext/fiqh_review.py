"""مراجعة الفقه والحديث: حدود المطلوب في التخريج، اختلاف الرواية، اصطلاح المذهب،
نسبة القول، تماثل المقارنة، نسبة التعليل، المصطلح المختلف فيه، أوجه القراءة،
اختلاف الضبط، تفريع المقالي، دقة المصطلح، السؤال المركب، الاعتماد على سؤال سابق،
وصيغة الأمر مقابل مخرجات الإجابة.

بنود دفعة ٩ (high): ١٠٩٢–١١١٠.
"""
from __future__ import annotations

import re

TAKHREEJ_KINDS = ("عزو", "دراسة الإسناد", "حكم")

MADHHABS = ("حنفي", "مالكي", "شافعي", "حنبلي")

COMPARISON_FIELDS = ("مسألة", "حكم", "شرط", "دليل")

ABSOLUTE_WORDS = ("دائمًا", "دائما", "جميعًا", "جميعا", "لا خلاف", "بالإجماع", "بالاجماع")

_ABS_RE = re.compile(
    r"(?<![\u0621-\u064a])(" + "|".join(ABSOLUTE_WORDS) + r")(?![\u0621-\u064a])")

VERB_OUTPUTS = {
    "استخرج": ("نص", "اقتباس", "عبارة"),
    "استنبط": ("استنتاج", "حكم", "معنى"),
    "علل": ("سبب", "تعليل"),
    "قارن": ("فروق", "أوجه", "مقارنة"),
    "اذكر": ("قائمة", "عناصر"),
    "عدد": ("قائمة", "عناصر"),
    "احكم": ("حكم", "درجة"),
}

REFERRAL = re.compile(
    r"(?<![\u0621-\u064a])(كما سبق|السؤال السابق|في السؤال رقم|كما تقدم|على ما مر)(?![\u0621-\u064a])")


def takhreej_scope(question: dict, answer: dict) -> dict:
    """المطلوب في التخريج محدد، والإجابة متزيدش أحكام مش مطلوبة (البند ١٠٩٢)."""
    required = str(question.get("required") or "").strip()
    if required not in TAKHREEJ_KINDS:
        return {"ok": False, "verdict": f"المطلوب في التخريج غير محدد ({required or 'فاضي'})"}
    covered = answer.get("covers") or []
    if required not in covered:
        return {"ok": False, "missing": required,
                "verdict": f"الإجابة مش مغطية المطلوب: {required}"}
    unknown = [c for c in covered if c not in TAKHREEJ_KINDS]
    if unknown:
        return {"ok": False, "extra": unknown,
                "verdict": "الإجابة فيها أحكام مش مطلوبة: " + "، ".join(unknown)}
    extra = [c for c in covered if c != required]
    if extra:
        return {"ok": False, "extra": extra,
                "verdict": "الإجابة زادت عن المطلوب: " + "، ".join(extra)}
    return {"ok": True, "verdict": f"الإجابة على قدر المطلوب ({required}) بس"}


def narration_variant(question: dict, answers) -> dict:
    """كل إجابة مربوطة برواية معتمدة، والاختلاف اللفظي بيتكشف قبل النشر (البند ١٠٩٣)."""
    approved = {v["id"]: v for v in question.get("variants") or []}
    if not approved:
        return {"ok": False, "verdict": "مفيش رواية معتمدة مسجلة للسؤال"}
    problems = []
    for answer in answers or []:
        variant = approved.get(answer.get("variant_id"))
        if not variant:
            problems.append({"answer": answer.get("id"), "why": "رواية مش معتمدة"})
            continue
        if variant.get("text") and answer.get("text") and variant["text"] != answer["text"]:
            problems.append({"answer": answer.get("id"), "why": "لفظ مختلف عن الرواية"})
    if problems:
        return {"ok": False, "problems": problems,
                "verdict": f"{len(problems)} إجابة مربوطة برواية مختلفة أو غير معتمدة"}
    return {"ok": True, "problems": [], "verdict": "كل إجابة على روايتها المعتمدة"}


def madhhab_terms(question: dict, term_uses: dict) -> dict:
    """المصطلح اللي بيتستخدم في أكتر من مذهب لازم يتحدد مذهبه (البند ١٠٩٤)."""
    madhhab = question.get("madhhab")
    text = str(question.get("stem", ""))
    ambiguous = [t for t, uses in (term_uses or {}).items()
                 if len(set(uses)) > 1 and t in text]
    if ambiguous and madhhab not in MADHHABS:
        return {"ok": False, "terms": ambiguous, "needs_madhhab": True,
                "verdict": "مصطلح مختلف فيه (" + "، ".join(ambiguous) + ") — حدد المذهب"}
    return {"ok": True, "terms": ambiguous, "madhhab": madhhab or "",
            "verdict": ("المصطلح محدد بمذهب " + madhhab) if ambiguous else "مفيش مصطلح مختلف فيه"}


def attribution(claim: dict) -> dict:
    """نسبة القول محتاجة مرجع وموضع يثبتها، وإلا مراجعة بشرية (البند ١٠٩٥)."""
    missing = [f for f in ("reference", "position") if not str(claim.get(f) or "").strip()]
    if missing:
        return {"ok": False, "missing": missing, "review": True,
                "verdict": "نسبة من غير " + "، ".join(missing) + " — للمراجعة البشرية"}
    return {"ok": True, "verdict": f"النسبة موثقة ({claim['reference']} — {claim['position']})"}


def comparison_symmetry(sides) -> dict:
    """كل طرف في المقارنة ليه نفس الحقول، ومفيش خانة بتقارن غير متكافئين (البند ١٠٩٦)."""
    rows = list(sides or [])
    if len(rows) != 2:
        return {"ok": False, "verdict": f"المقارنة محتاجة طرفين بالظبط (جاي {len(rows)})"}
    gaps = []
    for index, side in enumerate(rows):
        missing = [f for f in COMPARISON_FIELDS if not str(side.get(f) or "").strip()]
        if missing:
            gaps.append({"side": index + 1, "missing": missing})
    if gaps:
        return {"ok": False, "gaps": gaps,
                "verdict": "طرف ناقص حقول: " + "، ".join(gaps[0]["missing"])}
    if rows[0].get("مسألة") != rows[1].get("مسألة"):
        return {"ok": False, "verdict": "الطرفين بيتكلموا في مسألتين مختلفتين — مش مقارنة"}
    return {"ok": True, "verdict": "الطرفين متكافئين في الحقول والمسألة"}


def talil_fields(answer: dict) -> dict:
    """الحكم والسبب والعلة والحكمة في حقول مستقلة، ولكل نسبة مرجع (البند ١٠٩٧)."""
    missing = [f for f in ("حكم", "سبب", "علة", "حكمة") if f not in answer]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "حقول ناقصة في التعليل: " + "، ".join(missing)}
    unreferenced = [f for f in ("حكم", "سبب", "علة", "حكمة")
                    if not str(answer.get(f"مرجع_{f}") or "").strip()]
    if unreferenced:
        return {"ok": False, "unreferenced": unreferenced, "review": True,
                "verdict": "نسب من غير مرجع: " + "، ".join(unreferenced)}
    return {"ok": True, "verdict": "التعليل مفصول بأربعة حقول وكل نسبة لها مرجع"}


def dispute_tag(question: dict) -> dict:
    """وسم حالة المسألة، والألفاظ المطلقة مع المختلف فيه بتتراجع (البند ١٠٩٨)."""
    status = question.get("status")
    if status not in ("متفق عليها", "مختلف فيها", "محل تفصيل"):
        return {"ok": False, "verdict": "المسألة من غير وسم حالة (متفق/مختلف/محل تفصيل)"}
    absolutes = _ABS_RE.findall(str(question.get("stem", "")))
    if status != "متفق عليها" and absolutes:
        return {"ok": False, "status": status, "words": absolutes, "review": True,
                "verdict": "لفظ مطلق (" + "، ".join(absolutes) + ") في مسألة " + status}
    return {"ok": True, "status": status, "verdict": f"الوسم {status} وصياغة الرأس مناسبة"}


def qiraat_variants(question: dict, answer: dict) -> dict:
    """أوجه القراءة المعتمدة بمصادرها، والإجابة مربوطة بالوجه المقصود (البند ١٠٩٩)."""
    variants = {v["id"]: v for v in question.get("qiraat") or []}
    if not variants:
        return {"ok": True, "verdict": "السؤال مش متعلق بأوجه قراءة"}
    if answer.get("accepts_all_approved"):
        return {"ok": True, "verdict": "الإجابة بتقبل كل الأوجه المعتمدة"}
    chosen = answer.get("qiraa_id")
    if chosen and chosen in variants:
        if not str(variants[chosen].get("source") or "").strip():
            return {"ok": False, "verdict": f"الوجه {chosen} من غير مصدر"}
        return {"ok": True, "verdict": f"الإجابة على الوجه {chosen} بمصدره"}
    return {"ok": False, "verdict": "الإجابة مش محددة وجهًا ولا بتقبل الأوجه المعتمدة"}


def _strip_marks(text: str) -> str:
    return "".join(ch for ch in str(text) if not ("\u064b" <= ch <= "\u0652"))


def diacritics_diff(source: str, shown: str) -> dict:
    """اختلاف ضبط الكلمة بين النص المصدر والمعروض (البند ١١٠٠)."""
    src, out = str(source or ""), str(shown or "")
    if not src:
        return {"ok": False, "verdict": "مفيش نص مصدر مضبوط"}
    if _strip_marks(src) != _strip_marks(out):
        return {"ok": False, "verdict": "الحروف نفسها مختلفة — مش اختلاف ضبط بس"}
    diffs = []
    for index, (a, b) in enumerate(zip(src, out)):
        if a != b:
            diffs.append({"position": index, "source": a, "shown": b})
    if diffs:
        return {"ok": False, "diffs": diffs[:10],
                "verdict": f"{len(diffs)} موضع اتغير ضبطه عن المصدر"}
    return {"ok": True, "diffs": [], "verdict": "الضبط مطابق للمصدر"}


def essay_units(question: dict, units) -> dict:
    """وحدات إلزامية وتوضيحية، وكل وحدة مربوطة بجزء من السؤال (البند ١١٠١)."""
    parts = set(question.get("parts") or [])
    problems = []
    for unit in units or []:
        kind = unit.get("kind")
        if kind not in ("إلزامية", "توضيحية"):
            problems.append({"unit": unit.get("id"), "why": "نوع وحدة غير معروف"})
            continue
        if unit.get("part") not in parts:
            problems.append({"unit": unit.get("id"), "why": "مش مربوطة بجزء من السؤال"})
    if problems:
        return {"ok": False, "problems": problems,
                "verdict": f"{len(problems)} وحدة خارج نطاق التصحيح"}
    mandatory = sum(1 for u in units or [] if u.get("kind") == "إلزامية")
    return {"ok": True, "mandatory": mandatory, "total": len(list(units or [])),
            "verdict": f"{mandatory} وحدة إلزامية من {len(list(units or []))} كلها مربوطة بأجزاء السؤال"}


def term_precision(question: dict) -> dict:
    """المطلوب لفظ اصطلاحي ولا تفسير معنى، ولكل واحد معيار قبول (البند ١١٠٣)."""
    mode = question.get("required_mode")
    if mode not in ("لفظ اصطلاحي", "تفسير المعنى"):
        return {"ok": False, "verdict": "مش محدد: لفظ اصطلاحي ولا تفسير معنى"}
    field = "exact_term" if mode == "لفظ اصطلاحي" else "equivalent_meaning"
    if not str(question.get(field) or "").strip():
        return {"ok": False, "missing": field,
                "verdict": f"معيار القبول ناقص للسؤال ({mode})"}
    return {"ok": True, "mode": mode, "verdict": f"معيار قبول منفصل ({mode})"}


def two_source_question(parts, answer: dict) -> dict:
    """سؤال من مصدرين: لكل جزء مرجعه، والإجابة مبتنقلش حكم لسياق تاني (البند ١١٠٤)."""
    rows = list(parts or [])
    if len(rows) < 2:
        return {"ok": True, "verdict": "السؤال من مصدر واحد — مش محتاج فصل"}
    missing = [p.get("id") for p in rows if not str(p.get("reference") or "").strip()]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "أجزاء من غير مرجع: " + "، ".join(str(m) for m in missing)}
    rulings = answer.get("rulings") or []
    stray = [r for r in rulings if r.get("part") not in {p.get("id") for p in rows}]
    if stray:
        return {"ok": False, "stray": stray,
                "verdict": "حكم في الإجابة مش تابع لأي جزء من السؤال"}
    return {"ok": True, "verdict": "كل جزء بمرجعه وكل حكم تابع لجزئه"}


def prior_question_dependency(stem: str, dependency_id: str = "") -> dict:
    """إحالة لسؤال سابق: إما صيغة مستقلة أو اعتماد مسجل (البند ١١٠٧)."""
    hits = REFERRAL.findall(str(stem or ""))
    if not hits:
        return {"ok": True, "verdict": "السؤال مستقل"}
    if str(dependency_id or "").strip():
        return {"ok": True, "dependency": dependency_id, "words": hits,
                "verdict": f"اعتماد مسجل على السؤال {dependency_id}"}
    return {"ok": False, "words": hits, "blocked": True,
            "verdict": "السؤال محيل لسؤال تاني من غير تسجيل الاعتماد — لازم يتحول لصيغة مستقلة"}


def imperative_match(verb: str, answer: dict) -> dict:
    """فعل الطلب مقابل نوع المخرج الفعلي في الإجابة (البند ١١١٠)."""
    expected = VERB_OUTPUTS.get(str(verb or "").strip())
    if not expected:
        return {"ok": True, "verdict": f"الفعل {verb} مش في جدول المخرجات — مفيش مقارنة"}
    actual = str(answer.get("output_kind") or "")
    if actual not in expected:
        return {"ok": False, "verb": verb, "expected": list(expected), "actual": actual,
                "warn": True, "verdict": f"الفعل {verb} بيطلب {'/'.join(expected)} والإجابة {actual}"}
    return {"ok": True, "verb": verb, "actual": actual,
            "verdict": f"الفعل {verb} والإجابة {actual} متوافقين"}

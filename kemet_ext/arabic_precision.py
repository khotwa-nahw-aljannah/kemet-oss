"""دقة العربية في الإجابة: الإعراب التقديري وأسبابه، الجمل التي لها محل والتي لا محل
لها، أحكام النون الساكنة والتنوين والميم الساكنة، وطلب التعريف اللغوي أو الاصطلاحي.

بنود دفعة ٩ (high): ٩٦٥–٩٧١.
"""
from __future__ import annotations

import re

IRAAB_REASONS = {
    "التعذر": "الألف لا تقبل الحركة، فتُقدَّر الحركة على ما قبلها (الاسم المقصور)",
    "الثقل": "الواو والياء ثقيلتان في الحركة، فتُقدَّر الحركة عليهما (المنقوص والمعتل)",
    "المناسبة": "الحركة قُدِّرت لمناسبة الضمير المتصل بالفعل (الأفعال الخمسة)",
}

NOON_RULES = {
    "إظهار": {"letters": ("ء", "ه", "ع", "ح", "غ", "خ"),
              "note": "حروف الحلق، وتُظهر النون بغير غنة"},
    "إدغام بغنة": {"letters": ("ي", "ن", "م", "و"),
                   "note": "حروف (ينمو) مع بقاء الغنة"},
    "إدغام بغير غنة": {"letters": ("ل", "ر"),
                       "note": "اللام والراء بغير غنة"},
    "إقلاب": {"letters": ("ب",), "note": "النون الساكنة تُقلب ميمًا مخفاة عند الباء"},
    "إخفاء": {"letters": ("ص", "ذ", "ث", "ك", "ج", "ش", "ق", "س", "د", "ط", "ز",
                          "ف", "ت", "ض", "ظ"),
              "note": "باقي الحروف الخمسة عشر، مع غنة بمقدار حركتين"},
}

MEEM_RULES = {
    "إخفاء شفوي": {"letters": ("ب",), "note": "الميم الساكنة تُخفى عند الباء مع غنة"},
    "إدغام متماثلين": {"letters": ("م",), "note": "ميم ساكنة بعدها ميم متحركة بغنة"},
    "إظهار شفوي": {"letters": tuple("ءهعحغخفقكجشيسدطزذثصضظت"),
                   "note": "عند باقي الحروف، وتُظهر الميم بغير غنة"},
}

HAS_PLACE = ("خبر", "نعت", "صفة", "حال", "مفعول به", "مقول القول", "فاعل")
NO_PLACE = ("استئنافية", "صلة الموصول", "جواب الشرط الجازم", "جواب القسم", "تعليلية جوابية")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def estimate_iraab(word: str) -> dict:
    """نوع الإعراب: ظاهر أم مقدر، ولأي سبب (البند ٩٦٥)."""
    w = _norm(word)
    if not w:
        return {"ok": False, "verdict": "مفيش كلمة"}
    last = w[-1]
    if last in ("ا", "ى"):
        return {"ok": True, "word": word, "type": "مقدر", "reason": "التعذر",
                "note": IRAAB_REASONS["التعذر"],
                "verdict": "الحركة مقدرة للتعذر — ما تكتبش علامة ظاهرة"}
    if last in ("و", "ي") and len(w) > 2:
        return {"ok": True, "word": word, "type": "مقدر", "reason": "الثقل",
                "note": IRAAB_REASONS["الثقل"],
                "verdict": "الحركة مقدرة للثقل — اذكر السبب في الإجابة"}
    if re.search(r"(ون|ان|ين)$", w) and len(w) > 3:
        return {"ok": True, "word": word, "type": "مقدر", "reason": "المناسبة",
                "note": IRAAB_REASONS["المناسبة"],
                "verdict": "الحركة مقدرة لمناسبة الضمير — راجع الأفعال الخمسة"}
    return {"ok": True, "word": word, "type": "ظاهر", "reason": "",
            "verdict": "الإعراب ظاهر — تكتب العلامة نفسها"}


def iraab_reason_text(reason: str) -> dict:
    """نص سبب التقدير المطلوب كتابته في الإجابة (البند ٩٦٥)."""
    key = str(reason or "").strip()
    if key in IRAAB_REASONS:
        return {"ok": True, "reason": key, "text": IRAAB_REASONS[key]}
    return {"ok": False, "verdict": f"«{reason}» مش من أسباب التقدير الثلاثة"}


def check_iraab_answer(word: str, student_mark: str) -> dict:
    """كشف الخطأ الشائع: علامة ظاهرة لكلمة إعرابها مقدر (البند ٩٦٥)."""
    est = estimate_iraab(word)
    if not est["ok"]:
        return {"ok": False, "verdict": est["verdict"]}
    mark = str(student_mark or "").strip()
    if est["type"] == "مقدر" and mark and mark not in ("مقدر", "مقدرة", ""):
        return {"ok": False, "reason": est["reason"],
                "verdict": (f"«{word}» إعرابها مقدر ({est['reason']}) — "
                            f"ما ينفعش تكتب «{mark}» كعلامة ظاهرة")}
    if est["type"] == "ظاهر" and not mark:
        return {"ok": False, "verdict": f"«{word}» إعرابها ظاهر — لازم تكتب العلامة"}
    return {"ok": True, "verdict": "الإعراب مكتوب صح"}


def clause_place(clause: str, context: dict) -> dict:
    """هل للجملة محل إعرابي أم لا، وما هو (البند ٩٦٦)."""
    text = str(clause or "").strip()
    if not text:
        return {"ok": False, "verdict": "مفيش جملة"}
    ctx = context or {}
    kind = str(ctx.get("kind") or "").strip()
    if kind in NO_PLACE:
        return {"ok": True, "has_place": False, "place": "",
                "reason": f"{kind} — جملة لا محل لها من الإعراب",
                "verdict": f"جملة لا محل لها ({kind})"}
    if kind in HAS_PLACE:
        return {"ok": True, "has_place": True, "place": kind,
                "reason": f"{kind} — جملة لها محل من الإعراب",
                "verdict": f"جملة لها محل ({kind})"}
    before = str(ctx.get("before") or "").strip()
    if before == "نكرة":
        return {"ok": True, "has_place": True, "place": "صفة",
                "reason": "بعد نكرة فهي صفة لها محل رفع أو نصب أو جر",
                "verdict": "جملة لها محل (صفة)"}
    if before == "معرفة":
        return {"ok": True, "has_place": True, "place": "حال",
                "reason": "بعد معرفة فهي حال لها محل نصب",
                "verdict": "جملة لها محل (حال)"}
    return {"ok": False, "verdict": "مش واضح موقع الجملة — محتاج تحديد ما قبلها"}


def misplace_warning(student_place: str, context: dict) -> dict:
    """تحذير الطالب لو ظن أن جملة لا محل لها لها محل (البند ٩٦٦)."""
    truth = clause_place("جملة", context)
    if not truth.get("ok"):
        return {"ok": False, "verdict": truth["verdict"]}
    claimed = str(student_place or "").strip()
    if not truth["has_place"] and claimed and claimed not in ("لا محل", "لا محل لها", ""):
        return {"ok": False, "verdict": f"الجملة لا محل لها — «{claimed}» غلط"}
    if truth["has_place"] and not claimed:
        return {"ok": False, "verdict": f"الجملة لها محل ({truth['place']}) — لازم تحدده"}
    return {"ok": True, "verdict": "تحديد المحل صح"}


def tajweed_tables() -> dict:
    """جدول حروف كل حكم للنون الساكنة والتنوين والميم الساكنة (البند ٩٦٩)."""
    return {"ok": True, "noon_and_tanween": NOON_RULES, "meem": MEEM_RULES,
            "verdict": "أحكام النون والتنوين منفصلة عن أحكام الميم — ممنوع الخلط"}


def classify_tajweed(letter: str, kind: str) -> dict:
    """الحكم في حرف معين مع بيان نوع الساكنة (البند ٩٦٩)."""
    ltr = str(letter or "").strip()
    kind = str(kind or "").strip()
    if len(ltr) != 1:
        return {"ok": False, "verdict": "محتاج حرفًا واحدًا"}
    table = None
    if kind in ("نون ساكنة", "تنوين", "النون الساكنة والتنوين"):
        table = NOON_RULES
    elif kind in ("ميم ساكنة", "الميم الساكنة"):
        table = MEEM_RULES
    else:
        return {"ok": False, "verdict": "نوع الساكنة مش محدد — نون أم ميم؟"}
    for rule, data in table.items():
        if ltr in data["letters"]:
            return {"ok": True, "letter": ltr, "kind": kind, "rule": rule,
                    "letters": list(data["letters"]), "note": data["note"],
                    "verdict": f"الحكم: {rule} ({kind})"}
    return {"ok": False, "letter": ltr, "kind": kind,
            "verdict": f"الحرف «{ltr}» مش في جدول أحكام {kind}"}


def mixed_rule_guard(kind: str, rule: str) -> dict:
    """منع الخلط بين جدولي النون والميم (البند ٩٦٩)."""
    kind = str(kind or "").strip()
    rule = str(rule or "").strip()
    if kind in ("نون ساكنة", "تنوين", "النون الساكنة والتنوين"):
        if rule in MEEM_RULES:
            return {"ok": False, "verdict": f"«{rule}» من أحكام الميم مش النون — خلط"}
        return {"ok": rule in NOON_RULES, "verdict": ("الحكم من جدول النون" if rule in NOON_RULES
                                                      else f"«{rule}» مش من أحكام النون")}
    if kind in ("ميم ساكنة", "الميم الساكنة"):
        if rule in NOON_RULES:
            return {"ok": False, "verdict": f"«{rule}» من أحكام النون مش الميم — خلط"}
        return {"ok": rule in MEEM_RULES, "verdict": ("الحكم من جدول الميم" if rule in MEEM_RULES
                                                      else f"«{rule}» مش من أحكام الميم")}
    return {"ok": False, "verdict": "نوع الساكنة مش محدد"}


def wanted_definition(stem: str) -> dict:
    """هل السؤال يطلب التعريف لغةً أم اصطلاحًا أم كليهما (البند ٩٧١)."""
    text = _norm(stem)
    lughawi = bool(re.search(r"(لغة|لغويا|في اللغة|معناه اللغوي)", text))
    istilahi = bool(re.search(r"(اصطلاح|اصطلاحا|في الاصطلاح|المعنى الاصطلاحي)", text))
    if lughawi and istilahi:
        return {"ok": True, "wanted": "كلاهما",
                "verdict": "السؤال يطلب اللغوي والاصطلاحي معًا — لازم الاتنين"}
    if istilahi:
        return {"ok": True, "wanted": "اصطلاح",
                "verdict": "السؤال يطلب التعريف الاصطلاحي — التعريف اللغوي وحده ناقص"}
    if lughawi:
        return {"ok": True, "wanted": "لغة",
                "verdict": "السؤال يطلب المعنى اللغوي"}
    return {"ok": False, "wanted": "غير محدد",
            "verdict": "السؤال مش بيحدد لغة أم اصطلاح — اسأل أو اذكر الاتنين"}


def check_definition(term: str, answer: str, bank) -> dict:
    """التحقق من التعريف المطلوب وقيوده الأساسية (البند ٩٧١)."""
    wanted = wanted_definition(term)
    text = _norm(answer)
    if not text:
        return {"ok": False, "verdict": "مفيش إجابة"}
    entry = None
    for row in bank or []:
        if _norm(row.get("term", "")) and _norm(row["term"]) in text:
            entry = row
            break
    if entry is None:
        return {"ok": False, "verdict": "مفيش تعريف مخزون للمصطلح ده — مفيش اختراع"}
    kind = wanted["wanted"]
    if kind == "غير محدد":
        kind = "اصطلاح"
    missing = []
    if kind in ("لغة", "كلاهما") and _norm(entry.get("lughawi", "")) and \
            not any(w in text for w in _norm(entry["lughawi"]).split() if len(w) > 2):
        missing.append("التعريف اللغوي")
    if kind in ("اصطلاح", "كلاهما") and _norm(entry.get("istilahi", "")) and \
            not any(w in text for w in _norm(entry["istilahi"]).split() if len(w) > 2):
        missing.append("التعريف الاصطلاحي")
    for q in entry.get("qoyud") or []:
        if _norm(q) and not any(w in text for w in _norm(q).split() if len(w) > 3):
            missing.append(f"قيد: {q}")
    return {"ok": not missing, "wanted": kind, "missing": missing,
            "verdict": ("التعريف والقيود مكتملة" if not missing
                        else "ناقص: " + "، ".join(missing))}

"""مصادر الفتوى وتحرير الجواب: جواب دار الإفتاء برقمه ورابطه، قرارات المجامع، القرار الجماعي
والرأي الفردي، المصادر الأزهرية، طبيعة الكتاب الفقهي، الناقل والمفتي، الصفة العلمية المصرح بها،
المذهب بالتصريح، الرأي الشخصي، فصل دليل المفتي عن دليل النظام، الاحتياط والوجوب، اختلاف الحال،
درجة القطع، سياق القول، تعدد أقوال العالم، المنقول والمختار، الفتوى الناقصة، المسائل المحالة،
حساسية المسألة، فاصل التعليم عن الإفتاء، حدود الجواب، والنص مقابل الرأي.

بنود دفعة ١٣ chatgpt (high): ١٧٢٦–١٧٥١.
"""
from __future__ import annotations

import re

BOOK_ROLES = ("متن", "شرح", "حاشية")

CAUTION_TERMS = {"الاحتياط": "استحباب احتياطي", "الندب": "مندوب", "الوجوب": "واجب"}

CERTAINTY = {"جزم": "قاطع عند المصدر", "ترجيح": "مرجح لا قاطع",
             "احتمال": "محتمل", "توقف": "توقف المصدر"}

SENSITIVE_TOPICS = ("طلاق", "نفقة", "ميراث", "حدود", "قصاص", "حضانة", "ديون", "وقف")

TEACHING_FORMULA = "هذا ما يذكره المرجع"


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def dar_alifta(number: str, url: str, date: str = "") -> dict:
    """١٧٢٦: جواب دار الإفتاء يُسجل برقمه ورابطه وتاريخه."""
    if not str(number or "").strip() or not str(url or "").strip():
        return {"ok": False, "reason": "الجواب يحتاج رقم الفتوى ورابطها"}
    return {"ok": True, "number": str(number).strip(), "url": str(url).strip(),
            "date": str(date or "").strip() or None}


def majma_decision(majma: str, session: str, number: str, text: str = "") -> dict:
    """١٧٢٧: القرار مرتبط بالمجمع والدورة والرقم."""
    if not str(majma or "").strip() or not str(number or "").strip():
        return {"ok": False, "reason": "القرار يحتاج المجمع ورقمه"}
    return {"ok": True, "majma": str(majma).strip(), "session": str(session or "").strip() or None,
            "number": str(number).strip(), "text": str(text or "").strip() or None}


def collective_vs_individual(kind: str, collective_formula: bool = False) -> dict:
    """١٧٢٨: رأي عضو ليس قرار المجمع إلا بصيغة اعتماد جماعي."""
    k = str(kind or "").strip()
    if k not in ("قرار جماعي", "رأي عضو"):
        return {"ok": False, "reason": "نوع نص غير معروف", "kind": k}
    if k == "قرار جماعي" and not collective_formula:
        return {"ok": False, "reason": "لا وصف بقرار جماعي بلا صيغة اعتماد"}
    return {"ok": True, "kind": k, "is_decision": k == "قرار جماعي"}


def azhari_source(entity: str, section: str = "", author: str = "", url: str = "") -> dict:
    """١٧٢٩: المادة الأزهرية بجهتها وقسمها وكاتبها ورابطها."""
    if not str(entity or "").strip():
        return {"ok": False, "reason": "المادة تحتاج جهتها"}
    return {"ok": True, "entity": str(entity).strip(), "section": str(section or "").strip() or None,
            "author": str(author or "").strip() or None, "url": str(url or "").strip() or None}


def book_role(role: str, evidence: str = "") -> dict:
    """١٧٣٠: طبيعة الكتاب (متن/شرح/حاشية)، ولا «مرجع معتمد» بلا دليل."""
    r = str(role or "").strip()
    if r not in BOOK_ROLES:
        return {"ok": False, "reason": "طبيعة كتاب غير معروفة", "role": r}
    ev = str(evidence or "").strip()
    return {"ok": True, "role": r, "call_reference": bool(ev), "evidence": ev or None}


def transmitter_check(owner: str = "", source_url: str = "") -> dict:
    """١٧٣١: الناقل ليس المفتي، والصفحة وحدها لا تثبت النسبة."""
    o = str(owner or "").strip()
    if not o:
        return {"ok": True, "transmitter_only": True, "owner": None,
                "attribute_to_page": False}
    return {"ok": True, "owner": o, "source_url": str(source_url or "").strip() or None,
            "transmitter_only": not str(source_url or "").strip(),
            "attribute_to_page": False}


def qualification(stated: str = "") -> dict:
    """١٧٣٢: الصفة العلمية كما صرح بها المصدر فقط، بلا منح ألقاب."""
    s = str(stated or "").strip()
    return {"ok": True, "stated": s or None, "infer_qualifications": False,
            "grant_title": False}


def madhhab_attribution(stated: str = "") -> dict:
    """١٧٣٣: المذهب بالتصريح لا بجنسية المفتي ولا باسم المؤسسة."""
    s = str(stated or "").strip()
    if not s:
        return {"ok": True, "madhhab": "غير معلوم", "infer_from_nationality": False}
    return {"ok": True, "madhhab": s, "infer_from_nationality": False}


def personal_opinion(form: str = "", official_capacity: bool = False) -> dict:
    """١٧٣٤: الرأي الشخصي يُنسب لقائله ما لم تثبت صفة رسمية."""
    f = str(form or "").strip()
    return {"ok": True, "form": f or None, "official": bool(official_capacity),
            "attribute_to_employer": bool(official_capacity)}


def evidence_split(mufti_evidence: list = None, added_by_system: list = None) -> dict:
    """١٧٣٥: دليل المفتي مفصول عن دليل أضافه النظام."""
    a = [str(x).strip() for x in (mufti_evidence or []) if str(x).strip()]
    b = [str(x).strip() for x in (added_by_system or []) if str(x).strip()]
    return {"ok": True, "mufti_evidence": a, "system_evidence": b,
            "label_system_evidence": bool(b)}


def caution_level(term: str) -> dict:
    """١٧٣٧: الاحتياط ليس وجوبًا، واللفظ يبقى بمرتبته."""
    t = str(term or "").strip()
    if not t:
        return {"ok": False, "reason": "لا لفظ بلا نص"}
    level = CAUTION_TERMS.get(t)
    if not level:
        return {"ok": False, "reason": "لفظ غير مسجل", "term": t}
    return {"ok": True, "term": t, "level": level, "upgrade_to_obligation": False}


def case_scoped(answers: list) -> dict:
    """١٧٤٠: كل جواب في نطاق حالته، ولا دمج للحالات."""
    clean = []
    for a in answers or []:
        if not isinstance(a, dict):
            continue
        text = str(a.get("answer", "")).strip()
        conds = [str(c).strip() for c in (a.get("conditions") or []) if str(c).strip()]
        if text and conds:
            clean.append({"answer": text, "conditions": conds})
    if not clean:
        return {"ok": False, "reason": "لا جواب محدد بشروطه"}
    return {"ok": True, "answers": clean, "merge_cases": False}


def certainty_level(text: str) -> dict:
    """١٧٤١: درجة التعبير الأصلية تُحفظ: جزم أو ترجيح أو احتمال أو توقف."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "لا نص بلا لفظ"}
    n = _norm(t)
    if any(w in n for w in ("لا اشكال", "متفق عليه", "قطعا", "بالاجماع")):
        level = "جزم"
    elif any(w in n for w in ("الراجح", "الارجح", "المعتمد", "الاظهر")):
        level = "ترجيح"
    elif any(w in n for w in ("يحتمل", "قد يكون", "الاحوط", "الاولى")):
        level = "احتمال"
    elif any(w in n for w in ("توقفت", "لا اجزم", "لا اقطع", "لم يتبين")):
        level = "توقف"
    else:
        level = "احتمال"
    return {"ok": True, "level": level, "meaning": CERTAINTY[level],
            "keep_original_strength": True}


def quote_context(before: str = "", after: str = "", removed_constraint: str = "") -> dict:
    """١٧٤٢: القيد المحذوف المؤثر يُظهر مع الاقتباس."""
    rc = str(removed_constraint or "").strip()
    return {"ok": True, "before": str(before or "").strip() or None,
            "after": str(after or "").strip() or None,
            "restored_constraint": rc or None, "affected_meaning": bool(rc)}


def scholar_views(views: list) -> dict:
    """١٧٤٣: تعدد الأقوال عن العالم نفسه بلا اختراع تفسير للتراجع."""
    clean = []
    for v in views or []:
        if not isinstance(v, dict):
            continue
        text = str(v.get("view", "")).strip()
        source = str(v.get("source", "")).strip()
        if text and source:
            clean.append({"view": text, "source": source,
                          "date": str(v.get("date", "")).strip() or None})
    if not clean:
        return {"ok": False, "reason": "لا أقوال موثقة"}
    return {"ok": True, "views": clean, "invent_reconciliation": False}


def quoted_vs_chosen(quoted: str, chosen: str = "") -> dict:
    """١٧٤٥: القول المنقول مفصول عن القول المختار."""
    q = str(quoted or "").strip()
    if not q:
        return {"ok": False, "reason": "لا نقل بلا نص"}
    c = str(chosen or "").strip()
    return {"ok": True, "quoted": q, "chosen": c or None,
            "separate_records": True, "same": bool(c) and _norm(c) == _norm(q)}


def incomplete_fatwa(text: str, complete: bool) -> dict:
    """١٧٤٦: الفقرة الناقصة لا تُعتمد، ويُقال إن الصفحة لم تُقرأ كاملة."""
    if not str(text or "").strip():
        return {"ok": False, "reason": "لا نص بلا فتوى"}
    if complete:
        return {"ok": True, "usable": True, "text": str(text).strip()}
    return {"ok": True, "usable": False,
            "text": "الصفحة لم تُقرأ كاملة، فالفقرة غير معتمدة"}


def needs_facts(missing: list) -> dict:
    """١٧٤٧: مسألة تتوقف على وقائع شخصية تُوقف الجواب وتُحال لجهة إفتاء."""
    clean = [str(m).strip() for m in (missing or []) if str(m).strip()]
    if not clean:
        return {"ok": True, "stop": False, "missing": []}
    return {"ok": True, "stop": True, "missing": clean,
            "refer_to": "جهة إفتاء مختصة",
            "text": "المسألة تحتاج تفاصيل واقعية: " + "، ".join(clean)}


def sensitivity(topic: str) -> dict:
    """١٧٤٨: المسائل ذات الحقوق أو الأضرار تأخذ ردًا مقيدًا وإحالة لمختص."""
    t = str(topic or "").strip()
    if not t:
        return {"ok": False, "reason": "لا مسألة بلا موضوع"}
    high = any(_norm(s) in _norm(t) for s in SENSITIVE_TOPICS)
    return {"ok": True, "high_sensitivity": high,
            "restrict_to_verified": high, "refer_to_specialist": high}


def teaching_vs_iftaa(mode: str) -> dict:
    """١٧٤٩: الشرح التعليمي لا يصدر توجيهًا شخصيًا."""
    m = str(mode or "").strip()
    if m not in ("تعليم", "إفتاء"):
        return {"ok": False, "reason": "نمط غير معروف", "mode": m}
    if m == "تعليم":
        return {"ok": True, "mode": m, "formula": TEACHING_FORMULA,
                "personal_directive": False}
    return {"ok": True, "mode": m, "formula": None, "personal_directive": True}


def answer_coverage(question_parts: list, answered: list) -> dict:
    """١٧٥٠: ما لم يتناوله المصدر يُقال صريحًا، لا يُترك كأنه محسوم."""
    parts = [str(p).strip() for p in (question_parts or []) if str(p).strip()]
    if not parts:
        return {"ok": False, "reason": "لا سؤال بلا عناصر"}
    done = [_norm(a) for a in (answered or []) if str(a).strip()]
    covered = [p for p in parts if any(_norm(p) in d or d in _norm(p) for d in done)]
    missing = [p for p in parts if p not in covered]
    return {"ok": True, "covered": covered, "uncovered": missing,
            "complete": not missing}


def text_vs_opinion(quote: str, inference: str = "") -> dict:
    """١٧٥١: الاستنتاج يوسم «تفسير كيميت»، لا كلام العالم."""
    if not str(quote or "").strip():
        return {"ok": False, "reason": "لا اقتباس بلا نص"}
    inf = str(inference or "").strip()
    out = {"ok": True, "quote": str(quote).strip(), "inference": inf or None,
           "separate_format": True}
    if inf:
        out["label"] = f"تفسير كيميت: {inf}"
    return out

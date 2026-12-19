"""أحكام الحديث: مصفوفة أحكام المحدّثين، فصل حكم الإسناد عن حكم المتن، قاموس ألفاظ التضعيف،
المعلق والمرسل والمتصل، تعدد الطرق، اختلاف الأحكام، صحة نسبة الحكم، موضع الحكم في الكتاب،
الصحيحان والسنن، المرفوع والموقوف والمقطوع، الإدراج، القدسي، الرواية بالمعنى، اختلاف المتن،
والزيادات.

بنود دفعة ١٣ chatgpt (high): ١٦٤٦–١٦٦٣.
"""
from __future__ import annotations

import re

RULING_SCOPES = ("إسناد", "حديث", "راوٍ")

WEAKNESS_WORDS = {
    "ضعيف": "فيه ضعف في حفظ راويه أو في اتصال سنده",
    "ضعيف جدًا": "ضعف شديد لا ينجبر",
    "منكر": "خالف فيه راويه من هو أوثق منه",
    "شاذ": "خالف فيه الثقة من هو أوثق منه",
    "لا يصح": "لم يثبت من طريق صحيح",
    "متروك": "اتهم راويه بالكذب أو بالتفرد المنكر",
}

CITATION_FORMS = ("مسند", "معلق")

CONNECTION_STATES = ("مرسل", "متصل", "غير محسوم")

ATTRIBUTION_KINDS = {
    "مرفوع": True, "موقوف": False, "مقطوع": False,
}

SAHIHAYN = ("البخاري فقط", "مسلم فقط", "متفق عليه")

TEXT_KINDS = ("قدسي", "قرآني", "نبوي")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def grading_matrix(gradings: list) -> dict:
    """١٦٤٦: كل حكم مستقل بنسبته لصاحبه، بلا دمج للأحكام المتعارضة."""
    if not isinstance(gradings, list) or not gradings:
        return {"ok": False, "reason": "لا أحكام منقولة"}
    rows = []
    for g in gradings:
        if not isinstance(g, dict):
            return {"ok": False, "reason": "حكم غير مفهوم"}
        scholar = str(g.get("scholar", "")).strip()
        ruling = str(g.get("ruling", "")).strip()
        if not scholar or not ruling:
            return {"ok": False, "reason": "الحكم يحتاج العالم ونصه"}
        rows.append({"scholar": scholar, "ruling": ruling,
                     "book": str(g.get("book", "")).strip(),
                     "place": str(g.get("place", "")).strip()})
    return {"ok": True, "gradings": rows, "merged": False,
            "distinct_rulings": len({_norm(r["ruling"]) for r in rows})}


def ruling_scope(scope: str) -> dict:
    """١٦٤٧: حكم الإسناد لا يتحول إلى حكم على المتن بلا دليل."""
    s = str(scope or "").strip()
    if not s:
        return {"ok": False, "reason": "لا حكم بلا نوع"}
    if s not in RULING_SCOPES:
        return {"ok": False, "reason": "نوع حكم غير معروف", "scope": s}
    return {"ok": True, "scope": s, "allow_matn_claim": s != "إسناد"}


def weakness_word(word: str) -> dict:
    """١٦٤٨: لفظ العالم يُعرض كما هو مع شرحه، لا يُستبدل بمرادف."""
    w = str(word or "").strip()
    if not w:
        return {"ok": False, "reason": "لا لفظ بلا نص"}
    meaning = WEAKNESS_WORDS.get(w)
    if not meaning:
        return {"ok": False, "reason": "لفظ غير مسجل في القاموس", "word": w}
    return {"ok": True, "word": w, "meaning": meaning, "keeps_original_wording": True}


def citation_form(form: str) -> dict:
    """١٦٤٩: صيغة الإيراد داخل الكتاب موسومة، فالمعلق ليس كالمسند."""
    f = str(form or "").strip()
    if not f:
        return {"ok": False, "reason": "لا إيراد بلا صيغة"}
    if f not in CITATION_FORMS:
        return {"ok": False, "reason": "صيغة إيراد غير معروفة", "form": f}
    return {"ok": True, "form": f, "same_grade_as_musnad": f == "مسند"}


def connection_state(state: str) -> dict:
    """١٦٥٠: وصف الاتصال وفق البيانات المتاحة، وإلا «غير محسوم»."""
    s = str(state or "").strip()
    if not s:
        return {"ok": True, "state": "غير محسوم", "decided": False}
    if s not in CONNECTION_STATES:
        return {"ok": False, "reason": "وصف اتصال غير معروف", "state": s}
    return {"ok": True, "state": s, "decided": s != "غير محسوم"}


def tariq_count(tariqs: list) -> dict:
    """١٦٥١: عدد الطرق ومصادرها، والعدد وحده ليس دليل صحة."""
    clean = [str(t).strip() for t in (tariqs or []) if str(t).strip()]
    if not clean:
        return {"ok": False, "reason": "لا طرق معروفة"}
    return {"ok": True, "count": len(clean), "sources": clean,
            "count_alone_proves_sahih": False}


def grading_disagreement(gradings: list) -> dict:
    """١٦٥٣: اختلاف العلماء يظهر لكل عالم بحكمه، لا يُطمس في حكم واحد."""
    out = grading_matrix(gradings)
    if not out["ok"]:
        return out
    disagree = out["distinct_rulings"] > 1
    return {"ok": True, "disagree": disagree, "gradings": out["gradings"],
            "show_scholar_name": True}


def verify_attribution(scholar: str, quote_text: str) -> dict:
    """١٦٥٤: لا نسبة بلا نص قابل للقراءة من كتاب العالم أو نقل موثق."""
    if not str(scholar or "").strip():
        return {"ok": False, "reason": "لا نسبة بلا عالم"}
    if not str(quote_text or "").strip():
        return {"ok": False, "reason": "لا نص أصلي، فلا تُنشأ نسبة", "attributed": False}
    return {"ok": True, "scholar": str(scholar).strip(), "quote": str(quote_text).strip(),
            "attributed": True}


def locate_grading(part: str = "", page: str = "", hadith_no: str = "") -> dict:
    """١٦٥٥: الجزء والصفحة ورقم الحديث إن توفرت، وإلا تعذر تحديد الموضع."""
    place = {k: str(v).strip() for k, v in
             (("part", part), ("page", page), ("hadith_no", hadith_no)) if str(v).strip()}
    if not place:
        return {"ok": True, "located": False, "text": "تعذر تحديد الموضع في النسخة المتاحة"}
    return {"ok": True, "located": True, "place": place}


def sahihayn(where: str) -> dict:
    """١٦٥٦: انفراد البخاري أو مسلم أو اتفاقهما، بعد التحقق من الموضع."""
    w = str(where or "").strip()
    if not w:
        return {"ok": False, "reason": "لا وصف بلا تحقق من الموضع"}
    if w not in SAHIHAYN:
        return {"ok": False, "reason": "وصف تخريج غير معروف", "where": w}
    return {"ok": True, "where": w, "verified_position_required": True}


def sunan_record(book: str, chapter: str, number: str, ruling_text: str = "") -> dict:
    """١٦٥٧: كتاب السنن والباب والرقم، وحكم صاحب المصدر فقط عند توفر النص."""
    if not str(book or "").strip() or not str(number or "").strip():
        return {"ok": False, "reason": "الرواية تحتاج الكتاب ورقم الحديث"}
    out = {"ok": True, "book": str(book).strip(), "chapter": str(chapter or "").strip(),
           "number": str(number).strip()}
    if str(ruling_text or "").strip():
        out["ruling"] = str(ruling_text).strip()
        out["ruling_source"] = "صاحب المصنف أو المحقق"
    else:
        out["ruling"] = None
    return out


def attribution_kind(kind: str) -> dict:
    """١٦٥٨: الموقوف لا يُصاغ حديثًا نبويًا."""
    k = str(kind or "").strip()
    if not k:
        return {"ok": False, "reason": "لا نسبة بلا نوع"}
    if k not in ATTRIBUTION_KINDS:
        return {"ok": False, "reason": "نوع نسبة غير معروف", "kind": k}
    return {"ok": True, "kind": k, "may_word_as_prophetic": ATTRIBUTION_KINDS[k]}


def detect_idraj(matn: str, inserted: str) -> dict:
    """١٦٥٩: كلام الراوي يُفصل عن المتن، لا يُعرض جزءًا من الحديث."""
    m = str(matn or "").strip()
    ins = str(inserted or "").strip()
    if not m or not ins:
        return {"ok": False, "reason": "الإدراج يحتاج المتن والجزء المدرج"}
    if _norm(ins) not in _norm(m):
        return {"ok": False, "reason": "الجزء المدرج غير موجود في المتن"}
    clean = _norm(m).replace(_norm(ins), " ").strip()
    return {"ok": True, "matn": clean, "inserted": ins, "separated": True}


def qudsi_classify(kind: str, source_verified: bool) -> dict:
    """١٦٦٠: القدسي تصنيف مستقل، وصيغة «قال الله» وحدها لا تكفي."""
    k = str(kind or "").strip()
    if k not in TEXT_KINDS:
        return {"ok": False, "reason": "تصنيف نص غير معروف", "kind": k}
    if k == "قدسي" and not source_verified:
        return {"ok": False, "reason": "صيغة «قال الله» وحدها لا تثبت القدسي", "kind": k}
    return {"ok": True, "kind": k, "separate_class": True}


def meaning_narration(forms: list) -> dict:
    """١٦٦١: كل صيغة تُنسب لمصدرها، ولا تُوصف بأنها اللفظ الحرفي."""
    clean = []
    for f in forms or []:
        if not isinstance(f, dict):
            continue
        text = str(f.get("text", "")).strip()
        source = str(f.get("source", "")).strip()
        if text and source:
            clean.append({"text": text, "source": source})
    if not clean:
        return {"ok": False, "reason": "الصيغ تحتاج نصًا ومصدرًا لكل صيغة"}
    return {"ok": True, "forms": clean, "literal_claim": False}


def detect_matn_mix(retrieved: str, recorded: list) -> dict:
    """١٦٦٢: المتن المسترجع يجب أن يطابق رواية مسجلة، لا تركيبًا من روايات."""
    r = str(retrieved or "").strip()
    if not r:
        return {"ok": False, "reason": "لا متن مسترجع"}
    pool = [_norm(x) for x in (recorded or []) if str(x).strip()]
    if not pool:
        return {"ok": False, "reason": "لا روايات مسجلة للمقارنة"}
    matched = _norm(r) in pool
    return {"ok": True, "matches_recorded": matched,
            "mixed_without_notice": not matched}


def ziyada_record(text: str, tariq: str, ruling: str = "") -> dict:
    """١٦٦٣: الزيادة تُخزن مستقلة مرتبطة بطريقها ومصدرها."""
    if not str(text or "").strip() or not str(tariq or "").strip():
        return {"ok": False, "reason": "الزيادة تحتاج نصها وطريقها"}
    return {"ok": True, "ziyada": str(text).strip(), "tariq": str(tariq).strip(),
            "ruling": str(ruling or "").strip() or None, "independent_part": True}

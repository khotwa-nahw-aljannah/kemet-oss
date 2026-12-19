"""أسانيد الحديث ورجاله: صحة اسم الصحابي، أنواع الجهالة، تواريخ الرواة كقرينة، الاختلاط، التدليس،
فهرس المصنفات، نسبة حديث لكتاب لم يرد فيه، فصل حكم المصنف عن تعليق المحقق، مصطلحات التصحيح،
الحسن لذاته ولغيره، الشهرة ليست صحة، الحديث بلا إسناد، صحة التخريج، واكتمال بيانات الحديث.

بنود دفعة ١٣ chatgpt (high): ١٦٦٦–١٦٨٥.
"""
from __future__ import annotations

import re

JAHALA_TYPES = ("مجهول العين", "مجهول الحال")

GRADING_TERMS = {
    "صحيح": "اتصل سنده بنقل العدل الضابط عن مثله بلا شذوذ ولا علة",
    "حسن": "اتصل سنده براوٍ خفيف الضبط من غير شذوذ ولا علة",
    "صحيح لغيره": "ضعيف انجبر بكثرة الطرق فصار صحيحًا لغيره",
    "حسن لغيره": "ضعيف انجبر بطريق آخر فصار حسنًا لغيره",
    "ضعيف": "لم يبلغ درجة الحسن لخلل في السند أو الراوي",
}

HASAN_KINDS = ("لذاته", "لغيره")

RULING_OWNERS = ("المصنف", "المحقق")

CHECKLIST = ("النص", "المصدر", "الموضع", "الحكم", "صاحب الحكم")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def narrator_identity(reported: str, standard: str) -> dict:
    """١٦٦٦: اسم الراوي كما ورد مع الاسم المعياري، فلا يُنسب لغير صاحبه."""
    r, s = str(reported or "").strip(), str(standard or "").strip()
    if not r or not s:
        return {"ok": False, "reason": "الراوي يحتاج اسمه كما ورد ومعياره"}
    return {"ok": True, "reported": r, "standard": s, "same": _norm(r) == _norm(s),
            "show_both": True}


def jahala_type(kind: str, critic: str, phrase: str, place: str = "") -> dict:
    """١٦٦٨: نوع الجهالة باصطلاح المصدر، مع الناقد وعبارته الأصلية."""
    k = str(kind or "").strip()
    if k not in JAHALA_TYPES:
        return {"ok": False, "reason": "نوع جهالة غير معروف", "kind": k}
    if not str(critic or "").strip() or not str(phrase or "").strip():
        return {"ok": False, "reason": "الجهالة تحتاج الناقد وعبارته"}
    return {"ok": True, "kind": k, "critic": str(critic).strip(),
            "phrase": str(phrase).strip(), "place": str(place or "").strip()}


def narrator_dates(birth: str = "", death: str = "", conflict: bool = False) -> dict:
    """١٦٦٩: التعارض الزمني قرينة تُراجع، لا حكم آلي على الرواية."""
    out = {"ok": True, "birth": str(birth or "").strip() or None,
           "death": str(death or "").strip() or None}
    if conflict:
        out["note"] = "تعارض زمني يحتاج مراجعة"
        out["auto_verdict"] = False
    return out


def ikhtilat_note(notes: str, when: str = "") -> dict:
    """١٦٧٠: ملاحظة الاختلاط تُسجل، ولا يُحكم بها على رواية بعينها."""
    if not str(notes or "").strip():
        return {"ok": False, "reason": "لا ملاحظة اختلاط بلا نص"}
    return {"ok": True, "notes": str(notes).strip(), "when": str(when or "").strip() or None,
            "no_single_hadith_verdict": True}


def tadlis_field(description: str, source: str, wording: str) -> dict:
    """١٦٧١: وصف التدليس بمصدره، وصيغة السماع كما وردت في الطريق."""
    if not str(description or "").strip() or not str(source or "").strip():
        return {"ok": False, "reason": "التدليس يحتاج وصفه ومصدره"}
    w = str(wording or "").strip()
    return {"ok": True, "description": str(description).strip(), "source": str(source).strip(),
            "wording": w, "hearing_stated": "سماع" in w or "سمعت" in w,
            "anana": "عن" in w and "سمعت" not in w}


def book_index(book: str, author: str = "", parts: list = None, index: dict = None) -> dict:
    """١٦٧٣: الإحالة لا تُقبل إلا إلى مصنف موجود في الفهرس."""
    b = str(book or "").strip()
    if not b:
        return {"ok": False, "reason": "لا إحالة بلا اسم كتاب"}
    idx = {_norm(k): v for k, v in (index or {}).items()}
    if idx and _norm(b) not in idx:
        return {"ok": False, "reason": "الكتاب غير موجود في الفهرس", "book": b}
    return {"ok": True, "book": b, "author": str(author or "").strip(),
            "parts": [str(p).strip() for p in (parts or []) if str(p).strip()]}


def attribute_to_book(hadith: str, book: str, found: bool) -> dict:
    """١٦٧٤: عدم العثور يُقال بصيغة محددة، لا نفي مطلق غير مبرر."""
    if not str(hadith or "").strip() or not str(book or "").strip():
        return {"ok": False, "reason": "النسبة تحتاج الحديث والكتاب"}
    if found:
        return {"ok": True, "found": True, "text": f"ورد في {str(book).strip()}"}
    return {"ok": True, "found": False,
            "text": f"لم يُعثر عليه في النسخة المتاحة من {str(book).strip()}",
            "absolute_denial": False}


def muhaqqiq_ruling(ruling: str, owner: str, edition_date: str = "") -> dict:
    """١٦٧٥: حكم المصنف وتعليق المحقق مفصولان، مع صاحب الحكم."""
    if not str(ruling or "").strip():
        return {"ok": False, "reason": "لا حكم بلا نص"}
    o = str(owner or "").strip()
    if o not in RULING_OWNERS:
        return {"ok": False, "reason": "صاحب حكم غير معروف", "owner": o}
    return {"ok": True, "ruling": str(ruling).strip(), "owner": o,
            "edition_date": str(edition_date or "").strip() or None, "separated": True}


def grading_term(term: str) -> dict:
    """١٦٧٩: مصطلحات التصحيح المركبة تُشرح بلفظها الأصلي."""
    t = str(term or "").strip()
    if not t:
        return {"ok": False, "reason": "لا مصطلح بلا نص"}
    meaning = GRADING_TERMS.get(t)
    if not meaning:
        return {"ok": False, "reason": "مصطلح غير مسجل", "term": t}
    return {"ok": True, "term": t, "meaning": meaning, "keeps_critic_wording": True}


def hasan_kind(kind: str, reason: str) -> dict:
    """١٦٨٠: الحسن لذاته والحسن لغيره تصنيفان لا حكم واحد."""
    k = str(kind or "").strip()
    if k not in HASAN_KINDS:
        return {"ok": False, "reason": "نوع حسن غير معروف", "kind": k}
    if not str(reason or "").strip():
        return {"ok": False, "reason": "النوع يحتاج سبب الحكم المنقول"}
    return {"ok": True, "kind": k, "reason": str(reason).strip(),
            "separate_subtype": True}


def fame_tag(famous: bool, origin_found: bool) -> dict:
    """١٦٨٢: الشهرة وسم مستقل، وليست دليل صحة."""
    return {"ok": True, "famous": bool(famous), "fame_separate_from_grade": True,
            "origin_found": bool(origin_found), "proves_authenticity": False}


def no_isnad_check(text: str, has_isnad_or_ref: bool) -> dict:
    """١٦٨٣: حديث بلا إسناد ولا إحالة تخريج يُوصف بأنه غير محقق من هذا المصدر."""
    if not str(text or "").strip():
        return {"ok": False, "reason": "لا نص بلا حديث"}
    if has_isnad_or_ref:
        return {"ok": True, "checked": True, "text": "فيه إسناد أو إحالة تخريج"}
    return {"ok": True, "checked": False, "text": "غير محققة من هذا المصدر",
            "unverified_from_source": True}


def verify_takhrij(attribution: str, matched: bool, reachable: bool = True) -> dict:
    """١٦٨٤: التخريج يُطابق بنسخة مفتوحة، والنتيجة تُسجل أو يُقال تعذر الوصول."""
    if not str(attribution or "").strip():
        return {"ok": False, "reason": "لا تخريج بلا نسبة"}
    if not reachable:
        return {"ok": True, "attribution": str(attribution).strip(),
                "result": "تعذر الوصول إلى النسخة", "verified": False}
    return {"ok": True, "attribution": str(attribution).strip(),
            "result": "مطابق" if matched else "غير مطابق", "verified": bool(matched)}


def completeness(data: dict) -> dict:
    """١٦٨٥: العناصر المتوفرة تُعرض، والناقص يُسمّى صراحة."""
    if not isinstance(data, dict):
        return {"ok": False, "reason": "بيانات الحديث غير مفهومة"}
    present = [k for k in CHECKLIST if str(data.get(k, "")).strip()]
    missing = [k for k in CHECKLIST if k not in present]
    return {"ok": True, "present": present, "missing": missing,
            "complete": not missing}

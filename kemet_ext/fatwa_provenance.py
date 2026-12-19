"""أصل الفتوى: الجهة المصدرة، فصل الكاتب عن المؤسسة، التوقيع، التاريخان، الفتوى المسحوبة، المذهب،
عزو القول للمذهب، المعتمد والراجح، مراتب الأقوال، الكتاب والباب، النص الأصلي والناقل، نسبة الإجماع،
دعوى الخلاف، نطاق الفتوى، والفرق بين الفتوى والقضاء والوعظ.

بنود دفعة ١٣ chatgpt (high): ١٧٠٦–١٧٢٥.
"""
from __future__ import annotations

import re

FATWA_STATUS = ("سارية", "مسحوبة", "مصححة")

RANKS = ("المعتمد", "الراجح", "الوجه", "الطريق", "التخريج")

ACT_TYPES = ("فتوى", "قضاء")

SOURCE_TYPES = ("فتوى", "درس", "موعظة", "بحث")

UNKNOWN_MADHHAB = "غير محدد المذهب"


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def institution_record(institution: str, site: str, page_url: str) -> dict:
    """١٧٠٦: كل فتوى مربوطة بجهتها ورابط الصفحة المقروءة."""
    if not str(institution or "").strip() or not str(page_url or "").strip():
        return {"ok": False, "reason": "الفتوى تحتاج الجهة ورابط الصفحة"}
    return {"ok": True, "institution": str(institution).strip(),
            "site": str(site or "").strip(), "page_url": str(page_url).strip(),
            "linked": True}


def author_vs_institution(author: str, institution: str, stated_as_decision: bool) -> dict:
    """١٧٠٧: رأي الكاتب لا يُنسب للمؤسسة إلا بتصريح الصفحة."""
    a, i = str(author or "").strip(), str(institution or "").strip()
    if not i:
        return {"ok": False, "reason": "لا نشر بلا مؤسسة ناشرة"}
    return {"ok": True, "author": a or None, "institution": i,
            "attribute_to_institution": bool(a) is False or stated_as_decision,
            "institution_decision": bool(stated_as_decision)}


def mufti_signature(name: str) -> dict:
    """١٧٠٨: التوقيع يُفحص، وإلا تُقال الحقيقة: غير مذكور."""
    n = str(name or "").strip()
    if not n:
        return {"ok": True, "signature": "غير مذكور", "known": False}
    return {"ok": True, "signature": n, "known": True}


def fatwa_dates(issued: str = "", updated: str = "") -> dict:
    """١٧٠٩: تاريخ الصدور وتاريخ التحديث منفصلان، والغياب يُنبَّه إليه."""
    i, u = str(issued or "").strip(), str(updated or "").strip()
    return {"ok": True, "issued": i or None, "updated": u or None,
            "separate": True, "missing_date": not i}


def withdrawn_notice(notice: str, status: str) -> dict:
    """١٧١٠: الفتوى المسحوبة لا تُعرض كأنها سارية."""
    s = str(status or "").strip()
    if s not in FATWA_STATUS:
        return {"ok": False, "reason": "حالة فتوى غير معروفة", "status": s}
    return {"ok": True, "status": s, "notice": str(notice or "").strip() or None,
            "show_as_current": s == "سارية"}


def madhhab_field(stated: str = "", scholar_name: str = "") -> dict:
    """١٧١٢: المذهب يُذكر عند التصريح فقط، ولا يُستنتج من اسم العالم."""
    m = str(stated or "").strip()
    if not m:
        return {"ok": True, "madhhab": UNKNOWN_MADHHAB, "inferred_from_name": False,
                "scholar": str(scholar_name or "").strip() or None}
    return {"ok": True, "madhhab": m, "inferred_from_name": False}


def shafii_attribution(owner: str, is_mutamad: bool, reference_text: str = "") -> dict:
    """١٧١٣: نسبة القول لصاحبه مفصولة عن وصفه بالمعتمد، ولا معتمد بلا نص مرجعي."""
    if not str(owner or "").strip():
        return {"ok": False, "reason": "القول يحتاج صاحبه"}
    if is_mutamad and not str(reference_text or "").strip():
        return {"ok": False, "reason": "لا وصف بالمعتمد بلا نص مرجعي"}
    return {"ok": True, "owner": str(owner).strip(), "mutamad": bool(is_mutamad),
            "reference": str(reference_text or "").strip() or None}


def rank_term(kind: str, source: str = "") -> dict:
    """١٧١٤: نوع الوصف الفقهي مع الكتاب أو العالم الذي استخدمه."""
    k = str(kind or "").strip()
    if k not in RANKS:
        return {"ok": False, "reason": "وصف فقهي غير معروف", "kind": k}
    if not str(source or "").strip():
        return {"ok": False, "reason": "الوصف يحتاج من استخدمه"}
    return {"ok": True, "rank": k, "source": str(source).strip()}


def statement_rank(rank: str, reference_wording: str) -> dict:
    """١٧١٥: المرتبة كما نص المرجع، بلا ترتيب اجتهادي آلي."""
    if not str(rank or "").strip() or not str(reference_wording or "").strip():
        return {"ok": False, "reason": "المرتبة تحتاج نص المرجع"}
    return {"ok": True, "rank": str(rank).strip(), "wording": str(reference_wording).strip(),
            "auto_ordering": False}


def book_chapter(book: str, part: str = "", chapter: str = "", issue: str = "",
                 chapter_matches: bool = True) -> dict:
    """١٧١٧: الحكم لا يُنسب إلى باب غير متعلق به."""
    if not str(book or "").strip():
        return {"ok": False, "reason": "الإحالة تحتاج اسم الكتاب"}
    if not chapter_matches:
        return {"ok": False, "reason": "عنوان الباب لا يوافق نص الحكم", "chapter": chapter}
    return {"ok": True, "book": str(book).strip(), "part": str(part or "").strip() or None,
            "chapter": str(chapter or "").strip() or None, "issue": str(issue or "").strip() or None}


def source_originality(original: str, secondary: str = "") -> dict:
    """١٧١٩: النص الأصلي ميز عن الناقل، والنقل بواسطة يُقال صريحًا."""
    o = str(original or "").strip()
    s = str(secondary or "").strip()
    if not o:
        return {"ok": False, "reason": "لا استشهاد بلا مصدر"}
    return {"ok": True, "original": o, "secondary": s or None,
            "via_secondary": bool(s), "note": "منقول بواسطة مصدر ثانوي" if s else None}


def ijma_claim(transmitter: str = "", book: str = "", place: str = "") -> dict:
    """١٧٢٠: لا إجماع بلا نص صريح من مرجع متخصص، وإلا «لم يثبت لدي الإجماع»."""
    t, b = str(transmitter or "").strip(), str(book or "").strip()
    if not t or not b:
        return {"ok": True, "ijma": False,
                "text": "لم يثبت لدي الإجماع", "transmitter": t or None, "book": b or None}
    return {"ok": True, "ijma": True, "transmitter": t, "book": b,
            "place": str(place or "").strip() or None}


def khilaf_claim(opinions: list) -> dict:
    """١٧٢١: وصف الخلاف يحتاج قولين موثقين على الأقل، كل قول بصاحبه ومرجعه."""
    clean = []
    for o in opinions or []:
        if not isinstance(o, dict):
            continue
        owner = str(o.get("owner", "")).strip()
        source = str(o.get("source", "")).strip()
        if owner and source:
            clean.append({"owner": owner, "source": source})
    if len(clean) < 2:
        return {"ok": False, "reason": "الخلاف يحتاج قولين موثقين", "documented": len(clean)}
    return {"ok": True, "opinions": clean, "documented_khilaf": True}


def scope_limits(conditions: list) -> dict:
    """١٧٢٢: قيود الحالة تُعرض بجانب الحكم، فلا يُعمَّم حكم خاص."""
    clean = [str(c).strip() for c in (conditions or []) if str(c).strip()]
    return {"ok": True, "conditions": clean, "restricted": bool(clean),
            "generalize": False}


def act_type(kind: str) -> dict:
    """١٧٢٤: الفتوى غير القضاء، والفرق يُشرح بمرجع."""
    k = str(kind or "").strip()
    if k not in ACT_TYPES:
        return {"ok": False, "reason": "نوع تصرف شرعي غير معروف", "kind": k}
    difference = ("الفتوى إخبار بالحكم بلا إلزام، والقضاء حكم ملزم تنفذه الدولة"
                  if k == "فتوى" else
                  "القضاء حكم ملزم، والفتوى إخبار بالحكم بلا إلزام")
    return {"ok": True, "kind": k, "binding": k == "قضاء", "difference": difference}


def source_type(kind: str) -> dict:
    """١٧٢٥: الموعظة ليست فتوى، ولا يُستخرج منها حكم إلزامي."""
    k = str(kind or "").strip()
    if k not in SOURCE_TYPES:
        return {"ok": False, "reason": "نوع مصدر غير معروف", "kind": k}
    return {"ok": True, "kind": k, "may_extract_binding_ruling": k in ("فتوى", "بحث")}

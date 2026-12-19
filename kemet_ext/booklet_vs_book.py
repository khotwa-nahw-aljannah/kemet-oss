"""مقارنة الملزمة بالكتاب: تعريفان لمفهوم واحد، نوع الاختلاف، عرض النصين جنبًا إلى جنب، الأولوية
عند التعارض، سؤال المدرس وجوابه، الإضافة التفسيرية، التفصيل الإضافي، توجيه الأولوية، الحذف المعلن
والمستنتج، ما لا يمكن مطابقته، أولويات الحفظ والفهم، موضوعات الملزمة المنفردة، موضوعات الكتاب غير
المغطاة، مصدر فقرة الملخص، اختلاف صياغة الإجابة، واكتمال تغطية المدرس.

بنود دفعة ١٤ chatgpt (high): ١٨٤٦–١٨٧٠.
"""
from __future__ import annotations

import re

DIFF_KINDS = ("صياغة", "تفصيل", "حذف", "إضافة", "تناقض محتمل")

PARAGRAPH_KINDS = ("نص مقرر", "شرح توضيحي", "مثال")

STUDY_KINDS = ("حفظ", "فهم", "تطبيق")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def _tokens(text: str) -> list:
    return [w for w in _norm(text).split() if w]


def compare_definitions(book_def: str, booklet_def: str) -> dict:
    """١٨٤٦: نقاط الاتفاق والاختلاف، وتعريف الكتاب لا يُستبدل بتفسير آلي."""
    b, s = str(book_def or "").strip(), str(booklet_def or "").strip()
    if not b or not s:
        return {"ok": False, "reason": "المقارنة تحتاج التعريفين"}
    tb, ts = set(_tokens(b)), set(_tokens(s))
    return {"ok": True, "book": b, "booklet": s,
            "agreement": sorted(tb & ts), "difference": sorted(tb ^ ts),
            "replace_book": False}


def diff_kind(kind: str, book_place: str = "", booklet_place: str = "") -> dict:
    """١٨٤٧: الاختلاف مصنف، وليس كل اختلاف تعارضًا."""
    k = str(kind or "").strip()
    if k not in DIFF_KINDS:
        return {"ok": False, "reason": "نوع اختلاف غير معروف", "kind": k}
    return {"ok": True, "kind": k, "is_contradiction": k == "تناقض محتمل",
            "book_place": str(book_place or "").strip() or None,
            "booklet_place": str(booklet_place or "").strip() or None}


def side_by_side(book_text: str, booklet_text: str, book_page: str = "",
                 booklet_page: str = "") -> dict:
    """١٨٤٨: النصان معًا، ولكل فقرة مصدرها وصفحتها."""
    if not str(book_text or "").strip() or not str(booklet_text or "").strip():
        return {"ok": False, "reason": "العرض يحتاج النصين"}
    return {"ok": True, "book": {"text": str(book_text).strip(),
                                 "page": str(book_page or "").strip() or None},
            "booklet": {"text": str(booklet_text).strip(),
                        "page": str(booklet_page or "").strip() or None},
            "layout": "جنبًا إلى جنب"}


def priority_reference(book_text: str, booklet_text: str) -> dict:
    """١٨٤٩: النصان منفصلان، وتنبيه بالرجوع لتوجيه المدرس والمرجع الرسمي بلا ترجيح مخترع."""
    if not str(book_text or "").strip() or not str(booklet_text or "").strip():
        return {"ok": False, "reason": "التنبيه يحتاج النصين"}
    return {"ok": True, "book": str(book_text).strip(), "booklet": str(booklet_text).strip(),
            "notice": "المطلوب الامتحاني يُراجع وفق توجيهات المدرس والمرجع الرسمي المعتمد",
            "invented_preference": False}


def inquiry_card(book_place: str, booklet_place: str) -> dict:
    """١٨٥٠: بطاقة استفسار مرتبطة بالموضعين وحالتها تتحول بعد الجواب."""
    if not str(book_place or "").strip() or not str(booklet_place or "").strip():
        return {"ok": False, "reason": "البطاقة تحتاج الموضعين"}
    return {"ok": True, "book_place": str(book_place).strip(),
            "booklet_place": str(booklet_place).strip(), "state": "لم يُسأل"}


def teacher_answer(card: dict, answer: str, date: str, consent: bool = False) -> dict:
    """١٨٥١: جواب المدرس يُوثق بالتاريخ، والتسجيل الصوتي بموافقته."""
    if not isinstance(card, dict) or not card.get("ok"):
        return {"ok": False, "reason": "لا بطاقة استفسار"}
    if not str(answer or "").strip() or not str(date or "").strip():
        return {"ok": False, "reason": "الجواب يحتاج نصه وتاريخه"}
    return {"ok": True, "answer": str(answer).strip(), "date": str(date).strip(),
            "state": "أجاب المدرس", "audio_consent": bool(consent)}


def paragraph_kind(kind: str) -> dict:
    """١٨٥٢: كل فقرة مصنفة، والمدرس هو من يحدد المطلوب."""
    k = str(kind or "").strip()
    if k not in PARAGRAPH_KINDS:
        return {"ok": False, "reason": "تصنيف فقرة غير معروف", "kind": k}
    return {"ok": True, "kind": k, "memorize_verbatim": k == "نص مقرر",
            "teacher_decides": True}


def expansion_link(booklet_para: str, book_para: str) -> dict:
    """١٨٥٤: الفقرة التفصيلية تُربط بأقرب فقرة رسمية، ولا تُعدّ خارج المقرر تلقائيًا."""
    if not str(booklet_para or "").strip() or not str(book_para or "").strip():
        return {"ok": False, "reason": "الربط يحتاج الفقرتين"}
    return {"ok": True, "booklet": str(booklet_para).strip(), "book": str(book_para).strip(),
            "outside_curriculum": False}


def priority_order(teacher: str, order: list) -> dict:
    """١٨٥٦: ترتيب المراجعة كما صدر عن المدرس يُعرض قبل البدء."""
    if not str(teacher or "").strip():
        return {"ok": False, "reason": "التوجيه يحتاج صاحبه"}
    clean = [str(o).strip() for o in (order or []) if str(o).strip()]
    if not clean:
        return {"ok": False, "reason": "لا ترتيب مذكور"}
    return {"ok": True, "teacher": str(teacher).strip(), "order": clean,
            "show_before_review": True}


def removal_state(announced: bool, place: str = "") -> dict:
    """١٨٥٧: الحذف لا يُسجل إلا بإعلان موثق، والغياب يعني عدم التغطية فقط."""
    if announced:
        if not str(place or "").strip():
            return {"ok": False, "reason": "الحذف المعلن يحتاج موضع الإعلان"}
        return {"ok": True, "removed": True, "announced": True,
                "place": str(place).strip()}
    return {"ok": True, "removed": False, "announced": False,
            "status": "غير مغطى في الملزمة"}


def unmatchable(paragraphs: list) -> dict:
    """١٨٥٩: ما لا مقابل موثوق له يُوضع في قائمة غير مطابق، لا في علاقة تخمينية."""
    clean = [str(p).strip() for p in (paragraphs or []) if str(p).strip()]
    if not clean:
        return {"ok": False, "reason": "لا فقرات للمطابقة"}
    return {"ok": True, "unmatched": clean, "guessed_links": False}


def study_priority(kind: str, teacher_instruction: str = "") -> dict:
    """١٨٦١: النوع (حفظ/فهم/تطبيق) من تعليمات المدرس لا من صياغة الموضع."""
    k = str(kind or "").strip()
    if k not in STUDY_KINDS:
        return {"ok": False, "reason": "نوع مذاكرة غير معروف", "kind": k}
    return {"ok": True, "kind": k, "from_instruction": bool(str(teacher_instruction or "").strip()),
            "inferred_from_wording": False}


def booklet_only_topics(booklet_titles: list, book_titles: list) -> dict:
    """١٨٦٤: عناوين الملزمة غير المقابلة، تُعرض إضافات تحتاج تحديد نطاقها."""
    have = [_norm(b) for b in (book_titles or []) if str(b).strip()]
    extra = [str(t).strip() for t in (booklet_titles or [])
             if str(t).strip() and _norm(t) not in have]
    return {"ok": True, "extra": extra, "needs_teacher_scope": bool(extra)}


def uncovered_book_topics(book_titles: list, booklet_titles: list) -> dict:
    """١٨٦٥: عناوين الكتاب بلا مقابل، تُعرض قائمة مراجعة لا «محذوفة»."""
    book = [str(b).strip() for b in (book_titles or []) if str(b).strip()]
    have = [_norm(b) for b in (booklet_titles or []) if str(b).strip()]
    if not book:
        return {"ok": False, "reason": "لا عناوين في الكتاب"}
    missing = [b for b in book if _norm(b) not in have]
    return {"ok": True, "uncovered": missing, "call_removed": False}


def summary_source(text: str, source: str, page: str = "") -> dict:
    """١٨٦٦: كل فقرة ملخصة تحمل مرجعها ورقم صفحتها."""
    if not str(text or "").strip() or not str(source or "").strip():
        return {"ok": False, "reason": "الفقرة تحتاج نصها ومصدرها"}
    return {"ok": True, "text": str(text).strip(), "source": str(source).strip(),
            "page": str(page or "").strip() or None}


def wording_check(answer: str, reference_terms: list) -> dict:
    """١٨٦٨: كلمات الإجابة التي تخالف مصطلحات المرجع تُحدد للمراجعة."""
    a = _norm(answer)
    if not a:
        return {"ok": False, "reason": "لا إجابة بلا نص"}
    terms = [str(t).strip() for t in (reference_terms or []) if str(t).strip()]
    if not terms:
        return {"ok": False, "reason": "لا مصطلحات مرجعية للمقارنة"}
    missing = [t for t in terms if _norm(t) not in a]
    return {"ok": True, "missing_terms": missing, "aligned": not missing}


def coverage_indicator(explained: list, book_topics: list) -> dict:
    """١٨٧٠: نسبة التغطية مع المواضع غير المرتبطة."""
    exp = [_norm(e) for e in (explained or []) if str(e).strip()]
    book = [str(b).strip() for b in (book_topics or []) if str(b).strip()]
    if not book:
        return {"ok": False, "reason": "لا مواضع في الكتاب"}
    linked = [b for b in book if _norm(b) in exp]
    ratio = round(100 * len(linked) / len(book))
    return {"ok": True, "percent": ratio, "linked": linked,
            "unlinked": [b for b in book if b not in linked]}

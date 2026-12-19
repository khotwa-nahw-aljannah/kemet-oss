"""مكتبة الملازم: استيراد الغلاف، رقم الإصدار، مقارنة الطبعات، خريطة الصفحات، وحدات المدرس، مصدر كل
صفحة، شرح المدرس الإضافي، صفحات الحفظ، الأجزاء الناقصة، أوراق الإضافات، أسئلة المدرس، تجميع ملازم
المدرس، الأساسية والإضافية، دفتر التوزيع، ربط السؤال بموضعه، حالة الاعتماد، ملاحظات الصفحة، السنة
الدراسية، ربط كتاب المادة، الموضوع الزائد والناقص، والمصطلح المختلف.

بنود دفعة ١٤ chatgpt (high): ١٨١٦–١٨٤٥.
"""
from __future__ import annotations

import re

APPROVAL_STATES = ("صادر عن المدرس", "منقول", "غير مؤكد")

NOTE_PREFIX = "شرح شفهي"


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def import_cover(material: str = "", teacher: str = "", title: str = "", confirmed: bool = False) -> dict:
    """١٨١٦: البيانات المستخرجة من الغلاف تُعرض للتأكيد قبل إنشاء الملزمة."""
    if not confirmed:
        return {"ok": True, "created": False, "preview": {
            "material": str(material or "").strip() or None,
            "teacher": str(teacher or "").strip() or None,
            "title": str(title or "").strip() or None}, "needs_confirmation": True}
    if not str(material or "").strip() or not str(title or "").strip():
        return {"ok": False, "reason": "التأكيد يحتاج المادة والعنوان"}
    return {"ok": True, "created": True, "material": str(material).strip(),
            "teacher": str(teacher or "").strip() or None, "title": str(title).strip()}


def version(no: str, print_date: str = "") -> dict:
    """١٨١٧: رقم الإصدار أو تاريخ الطباعة، والأحدث يُعرض بجانب الأقدم."""
    if not str(no or "").strip():
        return {"ok": False, "reason": "النسخة تحتاج رقم إصدار أو تاريخ طباعة"}
    return {"ok": True, "version": str(no).strip(),
            "print_date": str(print_date or "").strip() or None, "delete_old": False}


def newest_version(versions: list) -> dict:
    """١٨١٧: أحدث إصدار يُبرز، والنسخ السابقة تبقى."""
    clean = [str(v).strip() for v in (versions or []) if str(v).strip()]
    if not clean:
        return {"ok": False, "reason": "لا نسخ للمقارنة"}
    return {"ok": True, "newest": clean[-1], "all": clean, "kept": True}


def compare_editions(first: list, second: list) -> dict:
    """١٨١٨: الصفحات المتطابقة والمختلفة بأرقامها."""
    a = [str(p).strip() for p in (first or []) if str(p).strip()]
    b = [str(p).strip() for p in (second or []) if str(p).strip()]
    if not a or not b:
        return {"ok": False, "reason": "المقارنة تحتاج الطبعتين"}
    same = [n for n, (x, y) in enumerate(zip(a, b), 1) if _norm(x) == _norm(y)]
    changed = [n for n, (x, y) in enumerate(zip(a, b), 1) if _norm(x) != _norm(y)]
    if len(a) != len(b):
        changed.append("عدد الصفحات مختلف")
    return {"ok": True, "same_pages": same, "changed_pages": changed}


def page_map(ranges: list) -> dict:
    """١٨١٩: نطاق صفحات لكل موضوع، وفهرس رقمي للرجوع."""
    clean = []
    for r in ranges or []:
        if not isinstance(r, dict):
            continue
        topic = str(r.get("topic", "")).strip()
        start = str(r.get("start", "")).strip()
        end = str(r.get("end", "")).strip()
        if topic and start and end:
            clean.append({"topic": topic, "start": start, "end": end})
    if not clean:
        return {"ok": False, "reason": "لا نطاقات صفحات صالحة"}
    index = {c["topic"]: f"{c['start']}-{c['end']}" for c in clean}
    return {"ok": True, "ranges": clean, "index": index}


def teacher_units(units: list) -> dict:
    """١٨٢٠: أسماء وحدات المدرس مربوطة بنطاق صفحاتها."""
    clean = []
    for u in units or []:
        if not isinstance(u, dict):
            continue
        name = str(u.get("name", "")).strip()
        start = str(u.get("start", "")).strip()
        end = str(u.get("end", "")).strip()
        if not name or not start or not end:
            return {"ok": False, "reason": "الوحدة تحتاج اسمها ونطاقها"}
        clean.append({"name": name, "start": start, "end": end})
    if not clean:
        return {"ok": False, "reason": "لا وحدات للمدرس"}
    return {"ok": True, "units": clean, "by_teacher": True}


def page_source(source: str, kind: str = "") -> dict:
    """١٨٢١: مصدر كل صفحة يُعرض عند فتحها أو اقتباسها."""
    if not str(source or "").strip():
        return {"ok": False, "reason": "الصفحة تحتاج مصدرها"}
    return {"ok": True, "source": str(source).strip(), "kind": str(kind or "").strip() or None,
            "shown_on_open": True}


def teacher_note(note: str) -> dict:
    """١٨٢٢: شرح المدرس الشفهي في طبقة منفصلة لا تُدمج بنص الملزمة."""
    n = str(note or "").strip()
    if not n:
        return {"ok": False, "reason": "لا ملاحظة بلا نص"}
    return {"ok": True, "layer": "ملاحظات", "merged_with_text": False,
            "text": f"{NOTE_PREFIX}: {n}"}


def memorize_pages(pages: list, teacher: str, booklet: str) -> dict:
    """١٨٢٤: قائمة مستقلة بصفحات الحفظ مربوطة بالمدرس والملزمة."""
    clean = [str(p).strip() for p in (pages or []) if str(p).strip()]
    if not clean:
        return {"ok": False, "reason": "لا صفحات حفظ محددة"}
    if not str(teacher or "").strip() or not str(booklet or "").strip():
        return {"ok": False, "reason": "القائمة تحتاج المدرس والملزمة"}
    return {"ok": True, "pages": clean, "teacher": str(teacher).strip(),
            "booklet": str(booklet).strip()}


def incomplete_parts(received: list, expected: list) -> dict:
    """١٨٢٦: الأجزاء التي لم تصل بعد تُعرض صريحة."""
    have = [_norm(r) for r in (received or []) if str(r).strip()]
    want = [str(e).strip() for e in (expected or []) if str(e).strip()]
    if not want:
        return {"ok": False, "reason": "لا أجزاء متوقعة"}
    missing = [e for e in want if _norm(e) not in have]
    return {"ok": True, "received": len(have), "missing": missing, "complete": not missing}


def attach_sheet(unit: str, title: str, pages: str = "") -> dict:
    """١٨٢٧: ورقة الإضافات تُعرض بجوار وحدتها."""
    if not str(unit or "").strip() or not str(title or "").strip():
        return {"ok": False, "reason": "الورقة تحتاج وحدتها وعنوانها"}
    return {"ok": True, "unit": str(unit).strip(), "title": str(title).strip(),
            "pages": str(pages or "").strip() or None, "attachment": True}


def question_source(source: str, question: str) -> dict:
    """١٨٢٩: كل سؤال بوسم مصدره، وأسئلة المدرس في قسم مستقل."""
    if not str(source or "").strip() or not str(question or "").strip():
        return {"ok": False, "reason": "السؤال يحتاج نصه ومصدره"}
    return {"ok": True, "source": str(source).strip(), "question": str(question).strip(),
            "own_section": _norm(source) == _norm("المدرس")}


def teacher_library(teacher: str, booklets: list) -> dict:
    """١٨٣٠: مكتبة لكل مدرس مجمعة بالمادة والسنة والباب."""
    if not str(teacher or "").strip():
        return {"ok": False, "reason": "المكتبة تحتاج اسم المدرس"}
    grouped = {}
    for b in booklets or []:
        if not isinstance(b, dict):
            continue
        subject = str(b.get("subject", "")).strip()
        year = str(b.get("year", "")).strip()
        chapter = str(b.get("chapter", "")).strip()
        title = str(b.get("title", "")).strip()
        if not title:
            continue
        grouped.setdefault(f"{subject}|{year}|{chapter}", []).append(title)
    return {"ok": True, "teacher": str(teacher).strip(), "groups": grouped}


def main_booklet(primary: str, others: list) -> dict:
    """١٨٣١: ملزمة أساسية واحدة، والباقي إضافات أو ملاحق."""
    if not str(primary or "").strip():
        return {"ok": False, "reason": "لا أساسية بلا اسم"}
    extras = [str(o).strip() for o in (others or []) if str(o).strip()]
    if _norm(primary) in [_norm(e) for e in extras]:
        return {"ok": False, "reason": "الأساسية لا تكون إضافة لنفسها"}
    return {"ok": True, "primary": str(primary).strip(), "extras": extras}


def coverage_log(explained_upto: str, total_pages: str = "") -> dict:
    """١٨٣٢: الصفحات المشروحة والمتبقية منفصلتين."""
    if not str(explained_upto or "").strip():
        return {"ok": False, "reason": "لا توزيع بلا نطاق مشروح"}
    return {"ok": True, "explained_upto": str(explained_upto).strip(),
            "total_pages": str(total_pages or "").strip() or None,
            "explained_and_remaining_separate": True}


def question_origin(page: str, question_no: str, file: str = "") -> dict:
    """١٨٣٥: السؤال يُحفظ بموضعه ليُفتح في الملف الأصلي."""
    if not str(page or "").strip() or not str(question_no or "").strip():
        return {"ok": False, "reason": "الموضع يحتاج رقم الصفحة ورقم السؤال"}
    return {"ok": True, "page": str(page).strip(), "question_no": str(question_no).strip(),
            "file": str(file or "").strip() or None, "openable": True}


def approval_state(state: str) -> dict:
    """١٨٣٧: صادر عن المدرس أو منقول أو غير مؤكد، بجوار عنوان الملف."""
    s = str(state or "").strip()
    if s not in APPROVAL_STATES:
        return {"ok": False, "reason": "حالة اعتماد غير معروفة", "state": s}
    return {"ok": True, "state": s, "trusted": s == "صادر عن المدرس"}


def page_notes(notes: list) -> dict:
    """١٨٣٩: ملاحظات المدرس تجمع حسب الصفحة."""
    by_page = {}
    for n in notes or []:
        if not isinstance(n, dict):
            continue
        page = str(n.get("page", "")).strip()
        text = str(n.get("note", "")).strip()
        if page and text:
            by_page.setdefault(page, []).append(text)
    if not by_page:
        return {"ok": False, "reason": "لا ملاحظات مربوطة بصفحات"}
    return {"ok": True, "by_page": by_page}


def academic_year(year: str, current_year: str = "") -> dict:
    """١٨٤٠: سنة كل ملزمة تُسجل، والقديمة لا تظهر في قائمة الحالي افتراضيًا."""
    y = str(year or "").strip()
    if not y:
        return {"ok": False, "reason": "الملزمة تحتاج عامًا دراسيًا"}
    cur = str(current_year or "").strip()
    return {"ok": True, "year": y, "in_current_list": (not cur) or _norm(y) == _norm(cur)}


def link_textbook(book: str, unit: str = "", page: str = "") -> dict:
    """١٨٤١: الملزمة تُربط بكتاب المادة على مستوى الوحدة والصفحة."""
    if not str(book or "").strip():
        return {"ok": False, "reason": "الربط يحتاج كتاب المادة"}
    return {"ok": True, "book": str(book).strip(), "unit": str(unit or "").strip() or None,
            "page": str(page or "").strip() or None}


def extra_topic(topic: str, in_book_scope: bool) -> dict:
    """١٨٤٢: موضوع خارج نطاق الكتاب يُعرض للمراجعة، لا يُحذف تلقائيًا."""
    t = str(topic or "").strip()
    if not t:
        return {"ok": False, "reason": "لا موضوع بلا عنوان"}
    if in_book_scope:
        return {"ok": True, "topic": t, "needs_review": False, "auto_delete": False}
    return {"ok": True, "topic": t, "needs_review": True, "auto_delete": False}


def missing_topic(book_titles: list, booklet_titles: list) -> dict:
    """١٨٤٣: عناوين الكتاب التي لا تقابلها في فهرس الملزمة."""
    book = [str(b).strip() for b in (book_titles or []) if str(b).strip()]
    have = [_norm(b) for b in (booklet_titles or []) if str(b).strip()]
    if not book:
        return {"ok": False, "reason": "لا عناوين في الكتاب للمقارنة"}
    missing = [b for b in book if _norm(b) not in have]
    return {"ok": True, "missing": missing, "complete": not missing}


def term_mapping(booklet_term: str, book_term: str, same_meaning: bool = True) -> dict:
    """١٨٤٥: المصطلحان متقابلان مع تنبيه عند اختلاف المعنى."""
    a, b = str(booklet_term or "").strip(), str(book_term or "").strip()
    if not a or not b:
        return {"ok": False, "reason": "التقابل يحتاج المصطلحين"}
    return {"ok": True, "booklet_term": a, "book_term": b,
            "needs_check": not same_meaning}

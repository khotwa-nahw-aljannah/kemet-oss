"""درجة الحديث: ممنوع نحكم على حديث من غير مصدر (زاوية المصادر الشرعية والتحقق).

المشكلة: كيميت ممكن يقول «حديث صحيح» أو «ضعيف» من غير راوٍ ولا كتاب، وده أخطر
من إنه يقول «مالقيتش». الملف بيمسك الحكم على الحديث وبيفصل:
- **فيه حكم** (صحيح/حسن/ضعيف/موضوع) **وفيه مصدر** (راوٍ أو كتاب) → يعدي.
- **فيه حكم** ومفيش مصدر → يتشال الحكم ويتقال «محتاج مصدر».
- **مفيش حكم** → مفيش تدخل.
"""
from __future__ import annotations

import re

from app.brain import book_index

GRADES = ("صحيح", "حسن", "ضعيف", "موضوع", "متفق عليه", "رواه البخاري", "أخرجه")
# مصدر = راوٍ أو كتاب حديث معروف.
SOURCES = ("البخاري", "مسلم", "أبو داود", "ابو داود", "الترمذي", "النسائي",
           "ابن ماجه", "أحمد", "مالك", "الدارمي", "الطبراني", "الحاكم",
           "مسند", "موطأ", "الموطأ")
HADITH_MARK = ("قال رسول", "قال النبي", "عن النبي", "صلى الله عليه وسلم", "حديث")

# «صحيح» و«سنن» أسماء كتب كمان — بنفصلهم عن الحكم بكلمة «حديث» حواليهم.
BOOK_ONLY = ("صحيح البخاري", "صحيح مسلم", "سنن أبي داود", "سنن ابي داود",
             "سنن الترمذي", "سنن النسائي", "سنن ابن ماجه")


def _clean(text: str) -> str:
    body = book_index.normalise(text)
    for book in BOOK_ONLY:
        body = body.replace(book_index.normalise(book), " [كتاب] ")
    return body


def has_grade(text: str) -> bool:
    body = _clean(text)
    return any(book_index.normalise(word) in body for word in GRADES)


def has_source(text: str) -> bool:
    body = _clean(text)
    return any(book_index.normalise(word) in body for word in SOURCES) or \
        bool(re.search(r"رواه\s+\S+", book_index.normalise(text)))


def is_hadith(text: str) -> bool:
    body = book_index.normalise(text)
    return any(book_index.normalise(word) in body for word in HADITH_MARK)


def check(text: str) -> dict:
    """الحكم على حديث: مسموح / محتاج مصدر / مفيش حكم."""
    body = str(text or "")
    # الحكم مايتحسبش إلا في سياق حديث — «أي مما يلي صحيح؟» مش حكم على حديث.
    if not is_hadith(body):
        return {"state": "مش حديث", "note": ""}
    graded = has_grade(body)
    sourced = has_source(body)
    if graded and sourced:
        return {"state": "مسموح", "note": ""}
    if graded:
        return {"state": "محتاج مصدر",
                "note": "في حكم على الحديث من غير راوٍ ولا كتاب — الحكم ده "
                        "مايتقالش قبل ما نلاقي مصدره."}
    if is_hadith(body):
        return {"state": "بلا حكم", "note": ""}
    return {"state": "مش حديث", "note": ""}


def hint_for(text: str) -> str:
    """سطر نظام للرد اللي فيه حكم على حديث بلا مصدر."""
    result = check(text)
    if result["state"] != "محتاج مصدر":
        return ""
    return ("الطالب ذكر حكمًا على حديث من غير مصدر. ماتأكدش الحكم: قول إن ده محتاج "
            "مصدر (راوٍ أو كتاب)، واذكر النص بس من غير تصحيح ولا تضعيف.")

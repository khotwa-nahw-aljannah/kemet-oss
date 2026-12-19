"""تدريب الطالب على ورقة الامتحان الأزهري: ترويسة الكراسة، فروع المادة، عدد النقاط
الفرعية، حدود الطول، الإجباري والاختياري، الأسئلة المدمجة، توزيع الدرجات، تعدد
التعليل، مساحة الإجابة، اكتمال أركان الإجابة الشرعية، تعارض الإجابات، والاستخراج من نص.

بنود دفعة ٩ (high): ٩١٣–٩٣٤.
"""
from __future__ import annotations

import re

HEADER_FIELDS = ("اسم المادة", "الفرع", "المنطقة الأزهرية", "رقم الجلوس")

SUB_MARKS = ("أ", "ب", "ج", "د", "هـ", "و", "ز", "ح")

COMPULSORY = ("أجب عن جميع", "اجب عن جميع", "أجب عن كل", "اجب عن كل")
OPTIONAL = ("اختر", "أجب عن عدد", "اجب عن عدد")

SHARIA_ELEMENTS = ("الحكم", "الدليل", "الاستثناء", "القيد")


def answer_sheet_header(asset_available: bool = False, student=None) -> dict:
    """ترويسة كراسة الإجابة: صورة توضيحية من بنك الأصول ثم مراجعة الخانات (البند ٩١٣)."""
    if not asset_available:
        return {"ok": False, "blocked": True, "state": "blocked",
                "reason": "بنك الأصول المرفق مش موجود عندي — مفيش صورة ترويسة موثقة",
                "verdict": "blocked: الأصل (صورة الترويسة) مش متاح، مش هخترع صورة"}
    filled = {f: (student or {}).get(f, "") for f in HEADER_FIELDS}
    missing = [f for f, v in filled.items() if not str(v).strip()]
    return {"ok": not missing, "fields": filled, "missing": missing,
            "verdict": ("كل خانات الترويسة مكتملة" if not missing
                        else "ناقص في الترويسة: " + "، ".join(missing))}


def branch_split(subject: str, branches) -> dict:
    """تقسيم فروع المادة المركبة وتعليم عنوان الفرع والصفحة (البند ٩١٤)."""
    rows = [b for b in (branches or []) if str(b.get("title") or "").strip()]
    if len(rows) < 2:
        return {"ok": False, "verdict": f"{subject} مش مادة مركبة — فرع واحد أو مفيش فروع"}
    plan = [{"order": i + 1, "title": b["title"], "page": b.get("page", "")}
            for i, b in enumerate(rows)]
    return {"ok": True, "subject": subject, "plan": plan,
            "drill": "قبل كل سؤال: اكتب عنوان الفرع ورقم الصفحة",
            "verdict": f"{len(rows)} فرع في {subject} بترتيب الكتابة"}


def subpoint_counter(stem: str) -> dict:
    """عدد النقاط الفرعية المطلوبة وقائمة تحقق مرقمة بحروف (البند ٩١٥)."""
    text = str(stem or "")
    found = [m for m in re.findall(r"(?:^|[\s(])([أ-ي])\)", text)]
    numbered = re.findall(r"(?:^|\s)(\d+)\)", text)
    count = max(len(found), len(numbered))
    if count == 0:
        verbs = len(re.findall(
            r"(?:^|[\s،.:؛]|[وف])(اذكر|علل|قارن|وضح|عدد|بين)(?![\u0621-\u064a])", text))
        if verbs < 2:
            return {"ok": True, "count": 1, "checklist": ["أ) الإجابة كاملة"],
                    "verdict": "مطلب واحد — قائمة من نقطة واحدة"}
        return {"ok": True, "count": verbs, "checklist": [f"{SUB_MARKS[i]}) جزء {i + 1}" for i in range(verbs)],
                "verdict": f"{verbs} مطالب من أفعال الطلب — قائمة تحقق مرقمة"}
    checklist = [f"{SUB_MARKS[i]}) جزء {i + 1}" for i in range(count)]
    return {"ok": True, "count": count, "checklist": checklist,
            "verdict": f"{count} نقطة فرعية — علّم على كل جزء بعد كتابته"}


def essay_length(question: dict, standards=None) -> dict:
    """حدود الطول للأسئلة المقالية حسب المطلوب المسجل (البند ٩١٨)."""
    key = str(question.get("demand") or "")
    target = (standards or {}).get(key)
    if not target:
        return {"ok": False, "verdict": f"مفيش معيار طول مسجل للمطلب ({key or 'فاضي'})"}
    return {"ok": True, "demand": key, "lines": target,
            "drill": "اكتب الحكم والدليل أو السبب في حدود الطول من غير استطراد",
            "verdict": f"{key}: إجابة في حدود {target} سطر"}


def compulsory_or_optional(stem: str) -> dict:
    """السؤال إجباري ولا اختياري من رأس السؤال (البند ٩٢١)."""
    text = str(stem or "")
    if any(m in text for m in OPTIONAL):
        return {"ok": True, "mode": "اختياري",
                "drill": "اقرا رأس السؤال كامل وحدد عدد الأسئلة المطلوبة",
                "verdict": "السؤال اختياري — لازم تعرف العدد المطلوب"}
    if any(m in text for m in COMPULSORY):
        return {"ok": True, "mode": "إجباري", "drill": "كل النقاط مطلوبة",
                "verdict": "السؤال إجباري — كل النقاط مطلوبة"}
    return {"ok": True, "mode": "غير محدد", "drill": "اتأكد من رأس السؤال قبل البدء",
            "verdict": "الصيغة مش بتقول إجباري ولا اختياري صراحة"}


def split_combined(paragraph: str) -> dict:
    """تقسيم فقرة فيها مطالب مدمجة لمطالب مرقمة مستقلة (البند ٩٢٣)."""
    text = str(paragraph or "")
    parts = [p.strip() for p in re.split(r"\s*(?:؛|;|و(?=\s*(?:اذكر|علل|قارن|وضح|بين|عدد)))\s*", text) if p.strip()]
    if len(parts) < 2:
        return {"ok": False, "verdict": "الفقرة مطلب واحد — مش محتاجة تقسيم"}
    return {"ok": True, "demands": [{"order": i + 1, "text": p} for i, p in enumerate(parts)],
            "drill": "اكتب كل مطلب في سطر مستقل مرقم",
            "verdict": f"{len(parts)} مطلب مستقل من الفقرة"}


def grade_distribution(question: dict, rules=None) -> dict:
    """ربط درجة السؤال بالعناصر المطلوبة في الحل (البند ٩٢٥)."""
    marks = question.get("marks")
    if marks is None:
        return {"ok": False, "verdict": "السؤال من غير درجة مطبوعة"}
    rules = rules or {}
    elements = rules.get(int(marks)) or rules.get(str(marks))
    if not elements:
        return {"ok": False, "verdict": f"مفيش قاعدة عناصر لسؤال بـ{marks} درجة"}
    return {"ok": True, "marks": int(marks), "elements": int(elements),
            "drill": f"سؤال بـ{marks} درجة محتاج {elements} عنصر — عدّهم قبل البدء",
            "verdict": f"{marks} درجة = {elements} عنصر"}


def multi_cause(stem: str) -> dict:
    """عدد الأسباب المطلوبة في سؤال تعليل (البند ٩٢٦)."""
    text = str(stem or "")
    if "علل" not in text and "لماذا" not in text:
        return {"ok": True, "causes": 0, "verdict": "مش سؤال تعليل"}
    explicit = re.search(r"(\d+)\s*(?:أسباب|اسباب|أوجه|اوجه)", text)
    count = int(explicit.group(1)) if explicit else 1
    return {"ok": True, "causes": count,
            "drill": "اكتب السبب مباشرة قبل النتيجة من غير خلط",
            "verdict": f"{count} سبب مطلوب"}


def answer_space(exercise: dict) -> dict:
    """تلخيص الفكرة لتناسب المساحة المخصصة (البند ٩٢٨)."""
    limit = exercise.get("words_limit")
    if not limit:
        return {"ok": False, "verdict": "مفيش حد مساحة مسجل للتمرين"}
    draft = str(exercise.get("draft") or "").split()
    if len(draft) > int(limit):
        return {"ok": False, "words": len(draft), "limit": int(limit),
                "verdict": f"الإجابة {len(draft)} كلمة والمساحة {limit} — لخّص من غير إخلال بالمعنى"}
    return {"ok": True, "words": len(draft), "limit": int(limit),
            "verdict": f"{len(draft)} كلمة جوه المساحة ({limit})"}


def completeness(answer: dict, required=SHARIA_ELEMENTS) -> dict:
    """اكتمال أركان الإجابة الشرعية والعنصر الناقص (البند ٩٢٩)."""
    present = set(answer.get("elements") or [])
    missing = [e for e in required if e not in present]
    if missing:
        return {"ok": False, "missing": missing,
                "hint": "كمّل: " + "، ".join(missing),
                "verdict": f"الإجابة ناقصة {len(missing)} عنصر: " + "، ".join(missing)}
    return {"ok": True, "missing": [], "verdict": "الإجابة فيها كل العناصر المطلوبة"}


def conflicting_answers(answers) -> dict:
    """إجابتين متعارضتين لنقطة واحدة: يختار الأدق من المنهج (البند ٩٣١)."""
    rows = list(answers or [])
    if len(rows) < 2:
        return {"ok": True, "verdict": "إجابة واحدة — مفيش تعارض"}
    texts = {str(a.get("text", "")).strip() for a in rows if str(a.get("text", "")).strip()}
    if len(texts) < 2:
        return {"ok": True, "verdict": "الإجابات متطابقة — مفيش تعارض"}
    grounded = [a for a in rows if a.get("from_curriculum")]
    if len(grounded) == 1:
        return {"ok": True, "keep": grounded[0].get("text"), "drop": len(rows) - 1,
                "verdict": "الإجابة الأدق هي اللي من المنهج — امسح التانية"}
    return {"ok": False, "warn": True,
            "verdict": f"{len(texts)} إجابات متعارضة لنقطة واحدة — اكتب إجابة واحدة أدق"}


def extract_from_text(question: dict, text: str) -> dict:
    """الاستخراج من نص: اللفظ المطلوب مباشرة وموضعه باختصار (البند ٩٣٤)."""
    body = str(text or "")
    wanted = str(question.get("wanted") or "").strip()
    if not body.strip() or not wanted:
        return {"ok": False, "verdict": "نص أو لفظ مطلوب ناقص"}
    if wanted not in body:
        return {"ok": False, "verdict": f"اللفظ {wanted} مش موجود في النص — راجع السؤال"}
    position = body.index(wanted)
    return {"ok": True, "answer": wanted, "position": position,
            "hint": "اكتب اللفظ المطلوب مباشرة وحدد موضعه باختصار",
            "verdict": f"اللفظ موجود في الموضع {position}"}

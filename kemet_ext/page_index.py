"""فهرسة الصفحات والبحث البصري: رقم الصفحة المطبوع، فهرس بالعناوين، تقسيم الصفحة لفقرات،
ربط الفقرة بموضعها البصري، موضع السطر، رابط مباشر للفقرة، تظليل النتيجة، معاينة السياق،
البحث برقم الصفحة، البحث بجزء من عبارة، مطابقة شكل المصطلح، البحث بصورة السؤال، البحث عن
قانون من شكله، البحث عن المثال المحلول، التصفية بالمادة، تمييز شرح المدرس، سجل أصل
المعلومة، ربط الفقرة بمصدرها، ربط الملاحظة بالدرس، وبطاقة مرجع من صورة.

بنود دفعة ١٢ chatgpt (high): ١٥٥٩–١٥٩٦.
"""
from __future__ import annotations

import re

SOURCE_KINDS = ("كتاب", "كراسة", "ملزمة", "ورقة", "شرح مدرس")

TEACHER_MARKERS = ("قال المدرس", "الدكتور", "الشيخ قال", "شرح", "ملاحظة المدرس")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def detect_printed_page_number(text: str, meta: dict = None) -> dict:
    """اكتشاف رقم الصفحة المطبوع (البند ١٥٥٩)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    lines = [l.strip() for l in body.splitlines() if l.strip()]
    for line in (lines[:2] + lines[-2:] if len(lines) > 2 else lines):
        m = re.fullmatch(r"[\s\-–—]*([0-9\u0660-\u0669]{1,4})[\s\-–—]*", line)
        if m:
            return {"ok": True, "page_number": m.group(1), "line": line,
                    "verdict": f"رقم الصفحة المطبوع: {m.group(1)}"}
    if meta and meta.get("printed_number"):
        return {"ok": True, "page_number": str(meta["printed_number"]), "line": "",
                "verdict": f"رقم الصفحة من البيانات الوصفية: {meta['printed_number']}"}
    return {"ok": False, "verdict": "مفيش رقم صفحة مطبوع باين"}


def build_index(pages) -> dict:
    """بناء فهرس الصور حسب العناوين (البند ١٥٦١)."""
    rows = [p for p in (pages or []) if p.get("heading") or p.get("text")]
    if not rows:
        return {"ok": False, "verdict": "مفيش صفحات"}
    index = []
    for p in rows:
        heading = str(p.get("heading") or "").strip()
        if not heading:
            first = str(p.get("text") or "").strip().splitlines()
            heading = first[0][:40] if first else ""
        index.append({"page": p.get("page"), "heading": heading})
    missing = [i for i in index if not i["heading"]]
    return {"ok": not missing, "index": index, "missing": len(missing),
            "verdict": (f"فهرس {len(index)} صفحة بالعناوين" if not missing
                        else f"{len(missing)} صفحة بلا عنوان — يتحدد يدويًا")}


def split_paragraphs(page_text: str) -> dict:
    """تقسيم الصفحة إلى فقرات مرئية (البند ١٥٦٤)."""
    body = str(page_text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    blocks = [b.strip() for b in re.split(r"\n\s*\n", body) if b.strip()]
    if len(blocks) <= 1:
        lines = [l.strip() for l in body.splitlines() if l.strip()]
        blocks = lines if lines else [body.strip()]
    return {"ok": True, "paragraphs": blocks, "count": len(blocks),
            "verdict": f"{len(blocks)} فقرة قابلة للربط بموضعها"}


def link_paragraph_to_position(paragraph: str, bbox: dict) -> dict:
    """ربط الفقرة بموضعها البصري (البند ١٥٦٥)."""
    text = str(paragraph or "").strip()
    if not text:
        return {"ok": False, "verdict": "مفيش فقرة"}
    if not bbox or not all(k in bbox for k in ("page", "x", "y")):
        return {"ok": False, "verdict": "محتاج إحداثيات الفقرة (صفحة، س، ص)"}
    return {"ok": True, "paragraph": text[:60], "position": bbox,
            "verdict": f"الفقرة مربوطة بصفحة {bbox['page']} عند ({bbox['x']}, {bbox['y']})"}


def line_position(bbox: dict) -> dict:
    """تحديد موضع السطر داخل الصفحة (البند ١٥٦٦)."""
    if not bbox or "line" not in bbox:
        return {"ok": False, "verdict": "مفيش رقم سطر محدد"}
    return {"ok": True, "page": bbox.get("page"), "line": int(bbox["line"]),
            "verdict": f"الموضع: صفحة {bbox.get('page')} سطر {bbox['line']}"}


def paragraph_link(page: int, bbox: dict) -> dict:
    """رابط مباشر لموضع الفقرة (البند ١٥٦٧)."""
    if page is None or not bbox:
        return {"ok": False, "verdict": "محتاج الصفحة والإحداثيات"}
    link = f"kemet://page/{page}?x={bbox.get('x', 0)}&y={bbox.get('y', 0)}"
    return {"ok": True, "link": link, "verdict": "رابط مباشر للموضع جاهز"}


def highlight_result(bbox: dict) -> dict:
    """تظليل نتيجة البحث في الصفحة (البند ١٥٦٨)."""
    if not bbox or not all(k in bbox for k in ("x", "y")):
        return {"ok": False, "verdict": "مفيش إحداثيات للتظليل"}
    return {"ok": True, "highlight": bbox,
            "verdict": f"النتيجة متظللة عند ({bbox['x']}, {bbox['y']})"}


def context_preview(text: str, term: str, window: int = 40) -> dict:
    """معاينة السياق حول نتيجة البحث (البند ١٥٦٩)."""
    body = str(text or "")
    target = str(term or "").strip()
    if not body.strip() or not target:
        return {"ok": False, "verdict": "محتاج النص والكلمة"}
    idx = body.find(target)
    if idx < 0:
        return {"ok": False, "verdict": f"«{target}» مش موجودة"}
    start = max(0, idx - int(window))
    end = min(len(body), idx + len(target) + int(window))
    return {"ok": True, "preview": f"…{body[start:end]}…",
            "verdict": "سياق النتيجة جاهز"}


def search_by_page(page_number, index) -> dict:
    """البحث برقم الصفحة مباشرة (البند ١٥٧٠)."""
    rows = list(index or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش فهرس"}
    for row in rows:
        if str(row.get("page")) == str(page_number):
            return {"ok": True, "entry": row, "verdict": f"الصفحة {page_number} موجودة في الفهرس"}
    return {"ok": False, "verdict": f"الصفحة {page_number} مش في الفهرس"}


def search_partial(fragment: str, corpus) -> dict:
    """البحث بجزء من عبارة مكتوبة (البند ١٥٧١)."""
    frag = _norm(fragment)
    if not frag:
        return {"ok": False, "verdict": "مفيش جزء عبارة"}
    hits = [c for c in (corpus or []) if frag in _norm(c.get("text", ""))]
    if not hits:
        return {"ok": False, "verdict": "مفيش نتيجة للجزء ده"}
    return {"ok": True, "hits": hits, "count": len(hits),
            "verdict": f"{len(hits)} نتيجة للجزء «{fragment}»"}


def normalize_term_match(term: str, text: str) -> dict:
    """مطابقة المصطلح مع شكله المكتوب (البند ١٥٧٣)."""
    t = _norm(term)
    body = _norm(text)
    if not t:
        return {"ok": False, "verdict": "مفيش مصطلح"}
    exact = t in body
    loose = re.sub(r"[اأإآ]", "", t) in re.sub(r"[اأإآ]", "", body)
    if exact:
        return {"ok": True, "match": "مطابق", "verdict": "المصطلح مطابق حرفيًا"}
    if loose:
        return {"ok": True, "match": "مطابق بعد تجاهل الهمزات",
                "verdict": "المصطلح اتطابق بعد تجاهل اختلاف الهمزات"}
    return {"ok": False, "match": "غير موجود", "verdict": "المصطلح مش موجود في النص"}


def find_by_question_image(ocr_text: str, index) -> dict:
    """استرجاع الصفحة بصورة السؤال (البند ١٥٧٦)."""
    q = _norm(ocr_text)
    if not q:
        return {"ok": False, "verdict": "مفيش نص للسؤال"}
    words = [w for w in q.split() if len(w) > 3][:6]
    for row in (index or []):
        body = _norm(row.get("text", ""))
        if words and all(w in body for w in words[:3]):
            return {"ok": True, "page": row.get("page"),
                    "verdict": f"السؤال موجود في صفحة {row.get('page')}"}
    return {"ok": False, "verdict": "مفيش صفحة مطابقة للسؤال"}


def search_by_shape(shape: str, rules) -> dict:
    """البحث عن قانون من شكله (البند ١٥٧٨)."""
    sig = _norm(shape)
    if not sig:
        return {"ok": False, "verdict": "مفيش شكل محدد"}
    hits = [r for r in (rules or []) if sig in _norm(r.get("shape", ""))]
    if not hits:
        return {"ok": False, "verdict": "مفيش قانون بالشكل ده"}
    return {"ok": True, "hits": hits, "count": len(hits),
            "verdict": f"{len(hits)} قانون مطابق للشكل"}


def find_worked_example(start_text: str, corpus) -> dict:
    """البحث عن المثال المحلول وبقية خطواته (البند ١٥٨١)."""
    start = _norm(start_text)
    if not start:
        return {"ok": False, "verdict": "مفيش بداية مثال"}
    for row in (corpus or []):
        body = _norm(row.get("text", ""))
        if start in body:
            return {"ok": True, "page": row.get("page"), "steps": row.get("steps", []),
                    "verdict": f"المثال المحلول في صفحة {row.get('page')}"}
    return {"ok": False, "verdict": "مفيش مثال محلول بالبداية دي"}


def filter_by_subject(results, subject: str) -> dict:
    """تصفية البحث بحسب المادة (البند ١٥٨٩)."""
    rows = list(results or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش نتائج"}
    if not str(subject or "").strip():
        return {"ok": False, "verdict": "مفيش مادة محددة للتصفية"}
    kept = [r for r in rows if _norm(r.get("subject", "")) == _norm(subject)]
    return {"ok": bool(kept), "kept": kept, "count": len(kept),
            "verdict": (f"{len(kept)} نتيجة في مادة {subject}" if kept
                        else f"مفيش نتائج في مادة {subject}")}


def separate_teacher_notes(text: str) -> dict:
    """تمييز شرح المدرس عن نص الكتاب (البند ١٥٩١)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    hits = [m for m in TEACHER_MARKERS if _norm(m) in _norm(body)]
    if not hits:
        return {"ok": True, "teacher": [], "book": body,
                "verdict": "كله نص كتاب — مفيش شرح مدرس"}
    return {"ok": True, "teacher": hits,
            "verdict": "شرح المدرس باين ومفصول: " + "، ".join(hits)}


def source_label(item: dict) -> dict:
    """سجل أصل المعلومة الشخصية (البند ١٥٩٢)."""
    kind = str((item or {}).get("source") or "").strip()
    if kind not in SOURCE_KINDS:
        return {"ok": False, "verdict": "أصل غير معروف: " + "، ".join(SOURCE_KINDS)}
    return {"ok": True, "source": kind, "page": (item or {}).get("page"),
            "label": f"من {kind}" + (f" صفحة {(item or {}).get('page')}" if (item or {}).get("page") else ""),
            "verdict": f"أصل المعلومة: {kind}"}


def link_to_source(note: dict, page: dict) -> dict:
    """ربط الفقرة بمصدرها الأصلي (البند ١٥٩٤)."""
    if not note or not page:
        return {"ok": False, "verdict": "محتاج الملاحظة والصفحة"}
    if not str(note.get("text") or "").strip():
        return {"ok": False, "verdict": "الملاحظة فاضية"}
    return {"ok": True, "note": note.get("text")[:50], "source_page": page.get("page"),
            "link": paragraph_link(page.get("page", 0), {"x": 0, "y": 0})["link"],
            "verdict": f"الملاحظة مربوطة بصفحة {page.get('page')}"}


def link_note_to_lesson(note: dict, lesson: str) -> dict:
    """ربط الملاحظة بموضع الدرس (البند ١٥٩٥)."""
    if not note or not str(lesson or "").strip():
        return {"ok": False, "verdict": "محتاج الملاحظة والدرس"}
    return {"ok": True, "note": note.get("text", "")[:50], "lesson": lesson,
            "paragraph": note.get("paragraph"),
            "verdict": f"الملاحظة مربوطة بدرس {lesson}" + (
                f" وفقرة {note.get('paragraph')}" if note.get("paragraph") else "")}


def reference_card(image: dict) -> dict:
    """إنشاء بطاقة مرجع من صورة (البند ١٥٩٦)."""
    if not image:
        return {"ok": False, "verdict": "مفيش صورة"}
    if not str(image.get("text") or "").strip():
        return {"ok": False, "verdict": "مفيش نص مستخرج — مفيش بطاقة من غير محتوى"}
    card = {"text": str(image["text"])[:120], "page": image.get("page"),
            "subject": image.get("subject", ""), "source": image.get("source", "كراسة")}
    return {"ok": True, "card": card,
            "verdict": "بطاقة مرجع جاهزة من الصورة"}

"""ربط الملاحظات وحفظ الصور: ربط الملاحظة بالسؤال والموضوع الفرعي، ربط صورة السؤال بالحل،
كشف الملاحظات المنفصلة عن مصدرها، معرف ثابت للفقرة، إصدارات الصفحة، وسم طريقة التدوين،
تعليق الطالب، فصل دفاتر المواد، سجل محتويات الكراسة، كشف الخروج عن الترتيب، صفحة الفهرس،
العناوين المتكررة، الفواصل بين الأعمدة، مصدر كل نتيجة، حجم الصورة، التخزين خارج القاعدة،
بصمة الملف، تنظيف المؤقت، حد الأبعاد، احتفاظ الصور المرفوضة، حذف المشتقات، ملكية الصورة،
فحص الملكية قبل OCR، وعزل مهام OCR.

بنود دفعة ١٢ chatgpt (high): ١٥٩٧–١٦٤٥.
"""
from __future__ import annotations

import hashlib
import re

MAX_UPLOAD_KB = 400.0
MAX_DIMENSION = 2400
REJECTED_RETENTION_DAYS = 7


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def link_note_to_question(note: dict, question: dict) -> dict:
    """ربط الملاحظة بمسألة سابقة (البند ١٥٩٧)."""
    if not note or not question:
        return {"ok": False, "verdict": "محتاج الملاحظة والسؤال"}
    if not str(note.get("text") or "").strip() or question.get("id") is None:
        return {"ok": False, "verdict": "الملاحظة فاضية أو السؤال بلا معرّف"}
    return {"ok": True, "note": note["text"][:50], "question": question["id"],
            "verdict": f"الملاحظة مربوطة بالسؤال {question['id']}"}


def link_question_to_solution(question_image: dict, solution_image: dict) -> dict:
    """ربط صورة السؤال بصورة الحل (البند ١٥٩٨)."""
    q = str((question_image or {}).get("id") or "").strip()
    s = str((solution_image or {}).get("id") or "").strip()
    if not q or not s:
        return {"ok": False, "verdict": "محتاج معرّف الصورتين"}
    if q == s:
        return {"ok": False, "verdict": "نفس الصورة مش سؤال وحل"}
    return {"ok": True, "pair": {q: s}, "verdict": "صورة السؤال مربوطة بصورة الحل"}


def link_note_to_subtopic(note: dict, subtopic: str) -> dict:
    """ربط الملاحظة بموضوع فرعي (البند ١٦٠١)."""
    if not note or not str(subtopic or "").strip():
        return {"ok": False, "verdict": "محتاج الملاحظة والموضوع الفرعي"}
    return {"ok": True, "note": note.get("text", "")[:50], "subtopic": subtopic,
            "verdict": f"الملاحظة مربوطة بالموضوع الفرعي {subtopic}"}


def detect_orphan_notes(notes, pages) -> dict:
    """كشف الملاحظات المنفصلة عن مصدرها (البند ١٦٠٦)."""
    rows = list(notes or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش ملاحظات"}
    known = {str(p.get("id")) for p in (pages or [])}
    orphans = [n for n in rows if str(n.get("page_id")) not in known]
    if orphans:
        return {"ok": False, "orphans": len(orphans),
                "verdict": f"{len(orphans)} ملاحظة مصدرها مش موجود — يتعلّم أو يتشال"}
    return {"ok": True, "orphans": 0, "verdict": f"{len(rows)} ملاحظة كلها مربوطة بمصدرها"}


def stable_paragraph_id(page: int, paragraph_index: int, text: str) -> dict:
    """معرف ثابت لكل فقرة مصورة (البند ١٦٠٨)."""
    if page is None or not str(text or "").strip():
        return {"ok": False, "verdict": "محتاج الصفحة ونص الفقرة"}
    digest = hashlib.sha256(
        (f"{page}|{paragraph_index}|{_norm(text)[:80]}").encode("utf-8")).hexdigest()[:12]
    return {"ok": True, "paragraph_id": digest, "page": page, "index": paragraph_index,
            "verdict": f"معرف الفقرة الثابت: {digest}"}


def page_versions(old: dict, new: dict) -> dict:
    """إصدارات الصفحة بعد إعادة التصوير (البند ١٦٠٩)."""
    if not old or not new:
        return {"ok": False, "verdict": "محتاج النسختين"}
    old_id = str(old.get("id") or "").strip()
    new_id = str(new.get("id") or "").strip()
    if not old_id or not new_id:
        return {"ok": False, "verdict": "النسخة بلا معرّف"}
    version = int(new.get("version", int(old.get("version", 1)) + 1))
    return {"ok": True, "old": old_id, "new": new_id, "version": version,
            "keep_links": True,
            "verdict": f"إصدار جديد ({version}) والروابط القديمة بتتحول للجديد مش بتضيع"}


def tag_note_method(note: dict) -> dict:
    """وسم الملاحظة بحسب طريقة تدوينها (البند ١٦١٢)."""
    if not note:
        return {"ok": False, "verdict": "مفيش ملاحظة"}
    method = str(note.get("method") or "").strip()
    if method not in ("منقول حرفيًا", "بأسلوبي"):
        return {"ok": False, "verdict": "طريقة تدوين غير معروفة"}
    return {"ok": True, "method": method,
            "verdict": f"الملاحظة موسومة: {method}"}


def student_comment(image: dict, comment: str) -> dict:
    """حفظ تعليق الطالب على صورة الصفحة (البند ١٦١٤)."""
    if not image or not str(comment or "").strip():
        return {"ok": False, "verdict": "محتاج الصورة والتعليق"}
    return {"ok": True, "image": image.get("id"), "comment": comment,
            "text_modified": False,
            "verdict": "التعليق محفوظ منفصل عن نص الصفحة"}


def separate_notebooks(items) -> dict:
    """فصل دفاتر المواد المختلفة (البند ١٦١٧)."""
    rows = [i for i in (items or []) if str(i.get("subject") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش عناصر بمواد محددة"}
    by_subject = {}
    for i in rows:
        by_subject.setdefault(str(i["subject"]), []).append(i.get("page"))
    return {"ok": True, "notebooks": {k: len(v) for k, v in by_subject.items()},
            "verdict": f"{len(by_subject)} دفتر مفصول: " + "، ".join(sorted(by_subject))}


def notebook_contents(notebook: dict) -> dict:
    """سجل محتويات كل كراسة (البند ١٦١٨)."""
    if not notebook:
        return {"ok": False, "verdict": "مفيش كراسة"}
    pages = [p for p in (notebook.get("pages") or []) if p is not None]
    if not pages:
        return {"ok": True, "contents": [], "count": 0,
                "verdict": "الكراسة فاضية"}
    return {"ok": True, "contents": sorted(pages), "count": len(pages),
            "verdict": f"الكراسة فيها {len(pages)} صفحة"}


def detect_out_of_order(pages) -> dict:
    """كشف الصفحات الخارجة عن ترتيبها (البند ١٦٢٠)."""
    rows = [p for p in (pages or []) if p.get("number") is not None]
    if len(rows) < 2:
        return {"ok": False, "verdict": "محتاج صفحتين مرقمتين على الأقل"}
    numbers = [int(p["number"]) for p in rows]
    misplaced = [i for i in range(1, len(numbers)) if numbers[i] < numbers[i - 1]]
    if misplaced:
        return {"ok": False, "misplaced_at": misplaced,
                "verdict": f"{len(misplaced)} صفحة في غير ترتيبها"}
    return {"ok": True, "misplaced_at": [], "verdict": "الصفحات بترتيبها"}


def detect_index_page(text: str) -> dict:
    """كشف صفحة الفهرس المصورة (البند ١٦٢٥)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    markers = ("فهرس", "المحتويات", "الصفحة", "الباب")
    dots = len(re.findall(r"\.{3,}|…{2,}", body))
    hits = [m for m in markers if m in body]
    if hits and (dots >= 2 or len(hits) >= 2):
        return {"ok": True, "is_index": True, "markers": hits,
                "verdict": "دي صفحة فهرس — تتستخدم لتقسيم الكتاب"}
    return {"ok": True, "is_index": False, "verdict": "مش صفحة فهرس"}


def repeated_headings(pages) -> dict:
    """كشف العناوين المتكررة بين الصفحات (البند ١٦٢٨)."""
    rows = [p for p in (pages or []) if str(p.get("heading") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش عناوين"}
    counts = {}
    for p in rows:
        key = _norm(p["heading"])
        counts.setdefault(key, []).append(p.get("page"))
    running = {k: v for k, v in counts.items() if len(v) > 2}
    return {"ok": True, "running_headers": running,
            "verdict": (f"{len(running)} عنوان متكرر — ده عنوان جاري مش درس جديد"
                        if running else "مفيش عناوين متكررة")}


def detect_columns(meta: dict) -> dict:
    """كشف الفواصل بين الأعمدة (البند ١٦٣٠)."""
    if not meta:
        return {"ok": False, "verdict": "مفيش بيانات صفحة"}
    columns = int(meta.get("columns", 1))
    if columns < 1:
        return {"ok": False, "verdict": "عدد أعمدة غير صالح"}
    if columns == 1:
        return {"ok": True, "columns": 1, "order": "عادي",
                "verdict": "صفحة عمود واحد — القراءة عادية"}
    return {"ok": True, "columns": columns, "order": "عمود بعمود",
            "verdict": f"صفحة {columns} أعمدة — تتقرا عمود كامل قبل التاني"}


def label_result_source(result: dict) -> dict:
    """تحديد مصدر كل نتيجة بحث (البند ١٦٣٥)."""
    if not result:
        return {"ok": False, "verdict": "مفيش نتيجة"}
    source = str(result.get("source") or "").strip()
    if not source:
        return {"ok": False, "verdict": "النتيجة بلا مصدر — ما تتعرضش من غير تمييز"}
    return {"ok": True, "label": f"من {source}" + (
        f" صفحة {result.get('page')}" if result.get("page") else ""),
        "verdict": f"مصدر النتيجة: {source}"}


def adaptive_image_size(meta: dict) -> dict:
    """حجم صورة متكيف قبل الرفع (البند ١٦٣٦)."""
    if not meta:
        return {"ok": False, "verdict": "مفيش بيانات صورة"}
    kb = float(meta.get("kb", 0))
    if kb <= 0:
        return {"ok": False, "verdict": "حجم الصورة غير صالح"}
    if kb <= MAX_UPLOAD_KB:
        return {"ok": True, "resize": False, "kb": kb,
                "verdict": "الحجم مناسب للرفع"}
    factor = round((MAX_UPLOAD_KB / kb) ** 0.5, 2)
    return {"ok": True, "resize": True, "target_kb": MAX_UPLOAD_KB, "scale": factor,
            "verdict": f"الصورة {kb:g} ك.ب — تتصغر لحوالي {factor:.0%} قبل الرفع"}


def store_outside_db(image: dict) -> dict:
    """تخزين الصور خارج قاعدة البيانات (البند ١٦٣٧)."""
    if not image:
        return {"ok": False, "verdict": "مفيش صورة"}
    if image.get("store_bytes_in_db"):
        return {"ok": False, "blocked": True,
                "verdict": "بايتات الصورة ما تتخزنش في الجداول — تتحفظ في مخزن ملفات"}
    if not str(image.get("path") or "").strip():
        return {"ok": False, "verdict": "مفيش مسار ملف للصورة"}
    return {"ok": True, "path": image["path"],
            "verdict": "الصورة في مخزن الملفات والقاعدة فيها المرجع بس"}


def file_fingerprint(data: str) -> dict:
    """حساب بصمة الملف قبل الحفظ (البند ١٦٣٨)."""
    body = str(data or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش محتوى للبصمة"}
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]
    return {"ok": True, "fingerprint": digest,
            "verdict": f"بصمة الملف {digest} — تمنع الرفع المكرر"}


def is_duplicate(fingerprint: str, known) -> dict:
    """كشف الصورة المرفوعة قبل كده (البند ١٦٣٨)."""
    known_set = {str(k) for k in (known or [])}
    if not str(fingerprint or "").strip():
        return {"ok": False, "verdict": "مفيش بصمة"}
    if fingerprint in known_set:
        return {"ok": True, "duplicate": True,
                "verdict": "الصورة مرفوعة قبل كده — بتستخدم نسختها المحفوظة"}
    return {"ok": True, "duplicate": False, "verdict": "صورة جديدة — تتحفظ"}


def cleanup_temp(files, now: float) -> dict:
    """تنظيف النسخ المؤقتة للصور (البند ١٦٣٩)."""
    rows = [f for f in (files or []) if f.get("created") is not None]
    if not rows:
        return {"ok": False, "verdict": "مفيش ملفات مؤقتة"}
    stale = [f for f in rows if float(now) - float(f["created"]) > 86400]
    if stale:
        return {"ok": False, "stale": len(stale), "total": len(rows),
                "verdict": f"{len(stale)} ملف مؤقت عدّى ٢٤ ساعة — يتمسح"}
    return {"ok": True, "stale": 0, "verdict": "مفيش ملفات مؤقتة قديمة"}


def check_dimensions(width: int, height: int) -> dict:
    """حد أقصى لأبعاد الصورة (البند ١٦٤٠)."""
    w, h = int(width), int(height)
    if w <= 0 or h <= 0:
        return {"ok": False, "verdict": "أبعاد غير صالحة"}
    longest = max(w, h)
    if longest > MAX_DIMENSION:
        return {"ok": False, "too_large": True, "longest": longest,
                "verdict": f"أطول ضلع {longest} أكبر من {MAX_DIMENSION} — تتصغر الأول"}
    return {"ok": True, "too_large": False, "verdict": "الأبعاد في الحد"}


def rejected_retention(rejected: dict, now: float) -> dict:
    """سياسة الاحتفاظ بالصور المرفوضة (البند ١٦٤١)."""
    if not rejected:
        return {"ok": False, "verdict": "مفيش صورة مرفوضة"}
    age_days = float(now) - float(rejected.get("rejected_at", 0))
    if age_days > REJECTED_RETENTION_DAYS:
        return {"ok": True, "delete": True, "age_days": round(age_days, 1),
                "verdict": f"الصورة المرفوضة عدّت {REJECTED_RETENTION_DAYS} أيام — تتمسح"}
    return {"ok": True, "delete": False, "age_days": round(age_days, 1),
            "verdict": "الصورة المرفوضة لسه في فترة الاحتفاظ"}


def delete_with_derivatives(image: dict, derivatives) -> dict:
    """حذف الصورة مع جميع مشتقاتها (البند ١٦٤٢)."""
    if not image or image.get("id") is None:
        return {"ok": False, "verdict": "مفيش صورة محددة"}
    rows = [d for d in (derivatives or []) if str(d.get("image_id")) == str(image["id"])]
    return {"ok": True, "image": image["id"], "derivatives": len(rows),
            "delete_all": True,
            "verdict": f"الصورة و{len(rows)} مشتق (قصاصات ونصوص) هيتشالوا مع بعض"}


def ownership_filter(query_owner: str, requester: str) -> dict:
    """حماية ملكية الصورة في كل استعلام (البند ١٦٤٣)."""
    if not str(query_owner or "").strip() or not str(requester or "").strip():
        return {"ok": False, "verdict": "محتاج مالك الاستعلام والطالب"}
    if _norm(query_owner) != _norm(requester):
        return {"ok": False, "blocked": True,
                "verdict": "الاستعلام لازم يكون محصور في مالك الصورة"}
    return {"ok": True, "owner": query_owner, "verdict": "الاستعلام محصور في مالك الصورة"}


def check_attachment_ownership(attachment: dict, sender: str) -> dict:
    """فحص ملكية المرفق قبل OCR (البند ١٦٤٤)."""
    if not attachment:
        return {"ok": False, "verdict": "مفيش مرفق"}
    owner = str(attachment.get("owner") or "").strip()
    if not owner:
        return {"ok": False, "blocked": True, "verdict": "المرفق بلا مالك — ممنوع OCR"}
    if _norm(owner) != _norm(str(sender or "")):
        return {"ok": False, "blocked": True,
                "verdict": f"المرفق بتاع {owner} ومتبعتش من صاحبه"}
    return {"ok": True, "verdict": "الملكية مؤكدة — OCR يبدأ"}


def isolate_ocr_jobs(jobs) -> dict:
    """عزل مهام OCR بين الرسائل (البند ١٦٤٥)."""
    rows = [j for j in (jobs or []) if j.get("message_id") is not None]
    if not rows:
        return {"ok": False, "verdict": "مفيش مهام OCR"}
    seen = {}
    mixed = []
    for j in rows:
        key = str(j["message_id"])
        if key in seen and seen[key] != j.get("job_id"):
            mixed.append(key)
        seen[key] = j.get("job_id")
    if mixed:
        return {"ok": False, "mixed": mixed,
                "verdict": "أكتر من مهمة على نفس الرسالة — لازم عزل"}
    return {"ok": True, "jobs": len(rows), "verdict": f"{len(rows)} مهمة معزولة لكل رسالة"}

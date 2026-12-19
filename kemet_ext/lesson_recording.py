"""تسجيل الحصة: استقبال التسجيل الطويل وتقسيمه، تسميات المتحدثين، علامات بداية الموضوع، الفهرس
الزمني، وضوح الصوت، مراجعة الكلمة المشكوك فيها، أسئلة الطلاب، التنبيه الامتحاني، انقطاع التسجيل،
حالة التفريغ واستئنافه، تجميع الحصص المتتابعة، التعريفات والتقسيمات المنطوقة، ملاحظات الموضوع،
فصل كلام المدرس عن التلخيص، واجب الحصة وموعده، ربط الصفحات، اختلاف التفريغ عن المكتوب، وإذن التسجيل.

بنود دفعة ١٤ chatgpt (high): ١٨٧١–١٩٠٠.
"""
from __future__ import annotations

import re

CONSENT_STATES = ("مسموح", "غير مسموح", "غير معروف")

CHUNK_STATUS = ("مكتمل", "متعثر")

DIVISION_MARKERS = ("ينقسم", "أنواعه", "أقسامه", "شروطه", "أقسام")

QUESTION_MARKERS = ("؟", "هل ", "ما ", "لماذا", "إزاي", "كيف", "متى", "أين", "يعني إيه")

HINT_MARKERS = ("مهم", "خد بالك", "هيجي في الامتحان", "تنبيه", "ركز", "ملحوظة")

DUE_MARKERS = ("التسليم", "تسلموا", "آخر ميعاد", "الخميس", "الحد", "السبت", "الأحد", "الاثنين",
               "الثلاثاء", "الأربعاء", "الجمعة")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def _num(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError("رقم غير صالح")


def accept_recording(duration_min, size_mb, max_min: float = 90) -> dict:
    """١٨٧١: المدة والحجم يُفحصان، والطويل يُقسّم قبل المعالجة."""
    try:
        d = _num(duration_min)
        s = _num(size_mb)
    except ValueError:
        return {"ok": False, "reason": "مدة أو حجم غير صالح"}
    if d <= 0 or s <= 0:
        return {"ok": False, "reason": "مدة أو حجم غير صالح"}
    return {"ok": True, "duration_min": d, "size_mb": s,
            "needs_chunking": d > max_min}


def chunk_plan(duration_min, chunk_min: float = 15) -> dict:
    """١٨٧١: أجزاء زمنية متتابعة تغطي التسجيل كاملًا."""
    try:
        d = _num(duration_min)
        c = _num(chunk_min)
    except ValueError:
        return {"ok": False, "reason": "مدة غير صالحة"}
    if d <= 0 or c <= 0:
        return {"ok": False, "reason": "مدة غير صالحة"}
    chunks = []
    start = 0.0
    while start < d:
        end = min(start + c, d)
        chunks.append({"start_min": round(start, 2), "end_min": round(end, 2)})
        start = end
    return {"ok": True, "chunks": chunks, "count": len(chunks), "covers_all": True}


def speaker_labels(count) -> dict:
    """١٨٧٣: تسميات مؤقتة للمتحدثين دون افتراض هوياتهم."""
    try:
        n = int(count)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد متحدثين غير صالح"}
    if n <= 0:
        return {"ok": False, "reason": "عدد متحدثين غير صالح"}
    return {"ok": True, "labels": [f"متحدث {i}" for i in range(1, n + 1)],
            "assume_identity": False}


def topic_marker(title: str, time: str, confidence: float) -> dict:
    """١٨٧٤: علامة زمنية عند بداية الموضوع بدرجة ثقتها."""
    if not str(title or "").strip() or not str(time or "").strip():
        return {"ok": False, "reason": "العلامة تحتاج العنوان والتوقيت"}
    try:
        c = _num(confidence)
    except ValueError:
        return {"ok": False, "reason": "ثقة غير صالحة"}
    if not 0 <= c <= 1:
        return {"ok": False, "reason": "ثقة خارج النطاق"}
    return {"ok": True, "title": str(title).strip(), "time": str(time).strip(),
            "confidence": c, "needs_review": c < 0.7}


def timeline_entry(text: str, start: str, end: str) -> dict:
    """١٨٧٥: كل فقرة مربوطة ببدايتها ونهايتها في التسجيل."""
    if not str(text or "").strip() or not str(start or "").strip() or not str(end or "").strip():
        return {"ok": False, "reason": "الفقرة تحتاج نصها وبدايتها ونهايتها"}
    return {"ok": True, "text": str(text).strip(), "start": str(start).strip(),
            "end": str(end).strip(), "seekable": True}


def clarity_gate(score, threshold: float = 0.7) -> dict:
    """١٨٧٦: المقطع غير الواضح يُعلّم للمراجعة لا يُخمَّن."""
    try:
        s = _num(score)
    except ValueError:
        return {"ok": False, "reason": "درجة وضوح غير صالحة"}
    unclear = s < threshold
    return {"ok": True, "score": s, "unclear": unclear,
            "flag_for_review": unclear, "guess_text": False}


def review_segment(word: str, time: str) -> dict:
    """١٨٧٨: الكلمة المشكوك فيها بتوقيتها ورابط مقطعها."""
    if not str(word or "").strip() or not str(time or "").strip():
        return {"ok": False, "reason": "المراجعة تحتاج الكلمة وتوقيتها"}
    return {"ok": True, "word": str(word).strip(), "time": str(time).strip(),
            "play_clip": True}


def student_questions(lines: list) -> dict:
    """١٨٨٠: الجمل الاستفهامية بتوقيتها، منفصلة عن الرد الذي يليها."""
    found = []
    for line in lines or []:
        if not isinstance(line, dict):
            continue
        text = str(line.get("text", "")).strip()
        time = str(line.get("time", "")).strip()
        if not text:
            continue
        if any(_norm(m) in _norm(text) or m in text for m in QUESTION_MARKERS):
            found.append({"question": text, "time": time or None,
                          "answer_merged": False})
    return {"ok": True, "questions": found, "count": len(found)}


def exam_hint(text: str, time: str = "") -> dict:
    """١٨٨٢: ما صرح به المدرس فقط، بلا اختراع توقعات امتحانية."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "لا نص بلا عبارة"}
    explicit = any(_norm(m) in _norm(t) for m in HINT_MARKERS)
    return {"ok": True, "text": t, "time": str(time or "").strip() or None,
            "explicit": explicit, "invented_expectation": False}


def detect_gaps(times: list, expected_interval: float) -> dict:
    """١٨٨٤: القفزات الزمنية مواضع فقدان محتمل تُطلب مراجعتها."""
    try:
        interval = _num(expected_interval)
    except ValueError:
        return {"ok": False, "reason": "فاصل زمني غير صالح"}
    nums = []
    for t in times or []:
        try:
            nums.append(_num(t))
        except ValueError:
            return {"ok": False, "reason": "توقيت غير صالح", "time": t}
    gaps = []
    for a, b in zip(nums, nums[1:]):
        if b - a > interval * 1.5:
            gaps.append({"from": a, "to": b})
    return {"ok": True, "gaps": gaps, "ask_student_to_check": bool(gaps)}


def chunk_status(statuses: list) -> dict:
    """١٨٨٥: حالة كل جزء، وإعادة معالجة الفاشل فقط."""
    if not isinstance(statuses, list) or not statuses:
        return {"ok": False, "reason": "لا أجزاء"}
    done, failed = [], []
    for n, s in enumerate(statuses, 1):
        state = str(s or "").strip()
        if state not in CHUNK_STATUS:
            return {"ok": False, "reason": "حالة جزء غير معروفة", "state": state}
        (done if state == "مكتمل" else failed).append(n)
    return {"ok": True, "completed": done, "failed": failed,
            "retry_failed_only": bool(failed)}


def resume(last_done_chunk, task_id: str) -> dict:
    """١٨٨٦: الاستئناف من الجزء التالي دون إعادة الأجزاء الناجحة."""
    if not str(task_id or "").strip():
        return {"ok": False, "reason": "الاستئناف يحتاج معرف المهمة"}
    try:
        n = int(last_done_chunk)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "رقم الجزء غير صالح"}
    if n < 0:
        return {"ok": False, "reason": "رقم الجزء غير صالح"}
    return {"ok": True, "task_id": str(task_id).strip(), "next_chunk": n + 1,
            "redo_completed": False}


def merge_lessons(lessons: list) -> dict:
    """١٨٨٧: الحصص المتتابعة بترتيب تاريخها مع مصدر كل فقرة."""
    clean = []
    for l in lessons or []:
        if not isinstance(l, dict):
            continue
        date = str(l.get("date", "")).strip()
        text = str(l.get("text", "")).strip()
        if date and text:
            clean.append({"date": date, "text": text,
                          "source": str(l.get("source", "")).strip() or date})
    if not clean:
        return {"ok": False, "reason": "لا تسجيلات مرتبطة بالباب"}
    clean.sort(key=lambda x: x["date"])
    return {"ok": True, "lessons": clean, "keep_source": True}


def spoken_definitions(lines: list) -> dict:
    """١٨٨٩: التعريف المنطوق بتوقيته ويحتاج مراجعة قبل الاعتماد."""
    found = []
    for line in lines or []:
        if not isinstance(line, dict):
            continue
        text = str(line.get("text", "")).strip()
        if _norm("هو") in _norm(text) or _norm("يعني") in _norm(text) or _norm("تعريف") in _norm(text):
            found.append({"text": text, "time": str(line.get("time", "")).strip() or None,
                          "needs_review": True})
    return {"ok": True, "definitions": found, "count": len(found)}


def spoken_divisions(lines: list) -> dict:
    """١٨٩٠: التقسيمات المنطوقة (ينقسم/أنواعه/أقسامه) مع النص المحيط والتوقيت."""
    found = []
    for line in lines or []:
        if not isinstance(line, dict):
            continue
        text = str(line.get("text", "")).strip()
        if any(_norm(m) in _norm(text) for m in DIVISION_MARKERS):
            found.append({"text": text, "time": str(line.get("time", "")).strip() or None})
    return {"ok": True, "divisions": found, "count": len(found)}


def topic_note(topic: str, time: str, note: str) -> dict:
    """١٨٩١: الملاحظة مربوطة بموضوع وتوقيت وتظهر عند فتح الموضوع."""
    if not str(topic or "").strip() or not str(note or "").strip():
        return {"ok": False, "reason": "الملاحظة تحتاج موضوعها ونصها"}
    return {"ok": True, "topic": str(topic).strip(), "time": str(time or "").strip() or None,
            "note": str(note).strip(), "shown_with_topic": True}


def separate_summary(extracted: str, inference: str = "") -> dict:
    """١٨٩٢: كلام المدرس في قسم، واستنتاج الملخص في قسم آخر موسوم."""
    if not str(extracted or "").strip():
        return {"ok": False, "reason": "لا نص مستخرج"}
    inf = str(inference or "").strip()
    out = {"ok": True, "extracted": str(extracted).strip(), "inference": inf or None,
           "labelled_as_summary": bool(inf)}
    if inf:
        out["text"] = f"المستخرج: {str(extracted).strip()}\nتلخيص كيميت: {inf}"
    return out


def homework_from_recording(text: str, time: str = "", confirmed: bool = False) -> dict:
    """١٨٩٤: الواجب المقترح من آخر التسجيل يُسجل بعد تأكيد الطالب."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "لا واجب بلا نص"}
    if not confirmed:
        return {"ok": True, "saved": False, "needs_confirmation": True,
                "text": t, "time": str(time or "").strip() or None}
    return {"ok": True, "saved": True, "text": t, "time": str(time or "").strip() or None}


def due_date_spoken(phrase: str, confirmed: bool = False) -> dict:
    """١٨٩٥: الموعد المنطوق يُعرض مقترحًا ولا يصير تذكيرًا قبل تأكيده."""
    p = str(phrase or "").strip()
    if not p:
        return {"ok": False, "reason": "لا موعد بلا عبارة"}
    explicit = any(_norm(m) in _norm(p) for m in DUE_MARKERS)
    return {"ok": True, "phrase": p, "explicit": explicit,
            "reminder_created": bool(confirmed) and explicit,
            "needs_confirmation": not confirmed}


def link_pages(start: str, end: str, page_range: str, confirmed: bool = False) -> dict:
    """١٨٩٦: ربط المقطع بنطاق صفحات بعد مراجعة الطالب."""
    if not str(start or "").strip() or not str(end or "").strip() or not str(page_range or "").strip():
        return {"ok": False, "reason": "الربط يحتاج المقطع ونطاق الصفحات"}
    return {"ok": True, "start": str(start).strip(), "end": str(end).strip(),
            "pages": str(page_range).strip(), "reviewed": bool(confirmed)}


def transcript_diff(transcript: str, written: str) -> dict:
    """١٨٩٩: اختلافات التفريغ عن المكتوب تُعرض بلا تصحيح تلقائي لكلام المدرس."""
    a = _norm(transcript).split()
    b = _norm(written).split()
    if not a or not b:
        return {"ok": False, "reason": "المقارنة تحتاج النصين"}
    diffs = [{"position": n, "transcript": x, "written": y}
             for n, (x, y) in enumerate(zip(a, b), 1) if x != y]
    return {"ok": True, "differences": diffs, "identical": not diffs and len(a) == len(b),
            "auto_correct": False}


def recording_consent(state: str) -> dict:
    """١٩٠٠: إذن التسجيل يُسجل، ولا مشاركة بلا إذن."""
    s = str(state or "").strip()
    if s not in CONSENT_STATES:
        return {"ok": False, "reason": "حالة إذن غير معروفة", "state": s}
    allowed = s == "مسموح"
    return {"ok": True, "state": s, "may_share": allowed,
            "block_sharing": not allowed}

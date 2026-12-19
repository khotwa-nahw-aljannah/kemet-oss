"""تدفق الدرس ومواد المدرس (chatgpt 14، ٢٨ بندًا): عدّاد الحصص، الغياب، أرشيف المجموعات،
مكان الحصة، فهرسة أمثلة المدرس وحواشيه، تبعية الملاحق، تعديلات المدرس، فروق الحل،
تفريغ الصوت وأسماء المتحدثين، ملخصات بأطوال مختلفة، وأنواع الواجب.

القاعدة: كل حاجة متسجلة بمصدرها وتاريخها، واللي مش متأكد منه يتسجّل «غير محدد».
"""
from __future__ import annotations

import re


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def lessons_remaining(total: int, used: int) -> dict:
    """١٨٠١: عدّاد الدروس المتبقية في الشهر أو الوحدة."""
    try:
        t, u = int(total), int(used)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "العدد لازم أرقام"}
    if t < 1 or u < 0:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    left = t - u
    return {"ok": True, "remaining": max(left, 0), "over": left < 0,
            "verdict": (f"فاضل {left} حصة من {t}" if left >= 0
                        else f"اتخطى العدد بـ{-left} حصة — راجع الجدول")}


def absence_reason(absent: bool, reason: str = "") -> dict:
    """١٨٠٣: سبب الغياب الاختياري."""
    if not absent:
        return {"ok": True, "absent": False, "verdict": "حاضر"}
    r = _w(reason)
    if not r:
        return {"ok": False, "absent": True,
                "verdict": "الغياب مسجّل بلا سبب — لازم يتكتب (مرضي/أسري/سفر/اختياري)"}
    return {"ok": True, "absent": True, "reason": r, "verdict": f"غياب بسبب: {r}"}


def group_archive(sessions, current_group: str) -> dict:
    """١٨١٢: أرشيف المجموعات القديمة — مواعيدها ما تختلطش بالحالية."""
    rows = [r for r in (sessions or []) if isinstance(r, dict)]
    cg = _w(current_group)
    if not rows or not cg:
        return {"ok": False, "verdict": "محتاج الجلسات والمجموعة الحالية"}
    current = [r for r in rows if _w(r.get("group")) == cg]
    archived = [r for r in rows if _w(r.get("group")) != cg]
    return {"ok": True, "current": len(current), "archived": len(archived),
            "verdict": f"{len(current)} حصة للمجموعة الحالية و{len(archived)} مؤرشفة"}


def location_change(session: str, new_location: str, notified: bool) -> dict:
    """١٨١٥: تغير مكان الحصة وإبلاغ الطالب."""
    s, l = _w(session), _w(new_location)
    if not s or not l:
        return {"ok": False, "verdict": "محتاج الحصة والمكان الجديد"}
    if not notified:
        return {"ok": False, "blocked": True, "session": s, "location": l,
                "verdict": f"مكان {s} اتغيّر لـ{l} والطالب ما اتبلّغش — يتوقف الإعلان"}
    return {"ok": True, "session": s, "location": l,
            "verdict": f"{s} في {l} والطالب متبلّغ"}


def teacher_example_index(examples) -> dict:
    """١٨٢٣: فهرس أمثلة المدرس — الرجوع لمثال بعينه."""
    rows = [r for r in (examples or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش أمثلة مسجلة"}
    idx = {}
    for r in rows:
        key = _w(r.get("topic")) or "غير مصنف"
        idx.setdefault(key, []).append(_w(r.get("text")))
    return {"ok": True, "index": idx, "count": len(rows),
            "verdict": f"{len(rows)} مثال في {len(idx)} موضوع"}


def next_lesson_pages(announced, subject: str = "") -> dict:
    """١٨٢٥: الصفحات اللي المدرس أعلن إنه هيشرحها في الحصة الجاية."""
    ps = [str(p) for p in (announced or []) if str(p).strip()]
    s = _w(subject)
    if not ps:
        return {"ok": False, "verdict": "المدرس ما أعلنش صفحات للحصة الجاية"}
    return {"ok": True, "pages": ps, "subject": s,
            "verdict": f"صفحات الحصة الجاية: {'، '.join(ps)}" + (f" ({s})" if s else "")}


def margin_notes_index(notes) -> dict:
    """١٨٣٤: فهرس ملاحظات الهامش في الملزمة."""
    rows = [r for r in (notes or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": True, "index": {}, "verdict": "مفيش ملاحظات هامش"}
    idx = {}
    for r in rows:
        idx.setdefault(_w(r.get("page")) or "بلا صفحة", []).append(_w(r.get("text")))
    return {"ok": True, "index": idx, "verdict": f"{len(rows)} ملاحظة على {len(idx)} صفحة"}


def appendix_dependency(sheet: str, unit: str, stated: bool = False) -> dict:
    """١٨٣٦: تبعية ملحق الملزمة — تابع للوحدة الأولى ولا التانية؟"""
    s, u = _w(sheet), _w(unit)
    if not s or not u:
        return {"ok": False, "verdict": "محتاج الملحق والوحدة"}
    if not stated:
        return {"ok": False, "verdict": f"تبعية «{s}» لـ{u} غير معلنة — تتسأل مش تتخمّن"}
    return {"ok": True, "sheet": s, "unit": u, "verdict": f"«{s}» تابع لـ{u}"}


def example_purpose(example_a: str, example_b: str, purpose_a: str = "", purpose_b: str = "") -> dict:
    """١٨٥٥: أمثلة مختلفة للمفهوم نفسه — غرض كل مثال."""
    a, b = _w(example_a), _w(example_b)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج المثالين"}
    pa, pb = _w(purpose_a), _w(purpose_b)
    if a != b and (not pa or not pb):
        return {"ok": False, "verdict": "مثالين مختلفين بلا بيان غرض كل واحد — ما يتلغبطوش"}
    return {"ok": True, "purpose": {"المصدر": pa or "نفس الغرض", "المدرس": pb or "نفس الغرض"},
            "verdict": "غرض كل مثال واضح"}


def teacher_edit_log(edits) -> dict:
    """١٨٥٨: تعديلات المدرس على الشرح — النسخة الأخيرة هي المعتمدة."""
    rows = [r for r in (edits or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": True, "latest": None, "verdict": "مفيش تعديلات — النسخة الأصلية"}
    latest = rows[-1]
    return {"ok": True, "latest": _w(latest.get("text")), "count": len(rows),
            "verdict": f"آخر تعديل ({len(rows)}) هو المعتمد: {_w(latest.get('text'))}"}


def solved_steps_diff(book_steps, teacher_steps) -> dict:
    """١٨٦٠: اختلاف ترتيب خطوات الحل بين الكتاب والمدرس."""
    b = [_w(x) for x in (book_steps or []) if _w(x)]
    t = [_w(x) for x in (teacher_steps or []) if _w(x)]
    if not b or not t:
        return {"ok": False, "verdict": "محتاج خطوات الكتاب والمدرس"}
    same_set = set(b) == set(t)
    same_order = b == t
    return {"ok": True, "same_set": same_set, "same_order": same_order,
            "verdict": ("الحل نفسه بنفس الترتيب" if same_order else
                        ("نفس الخطوات بترتيب مختلف — الاتنين مقبولين" if same_set
                         else "خطوات مختلفة فعلًا — راجع أي حل معتمد"))}


def shared_topics(source_a, source_b) -> dict:
    """١٨٦٣: الموضوعات المشتركة بين مصدرين."""
    a = {_w(x) for x in (source_a or []) if _w(x)}
    b = {_w(x) for x in (source_b or []) if _w(x)}
    if not a or not b:
        return {"ok": False, "verdict": "محتاج المصدرين"}
    return {"ok": True, "shared": sorted(a & b), "only_a": sorted(a - b), "only_b": sorted(b - a),
            "verdict": f"{len(a & b)} موضوع مشترك"}


def reliance_log(items) -> dict:
    """١٨٦٧: المواضع اللي اعتمد فيها الطالب على الملزمة بس."""
    rows = [r for r in (items or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": True, "log": [], "verdict": "مفيش اعتماد مسجّل على الملزمة"}
    return {"ok": True, "log": rows, "count": len(rows),
            "verdict": f"{len(rows)} موضع اتذاكر من الملزمة بس — يرجع للكتاب"}


def name_dictionary(corrections) -> dict:
    """١٨٧٧: قاموس أسماء المدرسين في التفريغ."""
    rows = [r for r in (corrections or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": True, "dictionary": {}, "verdict": "مفيش تصحيحات أسماء"}
    d = {}
    for r in rows:
        wrong, right = _w(r.get("heard")), _w(r.get("correct"))
        if wrong and right:
            d[wrong] = right
    if not d:
        return {"ok": False, "verdict": "كل التصحيحات ناقصة (المسموع أو الصح)"}
    return {"ok": True, "dictionary": d, "verdict": f"{len(d)} اسم اتصحح في التفريغ"}


def speaker_naming(segments) -> dict:
    """١٨٧٩: تثبيت أسماء المتحدثين في التسجيل."""
    rows = [r for r in (segments or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش مقاطع"}
    labels = [_w(r.get("speaker")) for r in rows]
    unnamed = [i + 1 for i, l in enumerate(labels) if not l]
    flips = [i + 1 for i in range(1, len(labels))
             if labels[i] and labels[i - 1] and labels[i] != labels[i - 1]
             and _w(rows[i].get("same_person"))]
    return {"ok": not unnamed and not flips, "unnamed": unnamed, "flips": flips,
            "verdict": (f"{len(unnamed)} مقطع بلا متحدث و{len(flips)} تغيير اسم لنفس الشخص"
                        if unnamed or flips else "أسماء المتحدثين ثابتة")}


def audio_examples(transcript: str, markers=("مثال", "مثلاً", "زي")) -> dict:
    """١٨٨٣: استخراج أمثلة الشرح من التفريغ الصوتي."""
    t = _w(transcript)
    if not t:
        return {"ok": False, "verdict": "مفيش تفريغ"}
    parts = [p.strip() for p in re.split(r"[.؟!]", t) if p.strip()]
    found = [p for p in parts if any(m in p for m in markers)]
    return {"ok": bool(found), "examples": found,
            "verdict": (f"{len(found)} مثال مستخرج من الشرح" if found
                        else "مفيش أمثلة واضحة في التفريغ")}


def session_diff(first, second) -> dict:
    """١٨٨٨: الفروق بين حصتين — تكرار بزيادة توضيح."""
    a = [_w(x) for x in (first or []) if _w(x)]
    b = [_w(x) for x in (second or []) if _w(x)]
    if not a or not b:
        return {"ok": False, "verdict": "محتاج محتوى الحصتين"}
    added = [x for x in b if x not in a]
    return {"ok": True, "added": added, "repeated": len([x for x in b if x in a]),
            "verdict": (f"{len(added)} نقطة جديدة و{len([x for x in b if x in a])} مكررة بتوضيح"
                        if added else "الحصة التانية تكرار للحصة الأولى")}


def summary_lengths(content, words_available: int = 300) -> dict:
    """١٨٩٣: ملخص الحصة بأطوال مختلفة حسب الوقت المتاح."""
    c = _w(content)
    try:
        w = int(words_available)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الكلمات لازم رقم"}
    if not c or w < 10:
        return {"ok": False, "verdict": "محتاج المحتوى ووقتًا معقولًا"}
    return {"ok": True,
            "one_line": c[:80] + ("…" if len(c) > 80 else ""),
            "short": "٣ نقاط أساسية",
            "full": "كل النقاط بالأمثلة",
            "verdict": f"تلات أطوال لمحتوى {len(c.split())} كلمة"}


def task_scope(scope: str, evidence: str = "") -> dict:
    """١٩٠٢: فردي مقابل جماعي."""
    s = _w(scope)
    if s not in ("فردي", "جماعي"):
        return {"ok": False, "kinds": ["فردي", "جماعي"], "verdict": "نوع التكليف غير معروف"}
    e = _w(evidence)
    return {"ok": True, "scope": s, "evidence": e,
            "verdict": (f"تكليف {s}" + (f" — دليله: {e}" if e else " — بلا نص صريح، يتأكد"))}


def oral_homework(description: str, subject: str = "") -> dict:
    """١٩٠٩: واجب شفهي — تسميع أو شرح بلا ملف."""
    d = _w(description)
    if not d:
        return {"ok": False, "verdict": "محتاج وصف الواجب الشفهي"}
    s = _w(subject)
    return {"ok": True, "type": "شفهي", "description": d, "subject": s,
            "verdict": f"واجب شفهي مسجّل: {d}" + (f" ({s})" if s else "")}


def homework_place(where: str) -> dict:
    """١٩١٠: واجب الحصة مقابل واجب البيت."""
    w = _w(where)
    if w not in ("الحصة", "البيت"):
        return {"ok": False, "kinds": ["الحصة", "البيت"], "verdict": "مكان الواجب غير معروف"}
    return {"ok": True, "place": w,
            "verdict": (f"واجب {w} — " + ("يتحل مع المدرس" if w == "الحصة" else "يتسلّم قبل الحصة"))}


def homework_question(instructions: str, unclear_part: str) -> dict:
    """١٩٢٤: صياغة سؤال محدد للمدرس عن تعليمات غير واضحة."""
    i, u = _w(instructions), _w(unclear_part)
    if not i or not u:
        return {"ok": False, "verdict": "محتاج التعليمات والجزء غير الواضح"}
    msg = f"حضرتك، في واجب «{i}»: {u} مش واضح عندي — أعمل إيه بالتحديد؟"
    return {"ok": True, "message": msg, "verdict": "سؤال محدد جاهز للمدرس"}


def announced_grade_log(entries) -> dict:
    """١٩٢٦: الدرجات اللي أعلنها المدرس شفهيًا."""
    rows = [r for r in (entries or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": True, "log": [], "verdict": "مفيش درجات معلنة"}
    missing = [i + 1 for i, r in enumerate(rows) if not _w(r.get("grade"))]
    return {"ok": not missing, "log": rows, "missing": missing,
            "verdict": (f"{len(missing)} إعلان بلا درجة مسجلة" if missing
                        else f"{len(rows)} درجة معلنة مسجلة")}


def duplicate_homework(first, second) -> dict:
    """١٩٢٩: نفس السؤال مكلف بيه مدرسين مختلفين."""
    a = {_w(x) for x in (first or []) if _w(x)}
    b = {_w(x) for x in (second or []) if _w(x)}
    if not a or not b:
        return {"ok": False, "verdict": "محتاج تكليفي المدرسين"}
    dup = sorted(a & b)
    return {"ok": not dup, "duplicate": dup,
            "verdict": (f"{len(dup)} سؤال مكرر بين مدرسين — يتقال للطالب" if dup
                        else "مفيش تكرار بين التكليفين")}


def pdf_homework(pdf_pages: int, required_pages) -> dict:
    """١٩٣٣: واجب جوه PDF كبير — تحديد الصفحات المطلوبة."""
    try:
        total = int(pdf_pages)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الصفحات لازم رقم"}
    rp = []
    for p in (required_pages or []):
        try:
            rp.append(int(p))
        except (TypeError, ValueError):
            return {"ok": False, "verdict": "أرقام الصفحات لازم أرقام"}
    if total < 1:
        return {"ok": False, "verdict": "عدد الصفحات لازم موجب"}
    if not rp:
        return {"ok": False, "verdict": "مفيش صفحات مطلوبة — يتسأل المدرس"}
    bad = [p for p in rp if not 1 <= p <= total]
    if bad:
        return {"ok": False, "verdict": f"صفحات بره الملف: {bad}"}
    return {"ok": True, "pages": rp, "of": total,
            "verdict": f"المطلوب صفحة {'، '.join(map(str, rp))} من {total}"}


def marked_questions(questions, marked) -> dict:
    """١٩٣٤: ورقة فيها أسئلة كثيرة ومحدد بعضها بعلامة."""
    qs = [str(q) for q in (questions or []) if str(q).strip()]
    mk = {str(m) for m in (marked or []) if str(m).strip()}
    if not qs:
        return {"ok": False, "verdict": "مفيش أسئلة"}
    if not mk:
        return {"ok": False, "verdict": "في ورقة بعلامات ومفيش سؤال محدد — يتأكد من المدرس"}
    return {"ok": True, "required": [q for q in qs if q in mk],
            "optional": [q for q in qs if q not in mk],
            "verdict": f"{len(mk)} سؤال محدد من {len(qs)}"}


def missing_homework_file(mentioned: bool, file_present: bool) -> dict:
    """١٩٣٥: واجب اتقال عليه ومفيش ملف."""
    if not mentioned:
        return {"ok": True, "verdict": "مفيش واجب معلن"}
    if file_present:
        return {"ok": True, "verdict": "الواجب وملفه موجودين"}
    return {"ok": False, "blocked": True,
            "verdict": "المدرس قال على واجب والملف ما وصلش — يتسجّل كمعلّق ويتسأل"}


def open_inquiries(inquiries) -> dict:
    """١٩٤٠: استفسارات الطالب المفتوحة عند المدرس."""
    rows = [r for r in (inquiries or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": True, "open": [], "verdict": "مفيش استفسارات"}
    open_ones = [r for r in rows if not r.get("answered")]
    return {"ok": True, "open": open_ones, "count": len(open_ones),
            "verdict": (f"{len(open_ones)} استفسار لسه مفتوح" if open_ones
                        else "كل الاستفسارات اتجاوبت")}

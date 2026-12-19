"""الملفات والصحة والأوفلاين (chatgpt batch 03 medium): فحص جودة PDF، اتجاه الصفحات، تقسيم
الصور الطويلة، دمج الصفحات، مقارنة نسختين، فهرس الملفات، كشف المكرر، معرض الصور الدراسية،
مؤشر الإرهاق، مفكرة الحالة المزاجية، منظم النوم، كاشف الحمل الزائد، العودة للدراسة، دليل طلب
المساعدة، وضع الأوفلاين، حزمة الطوارئ، واجهة الهاتف الضعيف، الرفع المتقطع، رسائل نصية بديلة،
وقارئ إعلانات المدرسة.

بنود: ٢٧١، ٢٧٢، ٢٧٤، ٢٧٥، ٢٧٦، ٢٧٨، ٢٧٩، ٢٨٠، ٢٨١، ٢٨٢، ٢٨٥، ٢٨٧، ٢٨٨، ٢٨٩،
٢٩١، ٢٩٢، ٢٩٤، ٢٩٥، ٢٩٦، ٢٩٩.
"""
from __future__ import annotations

import re


def _w(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def _int(value, label: str, minimum: int = 0) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} لازم رقم")
    if n < minimum:
        raise ValueError(f"{label} لازم {minimum} على الأقل")
    return n


def pdf_quality(pages) -> dict:
    """٢٧١: فاحص جودة PDF — الصفحة الرديئة أو الفاضية تتقال قبل المذاكرة."""
    rows = []
    for p in pages or []:
        if not isinstance(p, dict):
            continue
        try:
            number = _int(p.get("page"), "رقم الصفحة", 1)
        except ValueError as e:
            return {"ok": False, "verdict": str(e)}
        rows.append({"page": number, "blank": bool(p.get("blank")),
                     "blurry": bool(p.get("blurry")), "rotated": bool(p.get("rotated"))})
    if not rows:
        return {"ok": False, "verdict": "محتاج تقرير صفحات الملف"}
    bad = [r["page"] for r in rows if r["blank"] or r["blurry"] or r["rotated"]]
    return {"ok": True, "pages": len(rows), "bad_pages": bad,
            "verdict": (f"{len(bad)} صفحة محتاجة إعادة تصوير: {bad}" if bad
                        else "كل الصفحات واضحة")}


def page_orientation(pages) -> dict:
    """٢٧٢: إصلاح اتجاه الصفحات — الصفحة المقلوبة تتعدل قبل الاستخدام."""
    rotated = []
    for p in pages or []:
        if isinstance(p, dict):
            if p.get("rotated"):
                rotated.append(p.get("page"))
        elif isinstance(p, int):
            continue
    if not rotated:
        return {"ok": True, "rotated": [], "verdict": "مفيش صفحة مقلوبة"}
    return {"ok": True, "rotated": rotated, "fix": "تدوير ٩٠ درجة",
            "verdict": f"{len(rotated)} صفحة محتاجة تدوير: {rotated}"}


def split_long_image(height_px, max_height_px: int = 3000) -> dict:
    """٢٧٤: تقسيم الصور الطويلة لصور قابلة للقراءة."""
    try:
        h = _int(height_px, "طول الصورة", 1)
        m = _int(max_height_px, "أقصى طول", 500)
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    if h <= m:
        return {"ok": True, "parts": 1, "verdict": "الصورة مش محتاجة تقسيم"}
    parts = -(-h // m)
    return {"ok": True, "parts": parts, "each_px": m,
            "verdict": f"تتقسم {parts} أجزاء بطول {m} بكسل"}


def merge_pages(order, expected_count: int = 0) -> dict:
    """٢٧٥: دمج صفحات الكراسة بالترتيب وكشف الناقص."""
    nums = []
    for o in order or []:
        try:
            nums.append(_int(o, "رقم الصفحة", 1))
        except ValueError as e:
            return {"ok": False, "verdict": str(e)}
    if not nums:
        return {"ok": False, "verdict": "محتاج أرقام الصفحات"}
    try:
        total = _int(expected_count, "عدد الصفحات المتوقع") if expected_count else max(nums)
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    missing = [n for n in range(1, total + 1) if n not in nums]
    return {"ok": True, "merged": sorted(nums), "missing": missing,
            "verdict": (f"ناقص صفحات: {missing}" if missing
                        else f"{len(nums)} صفحة مكتملة بالترتيب")}


def compare_versions(first: str, second: str) -> dict:
    """٢٧٦: مقارنة نسختين — اللي اتغير بين مذكرة وأخرى."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج النسختين"}
    aw, bw = a.split(), b.split()
    added = [w for w in bw if w not in aw]
    removed = [w for w in aw if w not in bw]
    return {"ok": True, "added": added[:15], "removed": removed[:15],
            "same": not added and not removed,
            "verdict": ("النسختين متطابقتين" if not added and not removed
                        else f"زاد {len(added)} كلمة ونقص {len(removed)}")}


def file_index(files) -> dict:
    """٢٧٨: فهرس الملفات الشخصي — كل ملف بمادته وتاريخه."""
    rows = []
    for f in files or []:
        if not isinstance(f, dict):
            continue
        name = _w(f.get("name"))
        subject = _w(f.get("subject"))
        if not name:
            continue
        if not subject:
            return {"ok": False, "verdict": f"الملف {name} بلا مادة — مش هيتفهرس"}
        rows.append({"name": name, "subject": subject, "date": _w(f.get("date"))})
    if not rows:
        return {"ok": False, "verdict": "محتاج ملفات بموادها"}
    by_subject = {}
    for r in rows:
        by_subject[r["subject"]] = by_subject.get(r["subject"], 0) + 1
    return {"ok": True, "files": rows, "by_subject": by_subject,
            "verdict": f"{len(rows)} ملف في {len(by_subject)} مادة"}


def duplicate_files(files) -> dict:
    """٢٧٩: كشف الملفات المكررة بالاسم والحجم."""
    seen, dups = {}, []
    for f in files or []:
        if not isinstance(f, dict):
            continue
        name = _w(f.get("name"))
        try:
            size = int(f.get("size") or 0)
        except (TypeError, ValueError):
            return {"ok": False, "verdict": "حجم الملف لازم رقم"}
        if not name:
            continue
        key = (name.lower(), size)
        if key in seen:
            dups.append({"kept": seen[key], "duplicate": name, "size": size})
        else:
            seen[key] = name
    return {"ok": True, "unique": list(seen.values()), "duplicates": dups,
            "verdict": f"{len(dups)} ملف مكرر"}


def study_gallery(images) -> dict:
    """٢٨٠: معرض الصور الدراسية — تجميع الصور بالمادة والدرس."""
    groups = {}
    for i in images or []:
        if not isinstance(i, dict):
            continue
        subject = _w(i.get("subject"))
        lesson = _w(i.get("lesson"))
        if subject and lesson:
            groups.setdefault(subject, []).append(lesson)
    if not groups:
        return {"ok": False, "verdict": "محتاج صور بمادة ودرس"}
    return {"ok": True, "gallery": groups,
            "verdict": f"{len(groups)} مادة فيهم {sum(len(v) for v in groups.values())} صورة"}


def fatigue_index(signs) -> dict:
    """٢٨١: مؤشر الإرهاق الدراسي — علامات واضحة، والنتيجة العالية معناها راحة."""
    ss = _list(signs)
    if not ss:
        return {"ok": False, "verdict": "محتاج علامات الإرهاق"}
    score = min(100, 25 * len(ss))
    return {"ok": True, "signs": ss, "score": score,
            "advice": ("راحة كاملة النهاردة" if score >= 75 else
                       "تخفيف الجلسات" if score >= 50 else "استمرار مع فواصل"),
            "verdict": f"مؤشر {score} — {('راحة' if score >= 75 else 'تخفيف' if score >= 50 else 'استمرار')}"}


def mood_log(entries) -> dict:
    """٢٨٢: مفكرة الحالة المزاجية — اتجاه بلا تشخيص ولا حكم."""
    rows = []
    for e in entries or []:
        if not isinstance(e, dict):
            continue
        date = _w(e.get("date"))
        mood = _w(e.get("mood"))
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            return {"ok": False, "verdict": "كل مدخل محتاج تاريخ YYYY-MM-DD"}
        if mood not in ("مرتاح", "متوسط", "متضايق"):
            return {"ok": False, "verdict": "الحالة لازم: مرتاح أو متوسط أو متضايق"}
        rows.append({"date": date, "mood": mood})
    if not rows:
        return {"ok": False, "verdict": "مفيش مدخلات"}
    rows.sort(key=lambda r: r["date"])
    return {"ok": True, "entries": rows, "last": rows[-1]["mood"],
            "rule": "المفكرة للملاحظة مش للتشخيص",
            "verdict": f"{len(rows)} يوم مسجل، آخرهم {rows[-1]['mood']}"}


def sleep_plan_for_study(exam_time: str, wake_before_min: int = 120,
                         min_sleep_hours: float = 7.0) -> dict:
    """٢٨٥: منظم النوم الدراسي — النوم قبل الامتحان بساعات كافية."""
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", _w(exam_time))
    if not m:
        return {"ok": False, "verdict": "وقت الامتحان لازم HH:MM"}
    hh, mm = int(m.group(1)), int(m.group(2))
    if not (0 <= hh < 24 and 0 <= mm < 60):
        return {"ok": False, "verdict": "وقت الامتحان غير صالح"}
    try:
        before = _int(wake_before_min, "مدة الاستيقاظ قبل الامتحان")
        need = float(min_sleep_hours)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "المدد لازم أرقام"}
    wake_total = hh * 60 + mm - before
    bed_total = wake_total - int(need * 60)
    bed_total %= 24 * 60
    return {"ok": True, "wake": f"{wake_total // 60 % 24:02d}:{wake_total % 60:02d}",
            "bed": f"{bed_total // 60:02d}:{bed_total % 60:02d}",
            "sleep_hours": need,
            "verdict": f"نوم {need} ساعة: نام {bed_total // 60:02d}:{bed_total % 60:02d} وصحى {wake_total // 60 % 24:02d}:{wake_total % 60:02d}"}


def overload_detector(tasks, available_hours: float) -> dict:
    """٢٨٧: كاشف الحمل الزائد — المطلوب أكبر من الوقت المتاح."""
    rows = []
    for t in tasks or []:
        if not isinstance(t, dict):
            continue
        name = _w(t.get("name"))
        try:
            mins = _int(t.get("minutes"), "مدة المهمة", 1)
        except ValueError as e:
            return {"ok": False, "verdict": str(e)}
        if name:
            rows.append({"task": name, "minutes": mins})
    if not rows:
        return {"ok": False, "verdict": "محتاج مهام بمددها"}
    try:
        avail = float(available_hours)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الوقت المتاح لازم رقم"}
    needed = sum(r["minutes"] for r in rows)
    cap = avail * 60
    return {"ok": True, "needed": needed, "available": cap,
            "overloaded": needed > cap, "excess": max(0, needed - cap),
            "verdict": (f"حمل زائد بـ{int(max(0, needed - cap))} دقيقة — لازم تأجيل"
                        if needed > cap else "الحمل في حدود الوقت")}


def return_to_study(days_off: int, last_topic: str = "") -> dict:
    """٢٨٨: العودة للدراسة بعد انقطاع — خطوة صغيرة مش تعويض كامل."""
    try:
        d = _int(days_off, "أيام الانقطاع")
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    topic = _w(last_topic) or "أسهل درس"
    plan = ["١٠ دقايق مراجعة", f"إعادة {topic}", "جلسة قصيرة ٢٥ دقيقة"]
    if d >= 14:
        plan = ["مراجعة سريعة للقاعدة الأساسية", f"إعادة {topic} من أوله",
                "جلسة ٢٥ دقيقة + فاصل"]
    return {"ok": True, "days_off": d, "plan": plan,
            "rule": "العودة تدريجية — مفيش تعويض كامل في يوم",
            "verdict": f"خطة عودة بعد {d} يوم في {len(plan)} خطوات"}


def help_request(problem: str, tried=None) -> dict:
    """٢٨٩: دليل طلب المساعدة — مين تسأل وإزاي تصيغ السؤال."""
    p = _w(problem)
    if not p:
        return {"ok": False, "verdict": "محتاج وصف المشكلة"}
    tr = _list(tried)
    who = ("المدرس" if "منهج" in p or "شرح" in p else
           "الأهل" if "ضغط" in p or "قلق" in p else "الزميل أو المجموعة")
    return {"ok": True, "problem": p, "ask": who, "tried": tr,
            "draft": f"عندي مشكلة في {p}" + (f" وجربت {tr[0]}" if tr else "") + "، ممكن تساعدني؟",
            "verdict": f"تطلب مساعدة من {who}"}


def offline_mode(available: bool) -> dict:
    """٢٩١: وضع الأوفلاين — إيه اللي شغال بلا نت بالظبط."""
    if available:
        return {"ok": True, "on": True,
                "works": ["الأسئلة المحفوظة", "الملخصات", "دفتر الأخطاء", "التسميع بنص محفوظ"],
                "verdict": "الأوفلاين شغال على المحفوظ محليًا"}
    return {"ok": True, "on": False,
            "verdict": "مفيش حزمة محفوظة — نزّل قبل الانقطاع"}


def emergency_pack(items) -> dict:
    """٢٩٢: حزمة الطوارئ الدراسية — الحد الأدنى اللي يشتغل بلا نت."""
    must = ["ملخص درس", "أسئلة قصيرة", "دفتر أخطاء", "خطة يوم"]
    extra = _list(items)
    return {"ok": True, "pack": must + [e for e in extra if e not in must],
            "verdict": f"حزمة طوارئ من {len(must)} عنصر أساسي" + (f" و{len(extra)} إضافي" if extra else "")}


def weak_phone_ui(width_px: int) -> dict:
    """٢٩٤: واجهة الهاتف الضعيف — العناصر الجانبية تتخفي على الشاشة الصغيرة."""
    try:
        w = _int(width_px, "عرض الشاشة", 200)
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    compact = w < 480
    return {"ok": True, "compact": compact,
            "hide": ["الشريط الجانبي", "الإحصاءات التفصيلية"] if compact else [],
            "verdict": ("وضع مضغوط: نخفي الجانبي" if compact else "واجهة كاملة")}


def resumable_upload(file_size_mb: float, chunk_mb: float = 1.0) -> dict:
    """٢٩٥: الرفع المتقطع — أجزاء صغيرة وتكملة من آخر جزء ناجح."""
    try:
        total = float(file_size_mb)
        chunk = float(chunk_mb)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأحجام لازم أرقام"}
    if total <= 0 or chunk <= 0:
        return {"ok": False, "verdict": "الأحجام لازم موجبة"}
    parts = -(-int(total * 100) // int(chunk * 100))
    return {"ok": True, "parts": max(1, parts), "chunk_mb": chunk,
            "resume_from": "آخر جزء ناجح",
            "verdict": f"{max(1, parts)} جزء، ويكمل من آخر جزء ناجح"}


def sms_fallback(text: str, limit: int = 160) -> dict:
    """٢٩٦: رسائل نصية بديلة — نص قصير يعدّي على شبكة ضعيفة."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج النص"}
    try:
        lim = _int(limit, "حد الحروف", 20)
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    if len(t) <= lim:
        return {"ok": True, "text": t, "trimmed": False, "verdict": "النص في حد الرسالة"}
    cut = t[:lim - 1].rsplit(" ", 1)[0]
    return {"ok": True, "text": cut + "…", "trimmed": True,
            "verdict": f"اتقصّر من {len(t)} لـ{len(cut) + 1} حرف"}


def announcements_reader(items) -> dict:
    """٢٩٩: قارئ إعلانات المدرسة — المهم والموعد واللي يخص الطالب."""
    rows = []
    for i in items or []:
        if not isinstance(i, dict):
            continue
        text = _w(i.get("text"))
        if not text:
            continue
        date = _w(i.get("date"))
        if date and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            return {"ok": False, "verdict": "تاريخ الإعلان لازم YYYY-MM-DD"}
        urgent = any(k in text for k in ("غدًا", "اليوم", "مطلوب", "تسليم"))
        rows.append({"text": text, "date": date, "urgent": urgent})
    if not rows:
        return {"ok": False, "verdict": "مفيش إعلانات"}
    urgent = [r["text"] for r in rows if r["urgent"]]
    return {"ok": True, "announcements": rows, "urgent": urgent,
            "verdict": (f"{len(urgent)} إعلان عاجل من {len(rows)}" if urgent
                        else f"{len(rows)} إعلان عادي")}

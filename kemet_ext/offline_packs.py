"""حزم الأوفلاين والمزامنة: اختيار مادة واحدة، سقف الحجم، باب واحد، معاينة الحجم قبل
التنزيل، نموذج إجابة مختصر، أجزاء مرقمة، حزمة المراجعة السريعة، العدد بالضبط، حزمة
الأخطاء السابقة، التحديث الجزئي، رفع الإجابات على دفعات، التحديثات الطارئة، إيصال
استلام، ترتيب المزامنة، وتأجيل الثقيل للواي فاي.

كل الأحجام محسوبة بالبايت من نص الحزمة نفسه، مش تقديرية.

بنود دفعة ١٠ جيميناي (high): ١٠٦٢–١٠٩٩.
"""
from __future__ import annotations

import hashlib
import re

HEAVY_KB = 200.0
PROGRESS_KINDS = ("progress", "answers", "grades")


def _size_kb(items) -> float:
    total = 0
    for it in items or []:
        text = it.get("text", "") if isinstance(it, dict) else str(it)
        answer = it.get("answer", "") if isinstance(it, dict) else ""
        total += len(str(text).encode("utf-8")) + len(str(answer).encode("utf-8"))
    return round(total / 1024.0, 2)


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def pack_for_subject(subject: str, questions, max_items: int = 40) -> dict:
    """حزمة مادة واحدة فقط (البند ١٠٦٢)."""
    subject = str(subject or "").strip()
    if not subject:
        return {"ok": False, "verdict": "لازم تحدد مادة واحدة"}
    rows = [q for q in (questions or []) if _norm(q.get("subject", "")) == _norm(subject)]
    others = [q for q in (questions or []) if _norm(q.get("subject", "")) != _norm(subject)]
    if not rows:
        return {"ok": False, "verdict": f"مفيش أسئلة محفوظة لمادة {subject}"}
    take = rows[:max(1, int(max_items))]
    return {"ok": True, "subject": subject, "items": take, "count": len(take),
            "size_kb": _size_kb(take), "excluded": len(others),
            "verdict": (f"حزمة {subject}: {len(take)} سؤال بحجم {_size_kb(take):g} ك.ب"
                        + (f" — استُثني {len(others)} سؤال من مواد تانية" if others else ""))}


def cap_size(items, cap_kb: float) -> dict:
    """تقسيم المحتوى لدفعات لا تتجاوز السقف المحدد (البند ١٠٦٣)."""
    cap_kb = float(cap_kb)
    if cap_kb <= 0:
        return {"ok": False, "verdict": "السقف لازم يكون أكبر من صفر"}
    batches, current, current_kb = [], [], 0.0
    for it in items or []:
        kb = _size_kb([it])
        if kb > cap_kb:
            return {"ok": False, "verdict": f"عنصر واحد أكبر من السقف ({kb:g} > {cap_kb:g} ك.ب)"}
        if current_kb + kb > cap_kb:
            batches.append({"items": current, "size_kb": round(current_kb, 2)})
            current, current_kb = [], 0.0
        current.append(it)
        current_kb += kb
    if current:
        batches.append({"items": current, "size_kb": round(current_kb, 2)})
    return {"ok": True, "batches": batches, "count": len(batches), "cap_kb": cap_kb,
            "verdict": f"{len(batches)} دفعة، كل واحدة تحت {cap_kb:g} ك.ب"}


def estimate_pack(items, bytes_per_question: int = 0) -> dict:
    """معاينة حجم الحزمة قبل التنزيل (البند ١٠٦٦)."""
    rows = list(items or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش عناصر في الحزمة"}
    if bytes_per_question > 0:
        size_kb = round(len(rows) * bytes_per_question / 1024.0, 2)
    else:
        size_kb = _size_kb(rows)
    return {"ok": True, "count": len(rows), "size_kb": size_kb,
            "preview_only": True,
            "verdict": f"الحزمة {len(rows)} عنصر وحجمها التقريبي {size_kb:g} ك.ب — محتاج تأكيد قبل التنزيل"}


def confirm_download(preview: dict, accepted: bool, cap_kb: float | None = None) -> dict:
    """تأكيد التنزيل أو تقليص النطاق بعد المعاينة (البند ١٠٦٦)."""
    if not preview or not preview.get("ok"):
        return {"ok": False, "verdict": "مفيش معاينة معتمدة — ممنوع التنزيل من غيرها"}
    if not accepted:
        return {"ok": True, "started": False,
                "verdict": "اتلغى التنزيل — قلّل النطاق واطلب معاينة جديدة"}
    if cap_kb is not None and preview["size_kb"] > float(cap_kb):
        return {"ok": False, "started": False,
                "verdict": f"الحجم {preview['size_kb']:g} ك.ب أكبر من السقف {float(cap_kb):g} ك.ب"}
    return {"ok": True, "started": True,
            "verdict": f"التنزيل بدأ: {preview['count']} عنصر / {preview['size_kb']:g} ك.ب"}


def pack_for_chapter(chapter: str, branch: str, bank) -> dict:
    """حزمة باب واحد لفرع أزهري محدد (البند ١٠٦٤)."""
    chapter, branch = str(chapter or "").strip(), str(branch or "").strip()
    if not chapter:
        return {"ok": False, "verdict": "لازم تحدد الباب"}
    rows = [q for q in (bank or [])
            if _norm(q.get("chapter", "")) == _norm(chapter)
            and (not branch or _norm(q.get("branch", "")) == _norm(branch))]
    if not rows:
        return {"ok": False, "verdict": f"مفيش أسئلة للباب {chapter}" + (f" في {branch}" if branch else "")}
    compact = [{"text": q.get("text", ""), "n": q.get("n")} for q in rows]
    return {"ok": True, "chapter": chapter, "branch": branch, "items": compact,
            "count": len(compact), "size_kb": _size_kb(compact),
            "verdict": f"حزمة الباب {chapter}: {len(compact)} سؤال بصيغة مختصرة"}


def with_answers(items) -> dict:
    """تضمين الحل النموذجي المختصر أسفل كل سؤال (البند ١٠٦٩)."""
    rows, missing = [], []
    for it in items or []:
        answer = str(it.get("answer") or "").strip()
        row = {"text": it.get("text", ""), "answer": answer}
        rows.append(row)
        if not answer:
            missing.append(it.get("n", it.get("text", "")))
    if not rows:
        return {"ok": False, "verdict": "مفيش أسئلة"}
    return {"ok": not missing, "items": rows, "missing_answers": missing,
            "size_kb": _size_kb(rows),
            "verdict": ("كل سؤال معاه حل نموذجي مختصر" if not missing
                        else f"{len(missing)} سؤال من غير حل نموذجي")}


def split_parts(items, parts: int) -> dict:
    """تقسيم الحزمة لأجزاء مرقمة متساوية (البند ١٠٧١)."""
    rows = list(items or [])
    parts = int(parts)
    if not rows:
        return {"ok": False, "verdict": "مفيش محتوى يتقسم"}
    if parts < 2:
        return {"ok": False, "verdict": "التقسيم محتاج جزئين على الأقل"}
    if parts > len(rows):
        return {"ok": False, "verdict": "عدد الأجزاء أكبر من عدد العناصر"}
    out, start = [], 0
    base, extra = divmod(len(rows), parts)
    for i in range(parts):
        take = base + (1 if i < extra else 0)
        chunk = rows[start:start + take]
        out.append({"part": i + 1, "of": parts, "items": chunk, "size_kb": _size_kb(chunk)})
        start += take
    return {"ok": True, "parts": out,
            "verdict": f"{parts} أجزاء مرقمة — استكمل الناقص بس لو النت قطع"}


def quick_review_pack(items, limit: int = 10) -> dict:
    """حزمة المراجعة السريعة: أهم الأسئلة في رسالة خفيفة (البند ١٠٧٥)."""
    rows = [q for q in (items or []) if str(q.get("text") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش أسئلة للمراجعة السريعة"}
    ranked = sorted(rows, key=lambda q: (-float(q.get("marks", 1)), str(q.get("n", ""))))
    take = ranked[:max(1, int(limit))]
    return {"ok": True, "items": take, "count": len(take), "size_kb": _size_kb(take),
            "verdict": f"حزمة مراجعة سريعة: {len(take)} سؤال محوري في رسالة واحدة"}


def exact_count(items, wanted: int) -> dict:
    """العدد المطلوب بالضبط من الأسئلة (البند ١٠٧٨)."""
    wanted = int(wanted)
    rows = list(items or [])
    if wanted <= 0:
        return {"ok": False, "verdict": "العدد لازم يكون أكبر من صفر"}
    if len(rows) < wanted:
        return {"ok": False, "count": len(rows),
                "verdict": f"البنك فيه {len(rows)} سؤال بس — مش {wanted}"}
    take = rows[:wanted]
    return {"ok": True, "items": take, "count": len(take),
            "verdict": f"الحزمة فيها {wanted} سؤال بالضبط"}


def mistakes_pack(history, subject: str = "", limit: int = 40) -> dict:
    """حزمة أخطاء الطالب السابقة فقط (البند ١٠٨٢)."""
    rows = []
    for h in history or []:
        if not h.get("wrong"):
            continue
        if subject and _norm(h.get("subject", "")) != _norm(subject):
            continue
        rows.append(h)
    if not rows:
        return {"ok": False, "verdict": "مفيش أخطاء سابقة في النطاق المطلوب"}
    take = rows[:max(1, int(limit))]
    return {"ok": True, "items": take, "count": len(take), "size_kb": _size_kb(take),
            "verdict": f"حزمة الأخطاء: {len(take)} سؤال" + (f" في {subject}" if subject else "")}


def _fingerprint(item) -> str:
    body = str(item.get("text", "")) + "|" + str(item.get("answer", ""))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()[:12]


def incremental_update(old_pack, new_items) -> dict:
    """تحديث الحزمة بالجديد والمعدّل فقط (البند ١٠٨٦)."""
    old = {_fingerprint(i): i for i in (old_pack or [])}
    if not old:
        return {"ok": False, "verdict": "مفيش حزمة قديمة — ده تنزيل كامل مش تحديث"}
    fresh = []
    for it in new_items or []:
        if _fingerprint(it) not in old:
            fresh.append(it)
    if not fresh:
        return {"ok": True, "items": [], "count": 0,
                "verdict": "مفيش جديد — مش محتاج تنزيل حاجة"}
    return {"ok": True, "items": fresh, "count": len(fresh), "size_kb": _size_kb(fresh),
            "verdict": f"{len(fresh)} عنصر جديد أو معدّل بس، مش الحزمة كلها"}


def upload_batches(answers, batch_size: int = 5) -> dict:
    """رفع إجابات الأوفلاين على دفعات صغيرة بتأكيد قبل التالية (البند ١٠٩٢)."""
    rows = list(answers or [])
    batch_size = int(batch_size)
    if not rows:
        return {"ok": False, "verdict": "مفيش إجابات محفوظة للرفع"}
    if batch_size <= 0:
        return {"ok": False, "verdict": "حجم الدفعة لازم يكون أكبر من صفر"}
    batches = [{"batch": i // batch_size + 1, "items": rows[i:i + batch_size]}
               for i in range(0, len(rows), batch_size)]
    return {"ok": True, "batches": batches, "count": len(batches),
            "rule": "ما ترفعش الدفعة التانية قبل تأكيد استلام الأولى",
            "verdict": f"{len(rows)} إجابة في {len(batches)} دفعة"}


def urgent_updates(changes, recent_lessons, limit: int = 5) -> dict:
    """التحديثات الطارئة المرتبطة بدروس الطالب الأخيرة (البند ١٠٩٣)."""
    lessons = {_norm(l) for l in (recent_lessons or [])}
    if not lessons:
        return {"ok": False, "verdict": "مفيش دروس حديثة — مفيش أساس لفلترة التحديثات"}
    rows = [c for c in (changes or []) if _norm(c.get("lesson", "")) in lessons]
    if not rows:
        return {"ok": True, "items": [], "count": 0,
                "verdict": "مفيش تحديث طارئ يخص دروسك الأخيرة"}
    rows.sort(key=lambda c: (not c.get("urgent", False), str(c.get("lesson", ""))))
    take = rows[:max(1, int(limit))]
    return {"ok": True, "items": take, "count": len(take),
            "verdict": f"{len(take)} تحديث يخص دروسك الأخيرة"}


def receipts(saved) -> dict:
    """إيصال استلام برقم مرجعي لكل عنصر مرفوع (البند ١٠٩٤)."""
    rows = list(saved or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش عناصر مرفوعة"}
    out = []
    for it in rows:
        ref = hashlib.sha256(
            (str(it.get("id", "")) + str(it.get("answer", ""))).encode("utf-8")).hexdigest()[:8]
        out.append({"id": it.get("id"), "ref": ref})
    return {"ok": True, "receipts": out, "count": len(out),
            "rule": "راجع القائمة المرجعية كاملة قبل مسح المسودة المحلية",
            "verdict": f"{len(out)} إيصال استلام — المسودة تتفضل موجودة لحد التأكد"}


def verify_receipts(receipts_list, draft_ids) -> dict:
    """التأكد إن كل عنصر في المسودة ليه إيصال قبل مسحها (البند ١٠٩٤)."""
    got = {str(r.get("id")) for r in (receipts_list or [])}
    missing = [str(d) for d in (draft_ids or []) if str(d) not in got]
    return {"ok": not missing, "missing": missing,
            "verdict": ("كل عناصر المسودة ليها إيصال — ينفع تتمسح" if not missing
                        else "ما تمسحش المسودة — ناقص إيصال: " + "، ".join(missing))}


def sync_order(items) -> dict:
    """ترتيب المزامنة: التقدم والدرجات قبل المرفقات (البند ١٠٩٥)."""
    rows = list(items or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش عناصر للمزامنة"}
    first = [i for i in rows if str(i.get("kind", "")) in PROGRESS_KINDS]
    later = [i for i in rows if str(i.get("kind", "")) not in PROGRESS_KINDS]
    if not first:
        return {"ok": False, "verdict": "مفيش بيانات تقدم في القائمة — الترتيب مش متحقق"}
    return {"ok": True, "order": first + later, "progress_count": len(first),
            "verdict": f"بيانات التقدم ({len(first)}) بترفع الأول، وبعدها {len(later)} عنصر تاني"}


def defer_heavy(items, on_wifi: bool, cap_kb: float = HEAVY_KB) -> dict:
    """تأجيل العناصر الثقيلة لحد الواي فاي (البند ١٠٩٩)."""
    rows = list(items or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش عناصر"}
    heavy = [i for i in rows if _size_kb([i]) >= float(cap_kb)]
    light = [i for i in rows if _size_kb([i]) < float(cap_kb)]
    if on_wifi:
        return {"ok": True, "now": rows, "deferred": [], "deferred_kb": 0.0,
                "verdict": "على واي فاي — كل حاجة تتنزّل عادي"}
    return {"ok": True, "now": light, "deferred": heavy,
            "deferred_kb": _size_kb(heavy),
            "verdict": (f"على بيانات الهاتف: {len(heavy)} عنصر ثقيل ({_size_kb(heavy):g} ك.ب) "
                        f"مستني واي فاي أو موافقتك" if heavy else
                        "مفيش عناصر ثقيلة — كله ينفع على بيانات الهاتف")}

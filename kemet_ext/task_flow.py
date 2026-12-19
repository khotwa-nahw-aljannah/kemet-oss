"""تدفّق المهام والمحادثة (chatgpt batch 01 medium): مؤقت بومودورو، فهرس الامتحانات،
منع تكرار المهمة، اختيار هدف الإلغاء بلا لبس، استعادة المهام، تأكيد التنفيذ،
الالتزامات المستخرجة من الرسائل، وتسليم سياق المحادثة لمنصة تانية.

بنود: ١٠٢، ١٠٣، ١٠٧، ١٠٨، ١٠٩، ١١٠، ١١١، ١١٤.
"""
from __future__ import annotations

import re

STOP = ("في", "من", "على", "عن", "الى", "إلى", "مع", "و", "ثم", "بعد", "قبل")


def _w(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _norm(text) -> str:
    t = _w(text).lower()
    t = re.sub(r"[^\w\u0621-\u064A]+", " ", t)
    return " ".join(w for w in t.split() if w not in STOP)


def _tokens(text) -> set:
    return set(_norm(text).split())


def pomodoro_plan(work_min: int = 25, break_min: int = 5, rounds: int = 4,
                  long_break_min: int = 15) -> dict:
    """١٠٢: خطة فترات عمل وراحة — كل ٤ جولات راحة طويلة، ومفيش راحة سالبة."""
    try:
        work, br, n = int(work_min), int(break_min), int(rounds)
        longb = int(long_break_min)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "المدد لازم تكون أرقام"}
    if work < 1 or br < 0 or n < 1 or longb < 0:
        return {"ok": False, "verdict": "مدد غير صالحة"}
    blocks, total = [], 0
    for i in range(1, n + 1):
        blocks.append({"round": i, "work_min": work})
        total += work
        if i == n:
            break
        rest = longb if i % 4 == 0 else br
        blocks.append({"round": i, "break_min": rest})
        total += rest
    return {"ok": True, "blocks": blocks, "total_min": total,
            "verdict": f"{n} جولة عمل و{total} دقيقة بالإجمالي"}


def exam_index(exams, today: str) -> dict:
    """١٠٣: فهرس مواعيد الامتحانات بالترتيب وأيام الباقي، والاستعداد المتأخر بيتحسب."""
    if not exams:
        return {"ok": False, "verdict": "محتاج مواعيد الامتحانات"}
    t = _w(today)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", t):
        return {"ok": False, "verdict": "تاريخ النهاردة لازم YYYY-MM-DD"}
    from datetime import date
    y, m, d = (int(x) for x in t.split("-"))
    base = date(y, m, d)
    rows = []
    for e in exams:
        if isinstance(e, dict):
            subject = _w(e.get("subject"))
            when = _w(e.get("date"))
        else:
            subject, when = _w(e), ""
        if not subject or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", when):
            return {"ok": False, "verdict": "كل امتحان محتاج مادة وتاريخ YYYY-MM-DD"}
        yy, mm, dd = (int(x) for x in when.split("-"))
        days = (date(yy, mm, dd) - base).days
        rows.append({"subject": subject, "date": when, "days_left": days,
                     "late_start": 0 < days <= 7})
    rows.sort(key=lambda r: r["days_left"])
    late = [r["subject"] for r in rows if r["late_start"]]
    return {"ok": True, "exams": rows, "late_start": late,
            "verdict": (f"أقرب امتحان: {rows[0]['subject']} بعد {rows[0]['days_left']} يوم"
                        + (f"، ومحتاج بدء فوري: {'، '.join(late)}" if late else ""))}


def duplicate_of(title: str, existing) -> dict:
    """١٠٧: منع تكرار المهمة — تشابه العنوان ب٧٠٪ أو أكتر يبقى نفس المهمة."""
    t = _w(title)
    if not t:
        return {"ok": False, "verdict": "محتاج عنوان المهمة الجديدة"}
    want = _tokens(t)
    if not want:
        return {"ok": False, "verdict": "عنوان المهمة مفيهوش كلمات كفاية"}
    for item in existing or []:
        other = _w(item.get("title")) if isinstance(item, dict) else _w(item)
        got = _tokens(other)
        if not got:
            continue
        overlap = len(want & got) / min(len(want), len(got))
        if overlap >= 0.7:
            return {"ok": True, "duplicate": True, "existing": other,
                    "overlap": round(overlap, 2),
                    "verdict": f"المهمة موجودة بالفعل: {other}"}
    return {"ok": True, "duplicate": False, "verdict": "مفيش مهمة متكررة — تتحفظ عادي"}


def cancel_target(query: str, items) -> dict:
    """١٠٩: اختيار هدف الإلغاء — تطابق واحد بس، وأكتر من واحد بيسأل ومش بيلغي."""
    q = _w(query)
    if not q:
        return {"ok": False, "verdict": "محتاج وصف المهمة اللي هتلغيها"}
    want = _tokens(q)
    hits = []
    for item in items or []:
        other = _w(item.get("title")) if isinstance(item, dict) else _w(item)
        if want and want <= _tokens(other):
            hits.append(other)
    if not hits:
        return {"ok": False, "matched": [],
                "verdict": "مفيش مهمة مطابقة — مش هحذف حاجة على التخمين"}
    if len(hits) > 1:
        return {"ok": False, "matched": hits,
                "verdict": "أكتر من مهمة مطابقة — حدد واحدة قبل الإلغاء"}
    return {"ok": True, "matched": hits,
            "verdict": f"هتلغي: {hits[0]} (والباقي مايتلمسش)"}


def restore_snapshot(snapshot, current=None) -> dict:
    """١١٠: استعادة المهام بعد خطأ أو إعادة تشغيل — بلا مسح الأحدث."""
    if not snapshot:
        return {"ok": False, "verdict": "مفيش نسخة محفوظة أستعيد منها"}
    have = {_norm(c.get("title") if isinstance(c, dict) else c) for c in (current or [])}
    restored, kept = [], []
    for item in snapshot:
        title = _w(item.get("title")) if isinstance(item, dict) else _w(item)
        if not title:
            continue
        if _norm(title) in have:
            kept.append(title)
        else:
            restored.append(title)
    return {"ok": True, "restored": restored, "already_present": kept,
            "verdict": f"رجّعت {len(restored)} مهمة، و{len(kept)} كانت موجودة فمتلمستش"}


def execution_confirmed(requested: str, ok: bool, detail: str = "") -> dict:
    """١٠٨: تأكيد التنفيذ — ممنوع نقول «تم» لو النتيجة مش مؤكدة."""
    r = _w(requested)
    if not r:
        return {"ok": False, "verdict": "محتاج وصف الطلب اللي اتنفذ"}
    d = _w(detail)
    if ok:
        return {"ok": True, "state": "منفّذ", "requested": r,
                "verdict": f"تم: {r}" + (f" — {d}" if d else "")}
    return {"ok": True, "state": "مش مؤكد", "requested": r,
            "verdict": f"مش هقول تم: {r} لسه مش مؤكد" + (f" ({d})" if d else "")}


def commitments_from_messages(messages) -> dict:
    """١١١: الالتزامات من الرسائل — كل التزام لازم message_id كدليل، والتاريخ صريح."""
    if not messages:
        return {"ok": False, "verdict": "محتاج الرسائل"}
    found, vague = [], []
    for m in messages:
        if not isinstance(m, dict):
            continue
        text = _w(m.get("text"))
        mid = _w(m.get("message_id"))
        when = _w(m.get("date"))
        if not text:
            continue
        if not when:
            vague.append(text)
            continue
        if not mid:
            return {"ok": False, "verdict": "التزام بلا message_id — مش هيظهر في التقويم"}
        found.append({"text": text, "date": when, "message_id": mid})
    if not found and not vague:
        return {"ok": False, "verdict": "مفيش رسائل فيها التزام"}
    return {"ok": True, "commitments": found, "needs_date": vague,
            "verdict": (f"{len(found)} التزام بتاريخه"
                        + (f"، و{len(vague)} محتاج تحديد تاريخ" if vague else ""))}


def conversation_carryover(state) -> dict:
    """١١٤: تسليم سياق المحادثة — اللي كان بيعمله، وآخر خطوة، والمطلوب بعده."""
    if not isinstance(state, dict):
        return {"ok": False, "verdict": "محتاج حالة المحادثة"}
    doing = _w(state.get("doing"))
    last = _w(state.get("last_step"))
    if not doing:
        return {"ok": False, "verdict": "محتاج الطالب كان بيعمل إيه"}
    nxt = _w(state.get("next")) or "استكمال من آخر خطوة"
    return {"ok": True, "doing": doing, "last_step": last, "next": nxt,
            "summary": f"كان بيعمل: {doing}" + (f"، آخر خطوة: {last}" if last else "")
                       + f"، وبعده: {nxt}",
            "verdict": "السياق جاهز للانتقال لمنصة تانية بلا إعادة شرح"}

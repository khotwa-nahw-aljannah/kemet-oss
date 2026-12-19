"""سجل الأسئلة المعلّقة: كيميت مايخمّنش — بيسجّل وبيقول جملة واحدة.

المنطق: أي إشارة شك (رقم من غير مصدر، مفيش نص من المنهج اتطابق، حارس بيرفض
اليقين، أو الطالب قال «مش فاهم» مرتين على نفس الشرح) معناها إن الرد مش موثوق،
فسطر واحد صريح + صف في السجل، وبعدها الرد بيكمل من غير تخمين.
"""
from __future__ import annotations

import re

from sqlalchemy import text

LINE = "مش متأكد من دي، سجلتها."

UNSOURCED_NUMBER = "unsourced_number"
NO_CURRICULUM_TEXT = "no_curriculum_text"
GUARD_DOUBT = "guard_doubt"
REPEATED_CONFUSION = "repeated_confusion"

REASONS = (UNSOURCED_NUMBER, NO_CURRICULUM_TEXT, GUARD_DOUBT, REPEATED_CONFUSION)

DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

# كلمات بتقول إن السؤال منهج/دراسة — التعليق على أسئلة المنهج بس، مش على أي كلام.
CURRICULAR = (
    "المنهج", "الدرس", "الباب", "الفصل", "الفرق بين", "أعرب", "اعراب", "إعراب",
    "اشرح", "اشرحي", "علل", "اذكر", "عرّف", "تعريف", "مثال", "مسألة", "قاعدة",
    "حكم", "دليل", "آية", "حديث", "متن", "شرح", "تلخيص", "امتحان", "سؤال",
    "رياضيات", "نحو", "بلاغة", "فقه", "توحيد", "تفسير", "أحياء", "كيمياء", "فيزياء",
    "إنجليزي", "انجليزي", "تاريخ", "جغرافيا", "أدب", "نصوص", "مطالعة", "صرف",
)

CONFUSION_WORDS = ("مش فاهم", "مش فهمان", "مش واضح", "مفهمتش", "مش فاهمة", "مش استوعبت")


def _normalise(value: str) -> str:
    body = str(value or "").translate(DIGITS)
    body = re.sub(r"[\u064B-\u0652\u0670\u0640]", "", body)
    body = body.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    body = body.replace("ى", "ي").replace("ة", "ه")
    body = re.sub(r"[^\w\s]", " ", body)
    return re.sub(r"\s+", " ", body).strip()


def looks_curricular(question: str) -> bool:
    """السؤال من المنهج؟ (كلمة منهجية أو صيغة سؤال دراسي)."""
    body = _normalise(question)
    if not body:
        return False
    return any(_normalise(word) in body for word in CURRICULAR)


def confusion_repeats(question: str, history: list[str] | None) -> int:
    """كام مرة الطالب قال «مش فاهم» على نفس السؤال/الشرح قبل كده."""
    body = _normalise(question)
    if not body:
        return 0
    count = 0
    for item in history or []:
        if _normalise(item) == body:
            count += 1
    return count


def signals(*, question: str, history: list[str] | None = None,
            unsourced_numbers: int = 0, curriculum_hits: int = 0,
            doubt: bool = False, curricular: bool | None = None) -> dict:
    """إشارات الشك مجتمعة في قرار واحد: نعلّق ولا لأ، وليه."""
    reasons: list[str] = []
    if int(unsourced_numbers or 0) > 0:
        reasons.append(UNSOURCED_NUMBER)
    if doubt:
        reasons.append(GUARD_DOUBT)
    if confusion_repeats(question, history) >= 2:
        reasons.append(REPEATED_CONFUSION)
    is_curricular = looks_curricular(question) if curricular is None else bool(curricular)
    if is_curricular and int(curriculum_hits or 0) == 0:
        reasons.append(NO_CURRICULUM_TEXT)
    return {"park": bool(reasons), "reasons": reasons, "curricular": is_curricular}


async def record(session, owner_id, question: str, *, subject: str = "", grade: str = "",
                 attempts: str = "", model: str = "", reason: str = "",
                 status: str = "open") -> dict:
    """صف واحد في سجل الأسئلة المعلّقة. بيرجّع الصف اللي اتكتب."""
    row = await session.execute(text(
        "INSERT INTO public.kemet_pending_questions "
        "(owner_id, question, subject, grade, attempts, model, reason, status) "
        "VALUES (:owner, :question, :subject, :grade, :attempts, :model, :reason, :status) "
        "RETURNING id, created_at"), {
            "owner": str(owner_id) if owner_id else None,
            "question": str(question or "").strip()[:2000],
            "subject": str(subject or "")[:120],
            "grade": str(grade or "")[:60],
            "attempts": str(attempts or "")[:200],
            "model": str(model or "")[:120],
            "reason": str(reason or "")[:200],
            "status": status,
        })
    saved = row.first()
    await session.commit()
    return {"id": saved[0], "created_at": saved[1], "question": str(question or "").strip(),
            "status": status, "reason": str(reason or "")}


async def open_rows(session, owner_id=None, limit: int = 50) -> list[dict]:
    """آخر الأسئلة اللي لسه معلّقة (الحالة open)."""
    clause = "WHERE status = 'open'"
    params: dict = {"limit": max(1, min(int(limit or 50), 200))}
    if owner_id:
        clause += " AND owner_id = :owner"
        params["owner"] = str(owner_id)
    rows = await session.execute(text(
        "SELECT id, question, subject, grade, attempts, model, reason, status, created_at "
        "FROM public.kemet_pending_questions " + clause +
        " ORDER BY created_at DESC LIMIT :limit"), params)
    return [{"id": r[0], "question": r[1], "subject": r[2], "grade": r[3],
             "attempts": r[4], "model": r[5], "reason": r[6], "status": r[7],
             "created_at": r[8]} for r in rows]


async def rate(session, owner_id=None) -> dict:
    """نسبة المعلّق من كل ١٠٠ رسالة اتردت عليها فعلًا."""
    params: dict = {}
    parked_sql = "SELECT count(*) FROM public.kemet_pending_questions"
    answered_sql = "SELECT count(*) FROM public.kemet_turns WHERE status = 'answered'"
    if owner_id:
        parked_sql += " WHERE owner_id = :owner"
        answered_sql += " AND owner_id = :owner"
        params["owner"] = str(owner_id)
    parked = (await session.execute(text(parked_sql), params)).scalar() or 0
    try:
        answered = (await session.execute(text(answered_sql), params)).scalar() or 0
    except Exception:  # noqa: BLE001 — الجدول مش موجود = مفيش مقام
        answered = 0
    return {"parked": int(parked), "answered": int(answered),
            "per_hundred": (round(100.0 * parked / answered, 1) if answered else None)}

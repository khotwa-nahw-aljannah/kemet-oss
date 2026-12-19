"""سجل محاولات الرد: الحالة بس، مش الإجابة.

المشكلة اللي بيحلها: إعادة الإرسال كانت بتعمل نداءين للموديل. والحل الغلط هو
كاش إجابات — لأنه بيعيش بعد العطل وبيسّم الردود. الصح: سجل بالحالة:
- `in_flight`: فيه نداء شغال دلوقتي ⇒ الطلب التاني ينضم له (قفل لكل بصمة).
- `failed`: فشل من لحظة ⇒ «دي فشلت من لحظة، بجرب تاني» بدل نداء تاني فورًا.
- `ok`: خلص ⇒ مفيش إعادة.

**مفيش عمود نص إجابة في الجدول** — ولو حد حاول يضيفه، ده مش الملف ده.

استثناء واحد: الأعطال الحتمية (مفتاح غلط، موديل اتشال، content policy) بتاخد
negative cache أطول. الأعطال العابرة (timeout، 500، شبكة) ملهاش أي مدخل.
"""

from __future__ import annotations

import time

from sqlalchemy import text

from app.brain import repeat_detector

# نافذة اعتبار المحاولة «شغالة» — أطول من مهلة أي نداء عادي.
# القفل بيمنع الضغط المزدوج على نفس السؤال، مش بيعاقب اللي بيسأل تاني.
# ١٢٠ ثانية كانت بتخلّي أي إلغاء (العميل يقفل السوكت) دقيقتين انسداد.
# (١٧ ديسمبر ٢٠٢٦)
IN_FLIGHT_SECONDS = 20
# مدة اعتبار الفشل العابر قبل السماح بمحاولة جديدة.
FAILED_SECONDS = 30
# الأعطال الحتمية: مفتاح غلط/موديل مش موجود/رفض سياسة محتوى.
DETERMINISTIC_SECONDS = 900
DETERMINISTIC_MARKERS = (
    "invalid api key", "incorrect api key", "unauthorized", "does not exist",
    "model not found", "content policy", "content_filter", "invalid model",
)

_in_flight: dict[tuple[str, str], float] = {}


def is_deterministic(error: str | None) -> bool:
    body = str(error or "").lower()
    return any(marker in body for marker in DETERMINISTIC_MARKERS)


def acquire(owner, question) -> bool:
    """يحجز البصمة محليًا. False = فيه نداء شغال عليها دلوقتي."""
    key = (str(owner or ""), repeat_detector.fingerprint(question))
    stamp = time.time()
    held = _in_flight.get(key)
    if held and (stamp - held) < IN_FLIGHT_SECONDS:
        return False
    _in_flight[key] = stamp
    return True


def release(owner, question) -> None:
    _in_flight.pop((str(owner or ""), repeat_detector.fingerprint(question)), None)


def reset() -> None:
    _in_flight.clear()


async def state(session, owner, question) -> str | None:
    row = await session.execute(
        text(
            "SELECT state FROM public.kemet_reply_attempts "
            "WHERE owner_id = :owner AND fingerprint = :fp"
        ),
        {"owner": owner, "fp": repeat_detector.fingerprint(question)},
    )
    return row.scalar_one_or_none()


async def note(session, owner, question, state_value: str, reason: str = "") -> None:
    """يسجل الحالة. الفشل مش بيكسر الرد."""
    if state_value not in ("in_flight", "ok", "failed"):
        raise ValueError("حالة غير معروفة")
    try:
        await session.execute(
            text(
                "INSERT INTO public.kemet_reply_attempts "
                "(owner_id, fingerprint, state, reason, updated_at) "
                "VALUES (:owner, :fp, :state, :reason, now()) "
                "ON CONFLICT (owner_id, fingerprint) DO UPDATE "
                "SET state = :state, reason = :reason, updated_at = now()"
            ),
            {"owner": owner, "fp": repeat_detector.fingerprint(question),
             "state": state_value, "reason": str(reason or "")[:200]},
        )
        await session.commit()
    except Exception:  # noqa: BLE001
        await session.rollback()

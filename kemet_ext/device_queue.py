"""طابور الجهاز: شغل محتاج جهاز صاحب الحساب، والجهاز مقفول.

المعمار ببساطة:

- السيرفر شغال دايمًا: بيستقبل الرسالة، بيسجل الدور، بيقرا ذاكرة السيرفر
  (حقائق/علاقات/كيانات)، بيصيغ الرد، بيبعته. ده كله مايحتاجش الجهاز صاحي.
- الجهاز هو اللي شغال بس لما يبقى مفتوح: خزنة الذاكرة الخاصة، والتحكم في
  الجهاز نفسه (ماوس/كيبورد/شاشة).

فالحاجة الوحيدة اللي بتقع والجهاز مقفول هي اللي محتاجة الجهاز. بدل ما
السيرفر يدّعي إنه عملها، بيسجّلها هنا، وبيقوله سطر واحد صريح. لما جهاز
يفتح، بيسحب الطابور (claim)، بينفّذ، وبيرجّع النتيجة (complete)، والنتيجة
بتستنى صاحبها.

الصلاحية قصيرة عن قصد: طلب قديم اتنفذ بعد ساعات مش نافع، والأفضل يتقال
إنه فات بدل ما يتنفذ على حال قديم.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

DEFAULT_TTL_MINUTES = 120
KINDS = ("private_memory", "device_action")
MAX_PAYLOAD_CHARS = 4000

WAITING_LINES = {
    "private_memory": (
        "الحاجة دي في ذاكرتك الخاصة على جهازك، والجهاز مقفول دلوقتي. "
        "افتح كيميت على جهازك وأنا أكمّل."
    ),
    "device_action": (
        "العملية دي محتاجة جهازك يبقى مفتوح. سجّلتها وهتتنفذ أول ما الجهاز يفتح."
    ),
}


class QueueError(ValueError):
    """طلب مرفوض: نوع مش معروف، أو حمولة كبيرة."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def waiting_line(kind: str) -> str:
    """السطر اللي بيتقال للراجل بدل ادعاء إن الحاجة اتعملت."""
    return WAITING_LINES.get(kind, WAITING_LINES["device_action"])


async def enqueue(
    session,
    owner_id: Any,
    kind: str,
    payload: dict[str, Any] | None = None,
    *,
    ttl_minutes: int = DEFAULT_TTL_MINUTES,
) -> dict[str, Any]:
    """بيسجل طلب محتاج الجهاز. بيرجّع الطلب ومعاه السطر اللي يتقال."""
    import json

    from sqlalchemy import text

    if kind not in KINDS:
        raise QueueError(f"نوع مش معروف: {kind!r}")
    body = json.dumps(payload or {}, ensure_ascii=False)
    if len(body) > MAX_PAYLOAD_CHARS:
        raise QueueError("الطلب أكبر من المسموح")

    request_id = uuid4()
    expires = _now() + timedelta(minutes=max(1, int(ttl_minutes)))
    await session.execute(
        text(
            "INSERT INTO public.kemet_device_queue "
            "(id, owner_id, kind, payload, expires_at) "
            "VALUES (:id, :owner, :kind, CAST(:payload AS jsonb), :expires)"
        ),
        {
            "id": request_id,
            "owner": owner_id,
            "kind": kind,
            "payload": body,
            "expires": expires,
        },
    )
    await session.commit()
    return {
        "id": str(request_id),
        "kind": kind,
        "expires_at": expires.isoformat(),
        "line": waiting_line(kind),
    }


async def claim(session, owner_id: Any, *, device_id: str = "", limit: int = 5) -> list[dict[str, Any]]:
    """جهاز بيسحب الطلبات اللي لسه صالحة. الطلبات الفايتة بتتقفل كـexpired."""
    from sqlalchemy import text

    await session.execute(
        text(
            "UPDATE public.kemet_device_queue "
            "SET status = 'expired', updated_at = now() "
            "WHERE owner_id = :owner AND status = 'pending' AND expires_at <= :now"
        ),
        {"owner": owner_id, "now": _now()},
    )
    rows = (
        await session.execute(
            text(
                "UPDATE public.kemet_device_queue SET "
                "status = 'claimed', claimed_by = :device, claimed_at = :now, "
                "updated_at = now() "
                "WHERE id IN ("
                "  SELECT id FROM public.kemet_device_queue "
                "  WHERE owner_id = :owner AND status = 'pending' AND expires_at > :now "
                "  ORDER BY created_at LIMIT :limit FOR UPDATE SKIP LOCKED"
                ") RETURNING id, kind, payload, expires_at"
            ),
            {
                "owner": owner_id,
                "device": str(device_id or "")[:120],
                "now": _now(),
                "limit": max(1, int(limit)),
            },
        )
    ).mappings().all()
    await session.commit()
    return [
        {
            "id": str(row["id"]),
            "kind": row["kind"],
            "payload": row["payload"],
            "expires_at": row["expires_at"].isoformat(),
        }
        for row in rows
    ]


async def complete(session, request_id: Any, result: dict[str, Any]) -> bool:
    """الجهاز خلّص الطلب. النتيجة بتستنى صاحبها."""
    import json

    from sqlalchemy import text

    body = json.dumps(result or {}, ensure_ascii=False)[:MAX_PAYLOAD_CHARS]
    updated = await session.execute(
        text(
            "UPDATE public.kemet_device_queue SET status = 'done', "
            "result = CAST(:result AS jsonb), updated_at = now() "
            "WHERE id = :id AND status IN ('pending', 'claimed')"
        ),
        {"id": request_id, "result": body},
    )
    await session.commit()
    return bool(updated.rowcount)


async def result_for(session, request_id: Any) -> dict[str, Any] | None:
    """نتيجة طلب، لو خلص. لسه شغال؟ None — والسطر بيقول الحقيقة."""
    from sqlalchemy import text

    row = (
        await session.execute(
            text(
                "SELECT status, result FROM public.kemet_device_queue WHERE id = :id"
            ),
            {"id": request_id},
        )
    ).mappings().first()
    if row is None:
        return None
    return {"status": row["status"], "result": row["result"]}


async def waiting_count(session, owner_id: Any, *, kind: str | None = None) -> int:
    """كام طلب مستني الجهاز دلوقتي."""
    from sqlalchemy import text

    params: dict[str, Any] = {"owner": owner_id, "now": _now()}
    clause = ""
    if kind:
        clause = " AND kind = :kind"
        params["kind"] = kind
    count = (
        await session.execute(
            text(
                "SELECT count(*) FROM public.kemet_device_queue "
                "WHERE owner_id = :owner AND status = 'pending' AND expires_at > :now"
                + clause
            ),
            params,
        )
    ).scalar()
    return int(count or 0)

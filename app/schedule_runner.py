"""منفّذ الجدولة: بياخد اللي حان وقته، يبعت، ويسجل النتيجة."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os

logger = logging.getLogger(__name__)
POLL_SECONDS = int(os.environ.get("KEMET_SCHEDULE_POLL_SECONDS", "60") or 60)


class DeliveryUnavailable(Exception):
    """مفيش قناة مظبوطة نبعت عليها — الفشل بيتسجل، مش بيتخفي."""


def enabled() -> bool:
    return os.environ.get("KEMET_SCHEDULE_RUNNER", "1").strip().lower() not in (
        "0", "false", "off", "no")


async def _single_trusted_target(user_id: str) -> tuple[str, str]:
    import uuid as _uuid

    from sqlalchemy import text

    from app.db import SessionFactory

    try:
        owner_id = _uuid.UUID(str(user_id))
    except (ValueError, AttributeError):
        raise DeliveryUnavailable("صاحب الجدولة مش معرّف بمعرّف صالح") from None
    async with SessionFactory() as session:
        rows = (await session.execute(
            text("SELECT provider, provider_recipient_id "
                 "FROM public.kemet_trusted_recipients "
                 "WHERE owner_id = :owner_id AND revoked_at IS NULL "
                 "AND provider IN ('telegram', 'whatsapp')"),
            {"owner_id": owner_id},
        )).fetchall()
    if not rows:
        raise DeliveryUnavailable("مفيش مستلم موثوق على أي قناة لصاحب الحساب")
    if len(rows) > 1:
        raise DeliveryUnavailable("فيه أكتر من مستلم موثوق — لازم تحديد القناة")
    return str(rows[0][0]), str(rows[0][1])


async def _default_send(item: dict, body: str) -> None:
    """الإرسال الحقيقي: مستلم موثوق → رسالة في outbox الموصلات.

    نفس مسار `briefing`: create_draft ثم approve. لو المستلم مش موثوق أو
    القناة مش مربوطة، بنرمي DeliveryUnavailable بسبب واضح — الجدولة تتسجل
    failed بالسبب، مش «اتبعتت» كدبة.
    """
    import uuid as _uuid

    from sqlalchemy import text as sql

    from app.db import SessionFactory
    from app.outbox_repository import OutboxRepository

    channel = str(item.get("channel") or "").strip().lower()
    handle = str(item.get("chat_id") or "").strip()
    user_id = str(item.get("user_id") or "").strip()
    if not channel or not handle:
        # مفيش قناة محفوظة: لو فيه **مستلم موثوق واحد** بنبعته، ولو أكتر من
        # واحد بنرفض — التخمين هنا بيبعت لحد غلط.
        channel, handle = await _single_trusted_target(user_id)
    try:
        owner_id = _uuid.UUID(user_id)
    except (ValueError, AttributeError):
        raise DeliveryUnavailable("صاحب الجدولة مش معرّف بمعرّف صالح") from None
    async with SessionFactory() as session:
        row = (await session.execute(
            sql("SELECT id, owner_id, connector_account_id, provider "
                 "FROM public.kemet_trusted_recipients "
                 "WHERE provider = :provider AND provider_recipient_id = :handle "
                 "AND owner_id = :owner_id AND revoked_at IS NULL"),
            {"provider": channel, "handle": handle, "owner_id": owner_id},
        )).mappings().first()
        if row is None:
            raise DeliveryUnavailable(f"مفيش مستلم موثوق على {channel} بالمعرّف ده")
        repository = OutboxRepository(session)
        draft = await repository.create_draft(
            owner_id=row["owner_id"],
            connector_account_id=row["connector_account_id"],
            recipient_id=row["id"],
            provider=row["provider"],
            message_kind="text",
            payload={"text": body},
            idempotency_key=f"schedule:{item.get('id')}:{item.get('run_count', 0)}",
        )
        await repository.approve(
            owner_id=row["owner_id"],
            outbox_id=draft["id"],
            expected_payload_digest=draft["payload_digest"],
        )
        # المستودع بيشتغل على معاملة المتصل ومابيعملش commit بنفسه — من غير
        # السطر ده الرسالة بتتمسح مع قفل الجلسة والجدولة بتتسجل «اتبعتت» وهي
        # ماتسجلتش أصلًا. اتأكدت لايف: outbox فضل 0→0 والجدولة قالت ok.
        await session.commit()


def compose(item: dict) -> str:
    body = str(item.get("action") or "").strip()
    extra = str(item.get("payload") or "").strip()
    return f"{body}\n{extra}".strip() if extra else body


async def run_once(session, send=None) -> dict:
    """دورة واحدة: تنفّذ المستحق وتيرجع ملخص."""
    from app.brain import scheduler

    sender = send or _default_send
    items = await scheduler.due(session)
    sent = failed = 0
    for item in items:
        text = compose(item)
        try:
            await sender(item, text)
            await scheduler.mark_ran(session, item["id"], "ok", "اتبعت")
            sent += 1
        except Exception as error:  # noqa: BLE001 — الفشل يتسجل ويكمّل
            await scheduler.mark_ran(session, item["id"], "failed",
                                     f"{type(error).__name__}: {error}"[:200])
            failed += 1
    # متابعة النتائج المفتوحة: نفس المنفّذ، بس الرسالة متابعة مش موعد.
    from app.brain import outcomes

    nudged = 0
    closed = 0
    try:
        await outcomes.ensure_tables(session)
        for item in await outcomes.due_for_check(session):
            try:
                await sender(item, outcomes.nudge_text(item))
                result = await outcomes.mark_nudged(session, item["id"])
                nudged += 1
                if result["closed"]:
                    await sender(item, f"{result['note']}: {item['title']}")
                    closed += 1
            except Exception as error:  # noqa: BLE001
                logger.info("outcome nudge failed id=%s: %s", item["id"],
                            type(error).__name__)
    except Exception as error:  # noqa: BLE001
        logger.warning("outcome pass failed: %s", type(error).__name__)
    return {"due": len(items), "sent": sent, "failed": failed,
            "nudged": nudged, "closed": closed}


async def loop(stop: asyncio.Event, poll_seconds: int = POLL_SECONDS) -> None:
    from app.db import SessionFactory
    from app.reminders import fire_due_reminders

    while not stop.is_set():
        try:
            async with SessionFactory() as session:
                summary = await run_once(session)
            if summary["due"]:
                logger.info("schedule pass due=%s sent=%s failed=%s",
                            summary["due"], summary["sent"], summary["failed"])
        except Exception as error:  # noqa: BLE001 — الحلقة تفضل حيّة
            logger.warning("schedule loop pass failed: %s", type(error).__name__)
        # App messages do not depend on an external connector worker.
        try:
            await fire_due_reminders(SessionFactory, app_only=True)
        except Exception as error:  # keep the next pass alive
            logger.warning("app reminder pass failed: %s", type(error).__name__)
        with contextlib.suppress(asyncio.TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=poll_seconds)


def start() -> tuple[asyncio.Task, asyncio.Event] | None:
    if not enabled():
        return None
    stop = asyncio.Event()
    return asyncio.create_task(loop(stop)), stop


async def shutdown(handle: tuple[asyncio.Task, asyncio.Event] | None) -> None:
    if not handle:
        return
    task, stop = handle
    stop.set()
    with contextlib.suppress(asyncio.CancelledError, asyncio.TimeoutError):
        await asyncio.wait_for(task, timeout=5)

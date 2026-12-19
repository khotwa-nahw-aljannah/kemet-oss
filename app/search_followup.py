"""The rest of a search, after the reply has already gone out.

He asked for the search to keep going instead of stopping: "وخليه يدور اكتر
من مرة كتير اوي". A reply cannot wait twenty seconds, so the work is split:

  * the reply path searches for a short window. If that finds an answer, the
    reply carries it.
  * if it does not, the reply says "لسه بدور", and one row goes into
    kemet_search_followups holding the question and the exact point in the
    phrasing/provider plan where the reply stopped.
  * the delivery worker picks the row up, continues the search from that
    point, and sends the answer as a second message when it has one.

Nothing here buys anything and nothing subscribes: a paid source is named to
him, never opened.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

logger = logging.getLogger(__name__)

# How many phases one question may run before the honest line is the answer.
# Phase one is the reply itself, so this is three more rounds of the whole
# plan, each with its own ceiling: the work is generous but it always ends.
MAX_ROUNDS = 3
# A round starts this soon after the reply, so the second message lands while
# the question is still fresh.
ROUND_DELAY_SECONDS = 1


class SearchFollowupError(ValueError):
    """The follow-up row cannot be written as given."""


# The heartbeat the delivery worker writes on every pass. A promise to come
# back is only made when something is actually there to keep it.
HEARTBEAT_FRESH_SECONDS = 120


async def worker_available(session: AsyncSession, settings: Any = None) -> bool:
    """True when a worker will pick a follow-up up.

    Either the embedded worker runs inside this process (the switch says
    so), or a separate worker is beating. Without one of those, "لسه بدور"
    would be a promise nothing keeps, so the reply does not make it.
    """
    if settings is not None and getattr(settings, "embed_worker", False):
        return True
    try:
        result = await session.execute(
            text("SELECT beat_at FROM public.kemet_worker_heartbeat WHERE id = 1")
        )
        beat_at = result.scalar()
    except Exception as exc:  # no table, no worker: same answer
        logger.info("worker heartbeat unreadable: %s", type(exc).__name__)
        return False
    if beat_at is None:
        return False
    if beat_at.tzinfo is None:
        beat_at = beat_at.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - beat_at <= timedelta(
        seconds=HEARTBEAT_FRESH_SECONDS
    )


def _cursor_to_json(cursor: Any) -> str | None:
    if not cursor:
        return None
    try:
        variant_index, provider_index = cursor
        return json.dumps([int(variant_index), int(provider_index)])
    except (TypeError, ValueError):
        return None


def _cursor_from_json(value: Any) -> tuple[int, int] | None:
    if not value:
        return None
    try:
        loaded = json.loads(value) if isinstance(value, str) else value
        return int(loaded[0]), int(loaded[1])
    except (TypeError, ValueError, IndexError):
        return None


async def queue_followup(
    session: AsyncSession,
    *,
    owner_id: UUID,
    connector_account_id: UUID,
    recipient_id: Any,
    provider: str,
    question: str,
    cursor: Any = None,
) -> dict[str, Any]:
    """Store one unfinished search. Never raises into the reply path."""
    question = (question or "").strip()
    if not question:
        raise SearchFollowupError("A follow-up needs the question.")

    result = await session.execute(
        text(
            """
            INSERT INTO public.kemet_search_followups (
                id,
                owner_id,
                connector_account_id,
                recipient_id,
                provider,
                question,
                cursor,
                round_no,
                status,
                due_at
            )
            VALUES (
                :id,
                :owner_id,
                :connector_account_id,
                :recipient_id,
                :provider,
                :question,
                CAST(:cursor AS jsonb),
                1,
                'pending',
                now()
            )
            RETURNING *
            """
        ),
        {
            "id": uuid4(),
            "owner_id": owner_id,
            "connector_account_id": connector_account_id,
            "recipient_id": recipient_id,
            "provider": provider,
            "question": question,
            "cursor": _cursor_to_json(cursor),
        },
    )
    row = result.mappings().first()
    return dict(row) if row is not None else {}


async def _due_ids(
    session: AsyncSession, *, now: datetime, limit: int
) -> list[UUID]:
    result = await session.execute(
        text(
            """
            SELECT id
            FROM public.kemet_search_followups
            WHERE status = 'pending'
              AND due_at <= :now
            ORDER BY due_at
            LIMIT :limit
            FOR UPDATE SKIP LOCKED
            """
        ),
        {"now": now, "limit": limit},
    )
    return [row["id"] for row in result.mappings().all()]


async def person_scope_for(session, row: dict[str, Any]) -> Any:
    """The person this follow-up belongs to, when the surfaces are unified.

    With unified channels on, a person who asked on WhatsApp and again on
    Telegram has one id, and their memory is keyed by it: the answer that
    lands later reads what was said on either surface. Off, or for a recipient
    nobody linked, this returns None and memory stays per channel exactly as
    before.
    """
    from app import unified
    from app.config import settings

    if not unified.enabled(settings):
        return None
    try:
        return await unified.person_for_recipient(
            session,
            owner_id=UUID(str(row["owner_id"])),
            recipient_id=row["recipient_id"],
        )
    except Exception as exc:  # a memory scope fault never eats the line
        logger.warning("person scope unavailable: %s", type(exc).__name__)
        return None


async def _land_on_honest_line(session_factory: async_sessionmaker, row: dict[str, Any]) -> None:
    """Send the last word when a search cannot continue.

    Retrying is the normal path; this is what happens after it. The draft key
    is stable per question, so the line is sent once even if two workers
    reach this at the same time, and it is the last thing he hears about the
    question rather than silence after the holding line.
    """
    from app.brain.drafting import BrainService
    from app.config import settings

    try:
        async with session_factory() as session:
            service = BrainService(session, settings=settings)
            # The banks hold the textbook questions the web cannot answer. A
            # real item with its book and page is better than the honest
            # line; anything less certain falls through to the line.
            from app import student_memory

            channel = str(row["provider"])
            peer = str(row["recipient_id"])
            memory = None
            try:
                # Its own session: a memory read must never hold a lock the
                # draft below needs, and a failure here costs nothing but the
                # line that ties the answer to the earlier one.
                async with session_factory() as memory_session:
                    person = await person_scope_for(memory_session, row)
                    memory = await student_memory.load(
                        memory_session, channel, peer, person_id=person
                    )
            except Exception as exc:
                logger.warning("student memory unavailable: %s", type(exc).__name__)
                memory = None
            try:
                from_bank, topic = await service.answer_from_banks_detailed(
                    question=str(row["question"]), memory=memory
                )
            except Exception as exc:  # a bank or memory fault never eats the line
                logger.warning("bank answer skipped: %s", type(exc).__name__)
                from_bank, topic = None, None
            if from_bank:
                try:
                    async with session_factory() as memory_session:
                        await student_memory.record(
                            memory_session,
                            channel,
                            peer,
                            question=str(row["question"]),
                            topic=topic or "عام",
                            person_id=await person_scope_for(memory_session, row),
                            owner_id=UUID(str(row["owner_id"])),
                            connector_account_id=UUID(
                                str(row["connector_account_id"])
                            ),
                        )
                except Exception as exc:
                    logger.warning(
                        "student memory not recorded: %s", type(exc).__name__
                    )
                draft = await service._create_draft(
                    owner_id=UUID(str(row["owner_id"])),
                    connector_account_id=UUID(str(row["connector_account_id"])),
                    recipient_id=row["recipient_id"],
                    provider=str(row["provider"]),
                    text_body=from_bank,
                    idempotency_key=(
                        f"search-bank:{row['provider']}:{row['recipient_id']}:"
                        f"{row['question']}"
                    ),
                )
                if draft.get("status") != "failed":
                    await service._auto_approve_own_chat(
                        draft, recipient_id=row["recipient_id"]
                    )
                return
            if from_bank is None:
                try:
                    from_bank = await service.answer_by_calculation(
                        question=str(row["question"])
                    )
                except Exception as exc:  # the calculator never eats the line
                    logger.warning(
                        "calculation skipped: %s", type(exc).__name__
                    )
                    from_bank = None
            already_missed = student_memory.asked_before_without_an_answer(
                memory, str(row["question"])
            )
            try:
                async with session_factory() as memory_session:
                    await student_memory.record_miss(
                        memory_session,
                        channel,
                        peer,
                        question=str(row["question"]),
                        person_id=await person_scope_for(memory_session, row),
                        owner_id=UUID(str(row["owner_id"])),
                        connector_account_id=UUID(
                            str(row["connector_account_id"])
                        ),
                    )
            except Exception as exc:
                logger.warning("student miss not recorded: %s", type(exc).__name__)
            await service.finish_with_honest_line(
                line=(
                    student_memory.ASKED_BEFORE_LINE if already_missed else None
                ),
                owner_id=UUID(str(row["owner_id"])),
                connector_account_id=UUID(str(row["connector_account_id"])),
                recipient_id=row["recipient_id"],
                provider=str(row["provider"]),
                question=str(row["question"]),
            )
    except Exception as exc:  # never raise into the worker loop
        logger.warning("honest line skipped: %s", type(exc).__name__)


async def fire_due_followups(
    session_factory: async_sessionmaker,
    *,
    now: datetime | None = None,
    batch_size: int = 5,
) -> dict[str, int]:
    """Continue every due search and send the answer as a second message.

    One row per question per pass. A round that still has work left moves the
    cursor forward and comes back a moment later; a round that has an answer
    sends it; a round that has tried everything sends the honest line. A row
    that keeps failing is closed with its error instead of retrying forever.
    """
    from app.brain.drafting import BrainService
    from app.config import settings

    moment = now or datetime.now(timezone.utc)
    counts = {"answered": 0, "running": 0, "failed": 0}

    async with session_factory() as session:
        ids = await _due_ids(session, now=moment, limit=batch_size)
        await session.commit()

    for followup_id in ids:
        error: str | None = None
        outcome: dict[str, Any] = {}
        row: dict[str, Any] = {}

        async with session_factory() as session:
            result = await session.execute(
                text(
                    "SELECT * FROM public.kemet_search_followups "
                    "WHERE id = :id FOR UPDATE"
                ),
                {"id": followup_id},
            )
            found = result.mappings().first()
            if found is None or found["status"] != "pending":
                await session.commit()
                continue
            row = dict(found)
            await session.execute(
                text(
                    "UPDATE public.kemet_search_followups "
                    "SET status = 'running', updated_at = now() WHERE id = :id"
                ),
                {"id": followup_id},
            )
            await session.commit()

        try:
            async with session_factory() as session:
                service = BrainService(session, settings=settings)
                outcome = await service.continue_search(
                    owner_id=UUID(str(row["owner_id"])),
                    connector_account_id=UUID(str(row["connector_account_id"])),
                    recipient_id=row["recipient_id"],
                    provider=str(row["provider"]),
                    question=str(row["question"]),
                    cursor=_cursor_from_json(row.get("cursor")),
                    round_no=int(row.get("round_no") or 1),
                )
        except Exception as exc:  # recorded, never raised into the loop
            error = f"{type(exc).__name__}: {exc}"[:500]
            logger.warning("search follow-up %s failed: %s", followup_id, error)

        async with session_factory() as session:
            if error is not None:
                attempts = int(row.get("attempts_used") or 0) + 1
                give_up = attempts >= MAX_ROUNDS
                status = "failed" if give_up else "pending"
                await session.execute(
                    text(
                        """
                        UPDATE public.kemet_search_followups
                        SET status = :status,
                            attempts_used = :attempts,
                            due_at = :due_at,
                            last_error = :error,
                            completed_at = CASE WHEN :status = 'failed'
                                                THEN now() ELSE NULL END,
                            updated_at = now()
                        WHERE id = :id
                        """
                    ),
                    {
                        "id": followup_id,
                        "status": status,
                        "attempts": attempts,
                        "due_at": moment + timedelta(seconds=ROUND_DELAY_SECONDS),
                        "error": error,
                    },
                )
                counts["failed"] += 1
                if give_up:
                    # The attempts are spent, so the honest line is the answer.
                    await _land_on_honest_line(session_factory, row)
            elif outcome.get("status") == "running" and int(
                row.get("round_no") or 1
            ) >= MAX_ROUNDS:
                # Every round is spent and it is still running: stop asking
                # and say so, rather than leave the holding line standing.
                await session.execute(
                    text(
                        """
                        UPDATE public.kemet_search_followups
                        SET status = 'failed',
                            last_error = 'rounds spent',
                            completed_at = now(),
                            updated_at = now()
                        WHERE id = :id
                        """
                    ),
                    {"id": followup_id},
                )
                counts["failed"] += 1
                await _land_on_honest_line(session_factory, row)
            elif outcome.get("status") == "running":
                await session.execute(
                    text(
                        """
                        UPDATE public.kemet_search_followups
                        SET status = 'pending',
                            round_no = :round_no,
                            cursor = CAST(:cursor AS jsonb),
                            due_at = :due_at,
                            last_error = NULL,
                            updated_at = now()
                        WHERE id = :id
                        """
                    ),
                    {
                        "id": followup_id,
                        "round_no": int(outcome.get("round_no") or 1) + 1,
                        "cursor": _cursor_to_json(outcome.get("cursor")),
                        "due_at": moment + timedelta(seconds=ROUND_DELAY_SECONDS),
                    },
                )
                counts["running"] += 1
            else:
                await session.execute(
                    text(
                        """
                        UPDATE public.kemet_search_followups
                        SET status = 'done',
                            completed_at = now(),
                            last_error = NULL,
                            updated_at = now()
                        WHERE id = :id
                        """
                    ),
                    {"id": followup_id},
                )
                counts["answered"] += 1
            await session.commit()

    return counts

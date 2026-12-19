"""
How long each stage of a turn took. Measurement only.

Nothing here changes a decision: the numbers exist so a slow reply can be
attributed to a stage instead of guessed at. Stages are recorded as they
finish, and a stage that never ran stays NULL rather than being filled with
a zero that would look like a fast one.
"""

from __future__ import annotations

import time
from contextvars import ContextVar
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

STAGES = ("queue_ms", "db_ms", "search_ms", "model_ms", "delivery_ms")

# The turn being handled right now, so a stage deep inside the call stack can
# record itself without every function in between growing a parameter.
_current_turn: ContextVar[str | None] = ContextVar(
    "kemet_current_turn", default=None
)


def now_ms() -> float:
    return time.perf_counter() * 1000.0


# When the provider's request reached us. Taken once per request, and taking
# it clears it, so a second turn in the same request cannot inherit the wait
# of the first.
_arrival: ContextVar[float | None] = ContextVar("kemet_arrival", default=None)

# Stages held while a turn is still being handled. They are written together
# when the turn is finished: one statement, one commit, so a timing write can
# never commit half a reply.
_pending: dict[str, dict[str, float]] = {}
_MAX_PENDING = 500


def mark_arrival() -> None:
    _arrival.set(now_ms())


def take_arrival() -> float | None:
    value = _arrival.get()
    _arrival.set(None)
    return value


def add(turn_id: Any, stage: str, milliseconds: float) -> None:
    """Hold one stage for a turn until it finishes. Never raises."""
    if stage not in STAGES or not turn_id:
        return
    value = round(float(milliseconds), 3)
    if value < 0:
        return
    if len(_pending) > _MAX_PENDING:
        # A turn that died before it finished must not grow this without end.
        _pending.clear()
    bucket = _pending.setdefault(str(turn_id), {})
    bucket[stage] = round(bucket.get(stage, 0.0) + value, 3)


async def flush(session: AsyncSession, turn_id: Any) -> None:
    """Write every stage held for this turn, once, in one statement."""
    if not turn_id:
        return
    stages = _pending.pop(str(turn_id), {})
    if not stages:
        return
    columns = ", ".join(stages)
    values = ", ".join(f":{name}" for name in stages)
    updates = ", ".join(f"{name} = EXCLUDED.{name}" for name in stages)
    params: dict[str, Any] = {"turn_id": str(turn_id), **stages}
    try:
        await session.execute(
            text(
                f"""
                INSERT INTO public.kemet_turn_timings (turn_id, {columns})
                VALUES (:turn_id, {values})
                ON CONFLICT (turn_id) DO UPDATE SET {updates}
                """
            ),
            params,
        )
        await session.execute(
            text(
                """
                UPDATE public.kemet_turn_timings
                SET total_ms = COALESCE(queue_ms, 0) + COALESCE(db_ms, 0)
                             + COALESCE(search_ms, 0) + COALESCE(model_ms, 0)
                             + COALESCE(delivery_ms, 0)
                WHERE turn_id = :turn_id
                """
            ),
            {"turn_id": str(turn_id)},
        )
        await session.commit()
    except Exception:
        # Timing must never cost a reply.
        await session.rollback()


def set_turn(turn_id: Any):
    return _current_turn.set(str(turn_id) if turn_id else None)


def reset_turn(token) -> None:
    _current_turn.reset(token)


def current_turn() -> str | None:
    return _current_turn.get()


async def record(
    session: AsyncSession,
    stage: str,
    milliseconds: float,
    *,
    turn_id: Any = None,
) -> None:
    """Store one stage for one turn. Never raises into the reply path."""
    if stage not in STAGES:
        return

    target = str(turn_id) if turn_id else _current_turn.get()
    if not target:
        return

    value = round(float(milliseconds), 3)
    if value < 0:
        return

    try:
        await session.execute(
            text(
                f"""
                INSERT INTO public.kemet_turn_timings (turn_id, {stage})
                VALUES (:turn_id, :value)
                ON CONFLICT (turn_id) DO UPDATE
                SET {stage} = EXCLUDED.{stage}
                """
            ),
            {"turn_id": target, "value": value},
        )
        await session.execute(
            text(
                """
                UPDATE public.kemet_turn_timings
                SET total_ms = COALESCE(queue_ms, 0) + COALESCE(db_ms, 0)
                             + COALESCE(search_ms, 0) + COALESCE(model_ms, 0)
                             + COALESCE(delivery_ms, 0)
                WHERE turn_id = :turn_id
                """
            ),
            {"turn_id": target},
        )
        await session.commit()
    except Exception:
        # Timing must never cost a reply.
        await session.rollback()

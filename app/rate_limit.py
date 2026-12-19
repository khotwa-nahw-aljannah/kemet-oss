"""A speed bump on the answering path, per owner.

One person flooding the bot spends model credit and search quota, and a
loop of provider retries can do it without anyone deciding to. The budget is
per owner per minute and lives in this process: it is a bump, not an
accounting system, and it resets when the process restarts.

Being over the budget never loses the message - the inbound row is already
recorded - it only means this turn is not answered.
"""

from __future__ import annotations

import time
from typing import Any

WINDOW_SECONDS = 60.0
DEFAULT_TURNS_PER_MINUTE = 30

_hits: dict[str, list[float]] = {}


def reset() -> None:
    """Forget every budget. Used by tests and by nothing else."""
    _hits.clear()
    _notices.clear()


def limit_for(settings: Any) -> int:
    value = getattr(settings, "rate_limit_turns_per_minute", None)
    try:
        turns = int(value)
    except (TypeError, ValueError):
        return DEFAULT_TURNS_PER_MINUTE
    return max(1, turns)


_notices: dict[str, float] = {}


def notice_allowed(
    key: str,
    *,
    now: float | None = None,
    window: float = WINDOW_SECONDS,
) -> bool:
    """True the first time in a window, so the short line is sent once.

    Refusing a turn does not record a hit, so ten messages in a minute used
    to produce ten identical notices on the provider that is already
    throttling. One line per burst, then silence until the window passes.
    """
    moment = time.monotonic() if now is None else now
    last = _notices.get(key)
    if last is not None and moment - last < window:
        return False
    _notices[key] = moment
    return True


def allow(
    key: str,
    limit: int,
    *,
    now: float | None = None,
    window: float = WINDOW_SECONDS,
) -> bool:
    """Count this turn against the key's budget. False means over it."""
    moment = time.monotonic() if now is None else now
    hits = [at for at in _hits.get(key, ()) if moment - at < window]

    if len(hits) >= max(1, int(limit)):
        _hits[key] = hits
        return False

    hits.append(moment)
    _hits[key] = hits
    return True

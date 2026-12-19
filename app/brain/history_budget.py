"""Keep the dialogue window inside a token budget, newest turn first.

The database returns a fixed number of turns, and a count says nothing about
length: eight long turns can cost more context than the model has, and the
oldest turn is the one that should go first. This module keeps the count as
an upper bound and adds a token ceiling on top of it.

The estimate is the same one the companion design uses (characters / 2.5,
because Arabic costs more tokens per word than English). It is imported from
the prototype package so the two cannot drift apart; if that package is
missing for any reason, a local fallback of the same shape keeps the live
path working.

Nothing here raises: a caller that cannot measure gets its history back
untouched.
"""

from __future__ import annotations

from typing import Any, Sequence

DEFAULT_BUDGET = 1500
MIN_TURNS = 1


def _fallback_tokens(text: str) -> int:
    body = text or ""
    if not body:
        return 1
    return max(1, round(len(body) / 2.5))


def estimate_tokens(text: str | None) -> int:
    """Tokens for one turn, never zero (an empty turn still costs a frame)."""
    body = str(text or "")
    try:
        from kemet_ext.context_budget import tokens as _tokens

        return int(_tokens(body))
    except Exception:
        return _fallback_tokens(body)


def trim(
    history: Sequence[Any] | None,
    *,
    budget: int = DEFAULT_BUDGET,
    min_turns: int = MIN_TURNS,
) -> list[Any]:
    """The newest turns that fit in `budget`, oldest first.

    `history` is ordered oldest first, the way the prompt wants it. The
    newest turn is always kept: answering without the message that just
    arrived is worse than answering with a smaller window.
    """
    try:
        rows = list(history or [])
    except TypeError:
        return []

    if not rows:
        return []

    try:
        ceiling = int(budget)
    except (TypeError, ValueError):
        ceiling = DEFAULT_BUDGET
    if ceiling <= 0:
        return rows[-max(1, int(min_turns or 1)):]

    floor = max(1, int(min_turns or 1))
    kept: list[Any] = []
    spent = 0
    for row in reversed(rows):
        cost = estimate_tokens(row.get("text") if isinstance(row, dict) else row)
        if kept and spent + cost > ceiling:
            break
        kept.append(row)
        spent += cost
        if len(kept) >= floor and spent >= ceiling:
            break
    kept.reverse()
    return kept


def dropped(history: Sequence[Any] | None, kept: Sequence[Any] | None) -> int:
    """How many of the oldest turns the trim removed, for the log line."""
    try:
        return max(0, len(list(history or [])) - len(list(kept or [])))
    except TypeError:
        return 0

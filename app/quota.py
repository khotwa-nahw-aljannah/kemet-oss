"""The free tier, written down.

Every provider KEMET leans on gives something away and then stops. The limits
below are the documented ones as of the date in each entry, kept here so the
app can warn before it hits one instead of failing silently at the edge.

This is a registry, not an accountant: it says what a limit is and how close a
count is to it. Nothing here spends, buys or upgrades anything.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

LIMITS: dict[str, dict[str, object]] = {
    "groq": {
        "limit": 14400,
        "unit": "requests/day",
        "warn_at": 0.8,
        "source": "console.groq.com free tier, checked 2026-12-07",
    },
    "pollinations": {
        "limit": 1,
        "unit": "keyless, no documented cap",
        "warn_at": 1.0,
        "source": "pollinations.ai, keyless endpoint, checked 2026-12-07",
    },
    "cloudflare_workers_ai": {
        "limit": 10000,
        "unit": "neurons/day",
        "warn_at": 0.8,
        "source": "Cloudflare Workers AI free allocation, checked 2026-12-07",
    },
    "telegram": {
        "limit": 30,
        "unit": "messages/second",
        "warn_at": 0.8,
        "source": "core.telegram.org/bots/faq rate limits, checked 2026-12-07",
    },
    "whatsapp": {
        "limit": 1000,
        "unit": "free conversations/month",
        "warn_at": 0.8,
        "source": "Meta WhatsApp Cloud API free tier, checked 2026-12-07",
    },
}

_warned: set[str] = set()
_reported: dict[str, float] = {}


def reset_warnings() -> None:
    """Forget which warnings have fired. Used by tests and nothing else."""
    _warned.clear()


def near_limit(provider: str, used: float) -> bool:
    """True once, when a provider's count first reaches its warning point."""
    entry = LIMITS.get(provider)
    if not entry:
        return False
    limit = float(entry["limit"])  # type: ignore[arg-type]
    if limit <= 0:
        return False
    threshold = float(entry.get("warn_at", 0.8)) * limit  # type: ignore[arg-type]
    if used < threshold:
        return False
    if provider in _warned:
        return False
    _warned.add(provider)
    logger.warning(
        "free tier close to its limit: %s at %s of %s %s (%s)",
        provider,
        used,
        entry["limit"],
        entry["unit"],
        entry["source"],
    )
    return True


def reset_reconciliation() -> None:
    """Forget what providers reported. Used by tests and nothing else."""
    _reported.clear()


def reported(provider: str) -> float | None:
    """The last count a provider reported for itself, if it ever did."""
    return _reported.get(provider)


def reconcile(
    provider: str, *, estimated: float, reported: float
) -> dict[str, float | str]:
    """Compare our estimate with what the provider says it counted.

    Where a provider reports its own usage, that number wins: the estimate is
    only a proxy. A drift over a fifth is worth a line in the log, because it
    means the estimate can no longer be trusted to warn before a limit.
    """
    _reported[provider] = reported
    if estimated:
        drift = abs(float(reported) - float(estimated)) / float(estimated)
    else:
        drift = 0.0
    if drift > 0.2:
        logger.warning(
            "quota estimate is off for %s: estimated %s, provider reported %s",
            provider,
            estimated,
            reported,
        )
    return {
        "provider": provider,
        "estimated": estimated,
        "reported": reported,
        "drift": round(drift, 4),
    }

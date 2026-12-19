"""Read-only delivery counts for the signed-in owner.

A reply that never arrives is invisible in the app, and today the only trace
of a failed send is a line in the deployment log. These are aggregate counts
only: no message text, no recipient, no per-person rows, and no write.
The window is stated in the response, because a count without one is not a
fact anyone can act on.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.brain import claim_ledger
from app.db import get_session
from app.security import get_current_user

router = APIRouter(prefix="/ops", tags=["ops"])

WINDOWS = (
    ("last_hour", timedelta(hours=1)),
    ("last_day", timedelta(hours=24)),
)

COUNT_SQL = text("""
    SELECT
        count(*) FILTER (WHERE event_type = 'sent') AS sent,
        count(*) FILTER (WHERE event_type = 'failed') AS failed,
        count(*) FILTER (WHERE event_type = 'uncertain') AS uncertain,
        count(*) FILTER (WHERE event_type = 'deferred') AS deferred,
        count(*) FILTER (
            WHERE event_type = 'sent'
              AND event_payload ->> 'retried' = 'true'
        ) AS retried_then_sent
    FROM kemet_delivery_events
    WHERE occurred_at >= :since
      AND occurred_at <= :until
      AND owner_id = :owner_id
""")

# A parked row is queued, unsent, and waiting for a time the provider named.
# It is not a failure and it is not a send, so it appears in neither counter
# above; without this it is invisible until it either sends or gives up.
PARKED_SQL = text("""
    SELECT
        count(*) AS parked,
        COALESCE(max(defer_count), 0) AS worst_deferrals
    FROM kemet_connector_outbox
    WHERE owner_id = :owner_id
      AND status = 'queued'
      AND delivery_outcome = 'pending'
      AND next_attempt_at IS NOT NULL
      AND next_attempt_at > now()
""")


@router.get("/delivery")
async def delivery_counts(
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
) -> dict[str, object]:
    """Sends in the last hour and the last day, split by how they ended.

    first_send_failures counts every message whose first attempt did not
    succeed: a hard failure, an uncertain outcome, or a failure the retry
    then rescued. retried_then_sent is the part of that the retry saved, so
    the two numbers answer different questions.
    """
    owner_id = user.id
    now = datetime.now(timezone.utc)
    windows: dict[str, object] = {}
    for name, span in WINDOWS:
        since = now - span
        row = (
            await session.execute(
                COUNT_SQL,
                {"since": since, "until": now, "owner_id": owner_id},
            )
        ).mappings().one()
        sent = int(row["sent"] or 0)
        failed = int(row["failed"] or 0)
        uncertain = int(row["uncertain"] or 0)
        deferred = int(row["deferred"] or 0)
        retried = int(row["retried_then_sent"] or 0)
        windows[name] = {
            "from": since.isoformat(),
            "to": now.isoformat(),
            "sends": sent + failed + uncertain,
            "sent": sent,
            "failed": failed,
            "uncertain": uncertain,
            "deferred": deferred,
            "retried_then_sent": retried,
            "first_send_failures": failed + uncertain + retried,
        }
    parked = (
        await session.execute(PARKED_SQL, {"owner_id": owner_id})
    ).mappings().one()
    return {
        "generated_at": now.isoformat(),
        "windows": windows,
        # Now, not a window: how many of this owner's replies are parked on a
        # provider's wait right now, and the worst parking count on any one
        # row, so a row heading for the cap is visible before it hits it.
        "parked": {
            "now": int(parked["parked"] or 0),
            "worst_deferrals": int(parked["worst_deferrals"] or 0),
        },
    }

# What a reply asserted, and what carries it. A claim with no span is one the
# app could not source: it was dropped before it went out, and this is the
# record of that. Read-only, owner-scoped, and only text the owner already
# saw, or did not see because nothing backed it.
CLAIMS_SQL = text("""
    SELECT
        c.id,
        c.turn_id,
        c.surface,
        c.sentence,
        c.claim_type,
        c.figure,
        c.subject_key,
        c.status,
        c.created_at,
        s.position,
        s.source_kind,
        s.url,
        s.domain,
        s.quote,
        s.evidence_hash,
        s.fetched_at
    FROM public.kemet_claims c
    LEFT JOIN public.kemet_claim_spans s ON s.claim_id = c.id
    WHERE c.owner_id = :owner_id
      AND c.created_at >= :since
    ORDER BY c.created_at DESC, s.position
    LIMIT :limit
""")


@router.get("/claims")
async def recent_claims(
    limit: int = 50,
    hours: int = 24,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
) -> dict[str, object]:
    """This owner's recent claims, each with the source sentences it has."""
    owner_id = user.id
    now = datetime.now(timezone.utc)
    since = now - timedelta(hours=max(1, min(hours, 24 * 30)))
    rows = (
        await session.execute(
            CLAIMS_SQL,
            {
                "owner_id": owner_id,
                "since": since,
                "limit": max(1, min(limit, 200)),
            },
        )
    ).mappings().all()

    claims: dict[str, dict[str, object]] = {}
    for row in rows:
        key = str(row["id"])
        if key not in claims:
            claims[key] = {
                "id": key,
                "turn_id": row["turn_id"],
                "surface": row["surface"],
                "sentence": row["sentence"],
                "claim_type": row["claim_type"],
                "figure": row["figure"],
                "subject_key": row["subject_key"],
                "status": row["status"],
                "created_at": row["created_at"].isoformat(),
                "spans": [],
            }
        if row["quote"]:
            claims[key]["spans"].append(
                {
                    "position": row["position"],
                    "source_kind": row["source_kind"],
                    "url": row["url"],
                    "domain": row["domain"],
                    "quote": row["quote"],
                    "evidence_hash": row["evidence_hash"],
                    "fetched_at": (
                        row["fetched_at"].isoformat()
                        if row["fetched_at"]
                        else None
                    ),
                }
            )

    items = list(claims.values())
    return {
        "generated_at": now.isoformat(),
        "window": {"from": since.isoformat(), "to": now.isoformat()},
        "counts": {
            "claims": len(items),
            "sourced": sum(1 for item in items if item["status"] == "sourced"),
            "unsourced": sum(1 for item in items if item["status"] == "unsourced"),
        },
        # A ledger that fails must not hide: every refused write is counted,
        # with the last error type, so a reply that went out unrecorded is
        # visible here instead of only in a log line.
        "ledger_failures": {
            "count": claim_ledger.failure_count(),
            "last_error": claim_ledger.last_failure(),
        },
        "claims": items,
    }

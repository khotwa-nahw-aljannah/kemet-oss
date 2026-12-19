"""Unknown senders waiting for the owner to say "yes, that's me".

A message from a chat or number that is not a verified recipient is never
answered. It is remembered here (sender id and name only, no message text)
so the settings screen can offer a confirm button. Confirming creates the
trusted, verified recipient; nothing else grants trust.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

MAX_PENDING = 20


async def record_pending(
    session: AsyncSession,
    *,
    account: dict[str, Any],
    sender_id: str,
    display_name: str | None,
) -> None:
    sender_id = (sender_id or "").strip()
    if not sender_id:
        return
    count = (
        await session.execute(
            text(
                "SELECT count(*) FROM public.kemet_pending_contacts "
                "WHERE owner_id = :o"
            ),
            {"o": account["owner_id"]},
        )
    ).scalar_one()
    exists = (
        await session.execute(
            text(
                "SELECT 1 FROM public.kemet_pending_contacts "
                "WHERE connector_account_id = :a AND sender_id = :s"
            ),
            {"a": account["id"], "s": sender_id},
        )
    ).first()
    if not exists and count >= MAX_PENDING:
        return
    await session.execute(
        text(
            """
            INSERT INTO public.kemet_pending_contacts
                (owner_id, connector_account_id, provider, sender_id,
                 display_name)
            VALUES (:o, :a, :p, :s, :n)
            ON CONFLICT (connector_account_id, sender_id) DO UPDATE
            SET last_seen_at = now(),
                display_name = COALESCE(EXCLUDED.display_name,
                                        kemet_pending_contacts.display_name)
            """
        ),
        {
            "o": account["owner_id"],
            "a": account["id"],
            "p": account.get("provider") or "telegram",
            "s": sender_id,
            "n": (display_name or "").strip()[:120] or None,
        },
    )


async def list_pending(session: AsyncSession, owner_id: UUID) -> list[dict]:
    rows = (
        await session.execute(
            text(
                "SELECT id, provider, sender_id, display_name, last_seen_at "
                "FROM public.kemet_pending_contacts WHERE owner_id = :o "
                "ORDER BY last_seen_at DESC"
            ),
            {"o": owner_id},
        )
    ).mappings().all()
    return [
        {
            "id": str(r["id"]),
            "provider": r["provider"],
            "sender_id": r["sender_id"],
            "display_name": r["display_name"],
            "last_seen_at": r["last_seen_at"].isoformat() if r["last_seen_at"] else None,
        }
        for r in rows
    ]


async def confirm_pending(
    session: AsyncSession, owner_id: UUID, pending_id: UUID
) -> dict | None:
    row = (
        await session.execute(
            text(
                "SELECT * FROM public.kemet_pending_contacts "
                "WHERE id = :i AND owner_id = :o"
            ),
            {"i": pending_id, "o": owner_id},
        )
    ).mappings().first()
    if row is None:
        return None
    provider = row["provider"]
    name = row["display_name"] or row["sender_id"]
    # For WhatsApp the sender's own message is the opt-in and opens the
    # 24-hour window, measured from when it arrived.
    opt_in = row["last_seen_at"] if provider == "whatsapp" else None
    window = (
        row["last_seen_at"] + timedelta(hours=24) if provider == "whatsapp" else None
    )
    created = (
        await session.execute(
            text(
                """
                INSERT INTO public.kemet_trusted_recipients (
                    id, owner_id, connector_account_id, provider,
                    provider_recipient_id, display_name, verified_at,
                    whatsapp_opt_in_at, service_window_expires_at,
                    created_at, updated_at
                ) VALUES (
                    gen_random_uuid(), :o, :a, :p, :s, :n, NOW(),
                    :oi, :w, NOW(), NOW()
                )
                ON CONFLICT DO NOTHING
                RETURNING id
                """
            ),
            {
                "o": owner_id,
                "a": row["connector_account_id"],
                "p": provider,
                "s": row["sender_id"],
                "n": name[:120],
                "oi": opt_in,
                "w": window,
            },
        )
    ).first()
    await session.execute(
        text("DELETE FROM public.kemet_pending_contacts WHERE id = :i"),
        {"i": pending_id},
    )
    return {"recipient_id": str(created[0]) if created else None, "name": name}


async def dismiss_pending(
    session: AsyncSession, owner_id: UUID, pending_id: UUID
) -> bool:
    result = await session.execute(
        text(
            "DELETE FROM public.kemet_pending_contacts "
            "WHERE id = :i AND owner_id = :o"
        ),
        {"i": pending_id, "o": owner_id},
    )
    return result.rowcount > 0

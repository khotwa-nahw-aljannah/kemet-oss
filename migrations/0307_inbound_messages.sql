-- migrations/0307_inbound_messages.sql
-- Inbound provider messages, so a conversation can show what arrived and
-- the 24-hour WhatsApp service window is visible in the app.
-- PostgreSQL 13+
-- Safe to execute repeatedly.

BEGIN;

SELECT pg_advisory_xact_lock(hashtext('kemet:migration:0307'));

CREATE TABLE IF NOT EXISTS public.kemet_inbound_messages (
    id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id              UUID NOT NULL,
    connector_account_id  UUID NOT NULL,
    recipient_id          UUID NOT NULL,
    provider              TEXT NOT NULL,
    provider_message_id   TEXT NOT NULL,
    message_kind          TEXT NOT NULL DEFAULT 'text',
    body                  TEXT,
    provider_event_at     TIMESTAMPTZ,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS kemet_inbound_messages_provider_uq
    ON public.kemet_inbound_messages (connector_account_id, provider_message_id);

CREATE INDEX IF NOT EXISTS kemet_inbound_messages_conversation_idx
    ON public.kemet_inbound_messages
        (owner_id, recipient_id, created_at DESC, id DESC);

COMMIT;

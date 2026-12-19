-- migrations/0313_connections.sql
-- Provider credentials saved from the settings screen (encrypted), the
-- result of the last "try" check, a worker heartbeat for the status panel,
-- and unknown senders waiting for the owner to confirm them.
-- PostgreSQL 13+
-- Safe to execute repeatedly.

BEGIN;

SELECT pg_advisory_xact_lock(hashtext('kemet:migration:0313'));

CREATE TABLE IF NOT EXISTS public.kemet_provider_credentials (
    owner_id    UUID NOT NULL
                    REFERENCES public.kemet_users(id) ON DELETE CASCADE,
    provider    TEXT NOT NULL CHECK (provider IN ('telegram', 'whatsapp')),
    field       TEXT NOT NULL,
    value_enc   TEXT NOT NULL,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (owner_id, provider, field)
);

CREATE TABLE IF NOT EXISTS public.kemet_provider_status (
    owner_id    UUID NOT NULL
                    REFERENCES public.kemet_users(id) ON DELETE CASCADE,
    provider    TEXT NOT NULL CHECK (provider IN ('telegram', 'whatsapp')),
    ok          BOOLEAN NOT NULL,
    detail      TEXT,
    checked_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (owner_id, provider)
);

CREATE TABLE IF NOT EXISTS public.kemet_worker_heartbeat (
    id       INTEGER PRIMARY KEY CHECK (id = 1),
    beat_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.kemet_pending_contacts (
    id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id              UUID NOT NULL,
    connector_account_id  UUID NOT NULL,
    provider              TEXT NOT NULL,
    sender_id             TEXT NOT NULL,
    display_name          TEXT,
    first_seen_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS kemet_pending_contacts_uq
    ON public.kemet_pending_contacts (connector_account_id, sender_id);

COMMIT;

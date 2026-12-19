-- migrations/0311_rings.sql
-- "Rings": a spoken alert sent as a voice note, repeated at a short
-- interval until the person replies, with a hard cap on repeats.
-- Starting a ring is the owner's one explicit approval; each repeat is an
-- ordinary outbox draft that is approved under that single approval.
-- PostgreSQL 13+
-- Safe to execute repeatedly.

BEGIN;

SELECT pg_advisory_xact_lock(hashtext('kemet:migration:0311'));

CREATE TABLE IF NOT EXISTS public.kemet_rings (
    id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id              UUID NOT NULL
                              REFERENCES public.kemet_users(id)
                              ON DELETE CASCADE,
    recipient_id          UUID NOT NULL
                              REFERENCES public.kemet_trusted_recipients(id)
                              ON DELETE CASCADE,
    connector_account_id  UUID NOT NULL,
    provider              TEXT NOT NULL
                              CHECK (provider IN ('telegram', 'whatsapp')),
    message               TEXT NOT NULL
                              CHECK (length(message) BETWEEN 1 AND 500),
    media_id              UUID REFERENCES public.kemet_media_files(id),
    interval_minutes      INTEGER NOT NULL
                              CHECK (interval_minutes BETWEEN 2 AND 60),
    max_repeats           INTEGER NOT NULL
                              CHECK (max_repeats BETWEEN 1 AND 10),
    sent_count            INTEGER NOT NULL DEFAULT 0,
    status                TEXT NOT NULL DEFAULT 'active'
                              CHECK (status IN
                                  ('active', 'answered', 'exhausted',
                                   'cancelled', 'failed')),
    started_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    next_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    ended_at              TIMESTAMPTZ,
    last_error            TEXT,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- At most one live ring per recipient.
CREATE UNIQUE INDEX IF NOT EXISTS kemet_rings_one_active_uq
    ON public.kemet_rings (recipient_id)
    WHERE status = 'active';

CREATE INDEX IF NOT EXISTS kemet_rings_due_idx
    ON public.kemet_rings (next_at)
    WHERE status = 'active';

COMMIT;

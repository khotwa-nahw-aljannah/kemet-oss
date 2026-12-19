-- migrations/0308_reminders.sql
-- Reminders: a message to put in front of the owner for approval at a set
-- time, once or on a repeat. A due reminder becomes a normal outbox draft,
-- so nothing is sent without the owner's approval.
-- PostgreSQL 13+
-- Safe to execute repeatedly.

BEGIN;

SELECT pg_advisory_xact_lock(hashtext('kemet:migration:0308'));

CREATE TABLE IF NOT EXISTS public.kemet_reminders (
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
                              CHECK (length(message) BETWEEN 1 AND 4000),
    timezone              TEXT NOT NULL DEFAULT 'Africa/Cairo',
    -- Wall-clock start in `timezone`. Daily and weekly repeat at this time
    -- of day; weekly also keeps this weekday.
    anchor_local          TIMESTAMP NOT NULL,
    recurrence_kind       TEXT NOT NULL
                              CHECK (recurrence_kind IN
                                  ('once', 'daily', 'weekly', 'interval')),
    interval_minutes      INTEGER
                              CHECK (interval_minutes IS NULL
                                  OR interval_minutes BETWEEN 5 AND 525600),
    enabled               BOOLEAN NOT NULL DEFAULT TRUE,
    next_fire_at          TIMESTAMPTZ,
    last_fired_at         TIMESTAMPTZ,
    fire_count            INTEGER NOT NULL DEFAULT 0,
    last_error            TEXT,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at            TIMESTAMPTZ,

    CONSTRAINT kemet_reminders_interval_ck
        CHECK ((recurrence_kind = 'interval') = (interval_minutes IS NOT NULL))
);

CREATE INDEX IF NOT EXISTS kemet_reminders_due_idx
    ON public.kemet_reminders (next_fire_at)
    WHERE enabled AND deleted_at IS NULL AND next_fire_at IS NOT NULL;

CREATE INDEX IF NOT EXISTS kemet_reminders_owner_idx
    ON public.kemet_reminders (owner_id, created_at DESC)
    WHERE deleted_at IS NULL;

COMMIT;

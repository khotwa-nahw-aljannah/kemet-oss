-- migrations/0314_briefing.sql
-- The morning briefing push. Off by default: a row only exists once the
-- owner turns it on from the app.
-- PostgreSQL 13+
-- Safe to execute repeatedly.

BEGIN;

SELECT pg_advisory_xact_lock(hashtext('kemet:migration:0314'));

CREATE TABLE IF NOT EXISTS public.kemet_briefing_settings (
    owner_id      UUID PRIMARY KEY
                      REFERENCES public.kemet_users(id) ON DELETE CASCADE,
    enabled       BOOLEAN NOT NULL DEFAULT FALSE,
    recipient_id  UUID,
    at_local      TIME NOT NULL DEFAULT '07:30',
    timezone      TEXT NOT NULL DEFAULT 'Africa/Cairo',
    last_sent_on  DATE,
    last_error    TEXT,
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMIT;

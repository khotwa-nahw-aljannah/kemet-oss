-- migrations/0331_study_followups.sql
-- One review message per topic per student, at most one a day, with a switch
-- the student can turn off. Additive.
--
-- The memory row is keyed by a hash and holds no address. Sending a message
-- needs the address, so it lives in its own table: the hash, the channel,
-- the recipient and the account, nothing else. Written whenever a question
-- is recorded, and read only by the sending path.
-- PostgreSQL 13+
-- Safe to execute repeatedly.

BEGIN;

SELECT pg_advisory_xact_lock(hashtext('kemet:migration:0331'));

ALTER TABLE public.kemet_student_memory
    ADD COLUMN IF NOT EXISTS followups_off BOOLEAN NOT NULL DEFAULT false;

CREATE TABLE IF NOT EXISTS public.kemet_student_addresses (
    student_key TEXT PRIMARY KEY,
    channel     TEXT NOT NULL
                    CHECK (channel IN ('whatsapp', 'telegram', 'app')),
    recipient   TEXT NOT NULL,
    -- Who the draft is written for, so a message can be queued later.
    owner_id             UUID,
    connector_account_id UUID
);

CREATE TABLE IF NOT EXISTS public.kemet_study_followups (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    student_key TEXT NOT NULL,
    topic       TEXT NOT NULL,
    sent_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- The constraint is what stops a second message about the same topic.
    UNIQUE (student_key, topic)
);

CREATE INDEX IF NOT EXISTS kemet_study_followups_day_idx
    ON public.kemet_study_followups (student_key, sent_at DESC);

COMMIT;

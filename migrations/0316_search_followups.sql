-- migrations/0316_search_followups.sql
-- A search that is still going when the reply has to go out.
--
-- He asked for the search to keep going instead of giving up, so the reply
-- says "لسه بدور" and the rest of the work is picked up here: one row per
-- unfinished search, holding the question, the person to answer, and the
-- exact point in the phrasing/provider plan where the reply stopped.
-- PostgreSQL 13+
-- Safe to execute repeatedly.

BEGIN;

SELECT pg_advisory_xact_lock(hashtext('kemet:migration:0316'));

CREATE TABLE IF NOT EXISTS public.kemet_search_followups (
    id                    UUID PRIMARY KEY,
    owner_id              UUID NOT NULL REFERENCES public.kemet_users(id) ON DELETE CASCADE,
    connector_account_id  UUID NOT NULL,
    recipient_id          UUID NOT NULL,
    provider              TEXT NOT NULL,
    question              TEXT NOT NULL,
    -- [variant_index, provider_index] in web_search's plan, or NULL for the
    -- start of the plan.
    cursor                JSONB,
    round_no              INTEGER NOT NULL DEFAULT 1,
    attempts_used         INTEGER NOT NULL DEFAULT 0,
    status                TEXT NOT NULL DEFAULT 'pending',
    due_at                TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_error            TEXT,
    completed_at          TIMESTAMPTZ,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT kemet_search_followups_status_check
        CHECK (status IN ('pending', 'running', 'done', 'failed'))
);

CREATE INDEX IF NOT EXISTS kemet_search_followups_due_idx
    ON public.kemet_search_followups (due_at)
    WHERE status = 'pending';

CREATE INDEX IF NOT EXISTS kemet_search_followups_owner_idx
    ON public.kemet_search_followups (owner_id, created_at DESC);

COMMIT;

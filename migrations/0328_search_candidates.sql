-- migrations/0328_search_candidates.sql
-- The pages a search returned, kept so a ranking can be judged.
--
-- sourcing.rank() picks which page answers, and until now nothing kept the
-- pages it chose between: they lived for one turn and were gone, so a change
-- to the ranking could only be tested against pages someone invented. One row
-- per candidate the search returned; the writer keeps the newest few per
-- question and drops the rest.
-- PostgreSQL 13+
-- Safe to execute repeatedly.

BEGIN;

SELECT pg_advisory_xact_lock(hashtext('kemet:migration:0328'));

CREATE TABLE IF NOT EXISTS public.kemet_search_candidates (
    id          BIGSERIAL PRIMARY KEY,
    owner_id    UUID NOT NULL REFERENCES public.kemet_users(id) ON DELETE CASCADE,
    question    TEXT NOT NULL,
    url         TEXT NOT NULL,
    title       TEXT NOT NULL DEFAULT '',
    snippet     TEXT NOT NULL DEFAULT '',
    provider    TEXT NOT NULL DEFAULT '',
    -- The sentence the reply was allowed to use: empty when the page came
    -- back but did not answer the question.
    sentence    TEXT NOT NULL DEFAULT '',
    accepted    BOOLEAN NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS kemet_search_candidates_owner_question_idx
    ON public.kemet_search_candidates (owner_id, question, id DESC);

COMMIT;

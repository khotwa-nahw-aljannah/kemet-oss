-- migrations/0329_student_memory.sql
-- Student memory: what one student asked before, so a follow-up question
-- builds on the last answer instead of starting from nothing.
-- Additive. The answer path is not changed: nothing here is read while a
-- bank item is chosen.
-- PostgreSQL 13+
-- Safe to execute repeatedly.

BEGIN;

SELECT pg_advisory_xact_lock(hashtext('kemet:migration:0329'));

CREATE TABLE IF NOT EXISTS public.kemet_student_memory (
    student_key  TEXT PRIMARY KEY,
    channel      TEXT NOT NULL
                     CHECK (channel IN ('whatsapp', 'telegram', 'app')),
    topics       JSONB NOT NULL DEFAULT '{}'::jsonb,
    recent       JSONB NOT NULL DEFAULT '[]'::jsonb,
    detail_pref  TEXT NOT NULL DEFAULT 'normal'
                     CHECK (detail_pref IN ('short', 'normal', 'long')),
    asked_count  INTEGER NOT NULL DEFAULT 0 CHECK (asked_count >= 0),
    first_seen   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS kemet_student_memory_updated_idx
    ON public.kemet_student_memory (updated_at DESC);

COMMIT;

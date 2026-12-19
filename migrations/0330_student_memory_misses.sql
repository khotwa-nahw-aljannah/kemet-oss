-- migrations/0330_student_memory_misses.sql
-- A question the banks could not answer, remembered per student, so the
-- next time it is asked the reply can say it was asked before instead of
-- starting over. Additive: one nullable-free column with a default.
-- PostgreSQL 13+
-- Safe to execute repeatedly.

BEGIN;

SELECT pg_advisory_xact_lock(hashtext('kemet:migration:0330'));

ALTER TABLE public.kemet_student_memory
    ADD COLUMN IF NOT EXISTS misses JSONB NOT NULL DEFAULT '{}'::jsonb;

COMMIT;

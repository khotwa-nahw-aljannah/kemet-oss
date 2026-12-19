-- migrations/0312_voice_transcripts.sql
-- Transcript of an inbound voice note, kept on the message.
-- transcript_status: ok | no_key | too_big | too_long | failed
-- PostgreSQL 13+
-- Safe to execute repeatedly.

BEGIN;

SELECT pg_advisory_xact_lock(hashtext('kemet:migration:0312'));

ALTER TABLE public.kemet_inbound_messages
    ADD COLUMN IF NOT EXISTS transcript        TEXT,
    ADD COLUMN IF NOT EXISTS transcript_status TEXT;

COMMIT;

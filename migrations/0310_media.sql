-- migrations/0310_media.sql
-- Media: files that a draft can carry, and what arrived on inbound.
-- Additive. The outbox state machine is not changed; only the list of
-- message kinds it accepts grows.
-- PostgreSQL 13+
-- Safe to execute repeatedly.

BEGIN;

SELECT pg_advisory_xact_lock(hashtext('kemet:migration:0310'));

CREATE TABLE IF NOT EXISTS public.kemet_media_files (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id      UUID NOT NULL
                      REFERENCES public.kemet_users(id)
                      ON DELETE CASCADE,
    kind          TEXT NOT NULL
                      CHECK (kind IN ('image', 'document', 'audio', 'voice')),
    filename      TEXT NOT NULL,
    mime_type     TEXT NOT NULL,
    byte_size     BIGINT NOT NULL CHECK (byte_size > 0),
    sha256        TEXT NOT NULL,
    storage_name  TEXT NOT NULL,
    source        TEXT NOT NULL DEFAULT 'upload',
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS kemet_media_files_owner_idx
    ON public.kemet_media_files (owner_id, created_at DESC);

ALTER TABLE public.kemet_connector_outbox
    DROP CONSTRAINT IF EXISTS kemet_connector_outbox_message_kind_check;

ALTER TABLE public.kemet_connector_outbox
    ADD CONSTRAINT kemet_connector_outbox_message_kind_check
    CHECK (message_kind IN
        ('text', 'template', 'image', 'document', 'audio', 'voice'));

ALTER TABLE public.kemet_inbound_messages
    ADD COLUMN IF NOT EXISTS media_mime        TEXT,
    ADD COLUMN IF NOT EXISTS media_size        BIGINT,
    ADD COLUMN IF NOT EXISTS media_filename    TEXT,
    ADD COLUMN IF NOT EXISTS provider_media_id TEXT;

COMMIT;

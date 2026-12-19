-- migrations/0309_user_settings.sql
-- Per-owner settings edited from the app, starting with the brain's model
-- endpoint. The API key is stored encrypted (see app/secret_box.py) and the
-- API never returns it.
-- PostgreSQL 13+
-- Safe to execute repeatedly.

BEGIN;

SELECT pg_advisory_xact_lock(hashtext('kemet:migration:0309'));

CREATE TABLE IF NOT EXISTS public.kemet_user_settings (
    owner_id         UUID PRIMARY KEY
                         REFERENCES public.kemet_users(id)
                         ON DELETE CASCADE,
    llm_base_url     TEXT,
    llm_model        TEXT,
    llm_api_key_enc  TEXT,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMIT;

-- migrations/0340_person_settings_pg.sql
-- Per-owner choices that used to live in a SQLite file on the container disk:
-- theme, language and reply style. A container file is wiped on every deploy,
-- so the choice has to live in the database that has a volume.
-- PostgreSQL 13+
-- Safe to execute repeatedly.

BEGIN;

SELECT pg_advisory_xact_lock(hashtext('kemet:migration:0340'));

CREATE TABLE IF NOT EXISTS public.kemet_person_settings (
    owner_id       UUID PRIMARY KEY
                       REFERENCES public.kemet_users(id)
                       ON DELETE CASCADE,
    language       TEXT NOT NULL DEFAULT 'ar',
    palette        TEXT NOT NULL DEFAULT 'cleopatra_royal',
    mode           TEXT NOT NULL DEFAULT 'dark',
    pinned         BOOLEAN NOT NULL DEFAULT FALSE,
    last_language  TEXT NOT NULL DEFAULT '',
    style          TEXT NOT NULL DEFAULT 'kemet',
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMIT;

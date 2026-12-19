-- Companion state, additive only. Nothing reads this table while
-- KEMET_COMPANION is off, and no existing table or column is touched.
CREATE TABLE IF NOT EXISTS kemet_companion_state (
    person_key      TEXT PRIMARY KEY,
    owner_id        UUID NOT NULL REFERENCES public.kemet_users(id) ON DELETE CASCADE,
    valence         REAL NOT NULL DEFAULT 0.6,
    energy          REAL NOT NULL DEFAULT 0.5,
    closeness       REAL NOT NULL DEFAULT 0.3,
    tension         REAL NOT NULL DEFAULT 0.1,
    trust           REAL NOT NULL DEFAULT 0.5,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS kemet_companion_events (
    id                  BIGSERIAL PRIMARY KEY,
    person_key          TEXT NOT NULL,
    kind                TEXT NOT NULL,
    source_message_id   TEXT NOT NULL,
    at                  TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (person_key, kind, source_message_id)
);

CREATE INDEX IF NOT EXISTS kemet_companion_events_person_idx
    ON kemet_companion_events (person_key, at DESC);

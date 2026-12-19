-- migrations/0315_unified_channels.sql
-- One conversation per person across the app, WhatsApp and Telegram:
-- a person id on every trusted recipient, and one "turn" row per question
-- so a question asked on any surface is answered once and delivered on all
-- of the person's channels.
-- PostgreSQL 13+
-- Safe to execute repeatedly.

BEGIN;

SELECT pg_advisory_xact_lock(hashtext('kemet:migration:0315'));

-- Which person a recipient row belongs to. NULL means "this row is its own
-- person", so every existing recipient keeps an isolated conversation and
-- nothing changes until the owner's own channels are linked.
ALTER TABLE public.kemet_trusted_recipients
    ADD COLUMN IF NOT EXISTS person_id UUID;

CREATE INDEX IF NOT EXISTS kemet_trusted_recipients_person_idx
    ON public.kemet_trusted_recipients (owner_id, person_id)
    WHERE revoked_at IS NULL;

-- One question, whichever surface it arrived on. The unique index makes the
-- same text from the same person inside one dedupe window a single turn, so
-- a question sent on WhatsApp and Telegram at the same time is answered
-- once instead of twice.
CREATE TABLE IF NOT EXISTS public.kemet_turns (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id        UUID NOT NULL
                        REFERENCES public.kemet_users(id)
                        ON DELETE CASCADE,
    person_id       UUID NOT NULL,
    text            TEXT NOT NULL,
    text_key        TEXT NOT NULL,
    first_provider  TEXT NOT NULL,
    dedupe_bucket   TIMESTAMPTZ NOT NULL,
    status          TEXT NOT NULL DEFAULT 'open'
                        CHECK (status IN ('open', 'answered', 'failed')),
    reply_text      TEXT,
    delivery_note   JSONB,
    answered_at     TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS kemet_turns_dedupe_uq
    ON public.kemet_turns (owner_id, person_id, text_key, dedupe_bucket);

CREATE INDEX IF NOT EXISTS kemet_turns_person_idx
    ON public.kemet_turns (owner_id, person_id, created_at DESC);

ALTER TABLE public.kemet_inbound_messages
    ADD COLUMN IF NOT EXISTS turn_id UUID;

CREATE INDEX IF NOT EXISTS kemet_inbound_messages_turn_idx
    ON public.kemet_inbound_messages (turn_id);

ALTER TABLE public.kemet_connector_outbox
    ADD COLUMN IF NOT EXISTS turn_id UUID;

CREATE INDEX IF NOT EXISTS kemet_connector_outbox_turn_idx
    ON public.kemet_connector_outbox (turn_id);

COMMIT;

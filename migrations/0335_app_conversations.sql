-- App conversations, additive only.
--
-- The channel tables constrain provider to telegram and whatsapp, and
-- widening a CHECK on a live table is a change to an existing table. So a
-- conversation that starts inside the app gets its own pair of tables
-- instead: nothing existing is altered, renamed or dropped, and a reader
-- that only knows the channel tables sees exactly what it saw before.
CREATE TABLE IF NOT EXISTS kemet_app_conversations (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id    UUID NOT NULL REFERENCES public.kemet_users(id) ON DELETE CASCADE,
    title       TEXT NOT NULL DEFAULT '',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS kemet_app_conversations_owner_idx
    ON kemet_app_conversations (owner_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS kemet_app_messages (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id     UUID NOT NULL
                            REFERENCES kemet_app_conversations(id) ON DELETE CASCADE,
    owner_id            UUID NOT NULL REFERENCES public.kemet_users(id) ON DELETE CASCADE,
    direction           TEXT NOT NULL CHECK (direction IN ('inbound', 'outbound')),
    body                TEXT NOT NULL,
    -- An outbound reply is written as a draft and only becomes approved
    -- when the owner says so; inbound messages arrive approved.
    status              TEXT NOT NULL DEFAULT 'approved'
                            CHECK (status IN ('draft', 'approved')),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS kemet_app_messages_thread_idx
    ON kemet_app_messages (conversation_id, created_at);

-- Initiative state, additive only. One row per owner records what KEMET
-- already started on its own, so the daily cap and the gap between
-- suggestions survive a restart. Nothing existing is touched, and nothing
-- reads this table until the initiative worker is registered.
CREATE TABLE IF NOT EXISTS kemet_initiative_state (
    owner_id        UUID PRIMARY KEY REFERENCES public.kemet_users(id) ON DELETE CASCADE,
    sent_on         DATE NOT NULL,
    sent_count      INTEGER NOT NULL DEFAULT 0,
    last_sent_at    TIMESTAMPTZ,
    recent_texts    JSONB NOT NULL DEFAULT '[]'::jsonb,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

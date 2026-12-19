-- A parked row is one the provider told us to wait on: nothing was sent and
-- the row stays queued. Two things were missing. Nothing counted how many
-- times the same row had been parked, so a sustained 429 could park one
-- message for ever with no ceiling; and nothing listed parked rows, so they
-- were invisible between the log line and the next attempt.
ALTER TABLE public.kemet_connector_outbox
    ADD COLUMN IF NOT EXISTS defer_count INTEGER NOT NULL DEFAULT 0;

CREATE INDEX IF NOT EXISTS kemet_connector_outbox_parked_idx
    ON public.kemet_connector_outbox (owner_id, next_attempt_at)
    WHERE status = 'queued';

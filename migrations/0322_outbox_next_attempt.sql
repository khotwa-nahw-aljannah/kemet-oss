-- A send the provider asked us to hold must not park the delivery loop.
-- The loop runs inside the web process, so a long Retry-After is parked on
-- the row instead of slept: next_attempt_at says when it may be claimed
-- again, and NULL means immediately.
ALTER TABLE public.kemet_connector_outbox
    ADD COLUMN IF NOT EXISTS next_attempt_at timestamp with time zone;

COMMENT ON COLUMN public.kemet_connector_outbox.next_attempt_at IS
    'Earliest time a requeued row may be claimed again; NULL means now.';

CREATE INDEX IF NOT EXISTS kemet_outbox_next_attempt_idx
    ON public.kemet_connector_outbox (next_attempt_at)
    WHERE next_attempt_at IS NOT NULL;

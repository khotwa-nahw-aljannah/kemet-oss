-- 0306_webhook_provider_event_at.sql
--
-- Keep the time the provider says the status happened.
--
-- A status that arrives before we know the provider message id cannot be
-- matched yet; it is stored and replayed later. Without the provider's own
-- timestamp on the stored event, the replayed delivery event would be stamped
-- with the replay time instead of the time the status actually happened.
--
-- Safe to execute repeatedly.

BEGIN;

ALTER TABLE public.kemet_connector_webhook_events
    ADD COLUMN IF NOT EXISTS provider_event_at TIMESTAMPTZ;

COMMIT;

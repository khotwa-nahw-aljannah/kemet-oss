-- 0302_connector_schema_gaps.sql
--
-- Columns the connector/outbox code writes but 0298 never creates.
--
-- A fresh install cannot send, claim, reconcile or record a webhook without
-- these: every one of them appears in an INSERT column list or an UPDATE SET
-- clause in app/outbox_worker.py, app/outbox_repository.py,
-- app/delivery_reconciliation.py or app/whatsapp_webhook.py.
--
-- Where the code's name duplicates a column 0298 already has (created_at next
-- to received_at/checked_at, reconciliation_result next to result, evidence
-- next to details), both are kept: 0298's columns stay authoritative for the
-- migration-time data and the code keeps its own name. Collapsing the pairs is
-- a separate decision, not something to guess at here.

BEGIN;

-- Outbox claim + outcome bookkeeping.
ALTER TABLE public.kemet_connector_outbox
    ADD COLUMN IF NOT EXISTS claim_token TEXT,
    ADD COLUMN IF NOT EXISTS last_delivery_error_code TEXT,
    ADD COLUMN IF NOT EXISTS outcome_recorded_at TIMESTAMPTZ;

-- Delivery events: the worker stores the raw provider payload and orders by
-- created_at (app/outbox_repository.py::list_delivery_events).
ALTER TABLE public.kemet_delivery_events
    ADD COLUMN IF NOT EXISTS event_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT now();

-- Reconciliations: the result of the reconciliation and the evidence behind it.
ALTER TABLE public.kemet_delivery_reconciliations
    ADD COLUMN IF NOT EXISTS reconciliation_result TEXT,
    ADD COLUMN IF NOT EXISTS reason TEXT,
    ADD COLUMN IF NOT EXISTS evidence JSONB,
    ADD COLUMN IF NOT EXISTS evidence_digest TEXT,
    ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT now();

-- Webhook events: what the event was and which provider message it refers to.
ALTER TABLE public.kemet_connector_webhook_events
    ADD COLUMN IF NOT EXISTS event_type TEXT,
    ADD COLUMN IF NOT EXISTS payload_digest TEXT,
    ADD COLUMN IF NOT EXISTS provider_message_id TEXT;

COMMIT;

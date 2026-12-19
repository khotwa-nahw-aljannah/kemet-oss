-- 0301_outbox_claim_column.sql
--
-- app/outbox_worker.py claims a message by setting claimed_at = now() and
-- releases it by setting claimed_at = NULL; app/outbox_repository.py and
-- app/delivery_reconciliation.py do the same. 0298 never creates the column
-- (it defines lease_owner/lease_until instead), so every claim query fails
-- with "column claimed_at does not exist" on a real database.

BEGIN;

ALTER TABLE public.kemet_connector_outbox
    ADD COLUMN IF NOT EXISTS claimed_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS kemet_outbox_claimed_at_idx
    ON public.kemet_connector_outbox(claimed_at)
    WHERE claimed_at IS NOT NULL;

COMMIT;

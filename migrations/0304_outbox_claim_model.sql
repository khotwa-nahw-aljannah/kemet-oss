-- 0304_outbox_claim_model.sql
--
-- Drop the lease_owner/lease_until requirement on status = 'sending'.
--
-- app/outbox_worker.py claims a message with claimed_at = now() and
-- claim_token, and treats a claim older than three minutes as stale; it never
-- sets lease_owner/lease_until. 0298's kemet_outbox_sending_lease_ck requires
-- both columns whenever status = 'sending', so every real claim fails the
-- check. The columns stay in place (unused by the outbox) so nothing that
-- reads them breaks; the constraint is what has to go.

BEGIN;

ALTER TABLE public.kemet_connector_outbox
    DROP CONSTRAINT IF EXISTS kemet_outbox_sending_lease_ck;

COMMIT;

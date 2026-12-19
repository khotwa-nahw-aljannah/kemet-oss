-- 0305_outbox_manual_review_state.sql
--
-- Allow the manual-review state the code already writes.
--
-- app/outbox_repository.py::mark_manual_review sets both status and
-- delivery_outcome to 'manual_review' when the recorded delivery evidence
-- contradicts itself, or when the provider's message id does not match the
-- one on the message. 0303 does not list that value, so the update fails
-- with a check violation and the message stays in 'uncertain' with no
-- record that a person has to look at it.
--
-- Safe to execute repeatedly.

BEGIN;

DO $$
DECLARE
    con RECORD;
BEGIN
    FOR con IN
        SELECT conname
        FROM pg_constraint
        WHERE conrelid = 'public.kemet_connector_outbox'::regclass
          AND contype = 'c'
          AND pg_get_constraintdef(oid) LIKE '%delivery_outcome%'
    LOOP
        EXECUTE format(
            'ALTER TABLE public.kemet_connector_outbox DROP CONSTRAINT %I',
            con.conname
        );
    END LOOP;

    FOR con IN
        SELECT conname
        FROM pg_constraint
        WHERE conrelid = 'public.kemet_connector_outbox'::regclass
          AND contype = 'c'
          AND pg_get_constraintdef(oid) LIKE '%status%'
          AND pg_get_constraintdef(oid) LIKE '%draft%'
    LOOP
        EXECUTE format(
            'ALTER TABLE public.kemet_connector_outbox DROP CONSTRAINT %I',
            con.conname
        );
    END LOOP;
END $$;

ALTER TABLE public.kemet_connector_outbox
    ADD CONSTRAINT kemet_outbox_status_check
        CHECK (status IN (
            'draft',
            'approved',
            'queued',
            'sending',
            'sent',
            'delivered',
            'read',
            'failed',
            'uncertain',
            'cancelled',
            'manual_review'
        ));

ALTER TABLE public.kemet_connector_outbox
    ADD CONSTRAINT kemet_outbox_delivery_outcome_check
        CHECK (delivery_outcome IN (
            'pending',
            'confirmed',
            'rejected',
            'uncertain',
            'sent',
            'delivered',
            'read',
            'failed',
            'manual_review'
        ));

COMMIT;

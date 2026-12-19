-- 0303_outbox_outcome_values.sql
--
-- Widen the outbox status and delivery_outcome checks to the provider-level
-- values the reconciliation path records.
--
-- app/delivery_reconciliation.py::_apply_confirmed sets both status and
-- delivery_outcome to the provider's terminal status: 'delivered', 'sent',
-- 'read' or 'failed'. 0298 only allows draft/approved/queued/sending/sent/
-- failed/uncertain/cancelled in status and pending/confirmed/rejected/
-- uncertain in delivery_outcome, so recording a WhatsApp "delivered" or "read"
-- receipt fails with a check violation.

BEGIN;

DO $$
DECLARE
    con RECORD;
    status_def text;
    outcome_def text;
BEGIN
    -- Re-run guard.  A later migration may already have widened these checks
    -- (0305 adds the manual-review state).  Rebuilding them from this file
    -- would narrow the constraint again and fail on any row that already uses
    -- a value this file does not list, so leave a widened pair alone.
    SELECT pg_get_constraintdef(c.oid) INTO status_def
      FROM pg_constraint c
     WHERE c.conrelid = 'public.kemet_connector_outbox'::regclass
       AND c.conname = 'kemet_outbox_status_check';

    SELECT pg_get_constraintdef(c.oid) INTO outcome_def
      FROM pg_constraint c
     WHERE c.conrelid = 'public.kemet_connector_outbox'::regclass
       AND c.conname = 'kemet_outbox_delivery_outcome_check';

    IF status_def IS NOT NULL AND position('delivered' in status_def) > 0
       AND outcome_def IS NOT NULL AND position('delivered' in outcome_def) > 0
    THEN
        RETURN;
    END IF;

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
                'cancelled'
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
                'failed'
            ));
END $$;

COMMIT;

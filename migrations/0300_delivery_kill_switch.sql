-- 0300_delivery_kill_switch.sql
--
-- Single-row delivery kill switch.
--
-- app/outbox_repository.py::get_safety_lock() reads
-- (id, locked, reason, locked_at) for id = 1 and fails closed when the row
-- is missing, and the outbox worker calls it before every send
-- (app/outbox_worker.py::_send). No earlier migration created that table:
-- 0298 only creates kemet_delivery_safety, which is keyed by outbox_id and
-- records per-message terminal states. Without this table every send raises
-- "column id does not exist" against a real database.
--
-- Runs after 0298/0299 because it depends on nothing but must exist before
-- any outbox row is delivered.

BEGIN;

CREATE TABLE IF NOT EXISTS public.kemet_delivery_kill_switch (
    id          SMALLINT PRIMARY KEY DEFAULT 1,
    locked      BOOLEAN NOT NULL DEFAULT false,
    reason      TEXT,
    locked_at   TIMESTAMPTZ,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT kemet_delivery_kill_switch_single_row
        CHECK (id = 1)
);

INSERT INTO public.kemet_delivery_kill_switch (id, locked)
VALUES (1, false)
ON CONFLICT (id) DO NOTHING;

COMMIT;

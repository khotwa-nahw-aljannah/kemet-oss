-- How long each stage of a turn took.
--
-- Measurement only: nothing reads this to make a decision yet. The point is
-- that the numbers exist before anything is tuned, per stage, so a slow reply
-- can be attributed instead of guessed at.
BEGIN;

CREATE TABLE IF NOT EXISTS public.kemet_turn_timings (
    turn_id     UUID PRIMARY KEY
                REFERENCES public.kemet_turns (id) ON DELETE CASCADE,
    queue_ms    DOUBLE PRECISION,
    db_ms       DOUBLE PRECISION,
    search_ms   DOUBLE PRECISION,
    model_ms    DOUBLE PRECISION,
    delivery_ms DOUBLE PRECISION,
    total_ms    DOUBLE PRECISION,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS kemet_turn_timings_recorded_idx
    ON public.kemet_turn_timings (recorded_at DESC);

COMMIT;

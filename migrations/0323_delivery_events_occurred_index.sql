-- The delivery counter reads one owner's events inside a time window.
-- Without this index that is a full scan on every call, and the call runs
-- on the same process that sends the replies.
CREATE INDEX IF NOT EXISTS kemet_delivery_events_owner_occurred_idx
    ON public.kemet_delivery_events (owner_id, occurred_at DESC);

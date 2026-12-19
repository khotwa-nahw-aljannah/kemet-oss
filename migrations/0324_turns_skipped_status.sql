-- A turn the model deliberately left unanswered is finished, not failed.
-- The check was written before that path existed, so recording 'skipped'
-- raised, the close fell back to 'failed', and that is the state that both
-- poisons the first-send-failure counter and leaves a provider retry with
-- nothing saying the inbound was already handled.
ALTER TABLE public.kemet_turns
    DROP CONSTRAINT IF EXISTS kemet_turns_status_check;

ALTER TABLE public.kemet_turns
    ADD CONSTRAINT kemet_turns_status_check
    CHECK (status IN ('open', 'answered', 'failed', 'skipped'));

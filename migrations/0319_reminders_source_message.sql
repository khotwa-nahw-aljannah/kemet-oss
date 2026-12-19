-- One reminder per inbound message.
--
-- The reminder is created before the reply draft, so a turn that dies
-- between the two statements is retried by the provider and used to create
-- the reminder a second time. That is a double action, not a duplicate
-- record: he gets reminded twice for one request. The column carries the
-- message the reminder came from, and the unique index makes the second
-- insert a no-op.
ALTER TABLE public.kemet_reminders
    ADD COLUMN IF NOT EXISTS source_message_id TEXT;

CREATE UNIQUE INDEX IF NOT EXISTS kemet_reminders_source_message_uidx
    ON public.kemet_reminders (owner_id, source_message_id)
    WHERE source_message_id IS NOT NULL;

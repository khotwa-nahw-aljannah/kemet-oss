-- Duplicate reminders can only exist from before the unique index existed,
-- and a deploy that met one would fail to build the index and never boot.
--
-- This file runs BEFORE 0319 on purpose. 0319 creates the column and the
-- unique index; if duplicates are present when it runs, the index fails, the
-- migration runner stops at the first failure, and a dedupe listed after it
-- would never be reached. So this file stands on its own: it makes sure the
-- column exists, removes the copies keeping the earliest reminder for each
-- message, and only then builds the index. 0319 that follows is a no-op.
ALTER TABLE public.kemet_reminders
    ADD COLUMN IF NOT EXISTS source_message_id TEXT;

DELETE FROM public.kemet_reminders a
USING public.kemet_reminders b
WHERE a.owner_id = b.owner_id
  AND a.source_message_id IS NOT NULL
  AND a.source_message_id = b.source_message_id
  AND (a.created_at, a.id) > (b.created_at, b.id);

CREATE UNIQUE INDEX IF NOT EXISTS kemet_reminders_source_message_uidx
    ON public.kemet_reminders (owner_id, source_message_id)
    WHERE source_message_id IS NOT NULL;

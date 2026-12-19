-- Duplicate reminders can only exist from before 0319's unique index.
-- A deploy that met one would fail to build the index and never boot, so the
-- copies are removed first, keeping the earliest reminder for each message.
-- This is a separate file because 0319 has already been applied: a migration
-- that has run is never edited, its digest is recorded and checked.
DELETE FROM public.kemet_reminders a
USING public.kemet_reminders b
WHERE a.owner_id = b.owner_id
  AND a.source_message_id IS NOT NULL
  AND a.source_message_id = b.source_message_id
  AND (a.created_at, a.id) > (b.created_at, b.id);

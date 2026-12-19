-- In-app reminders return to the conversation that created them.
ALTER TABLE public.kemet_reminders ADD COLUMN IF NOT EXISTS app_conversation_id uuid
    REFERENCES kemet_app_conversations(id) ON DELETE SET NULL;

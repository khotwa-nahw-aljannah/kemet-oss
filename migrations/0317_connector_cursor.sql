-- The newest update id seen for a connector account.
--
-- Telegram's update_id is monotonic per bot, so it is a usable ordering
-- mark: a late older update is still a new event and is processed normally,
-- while a retry of an old event that never finished cannot be answered long
-- after the conversation has moved on.
BEGIN;

CREATE TABLE IF NOT EXISTS public.kemet_connector_cursors (
    connector_account_id UUID PRIMARY KEY,
    provider             TEXT NOT NULL,
    last_update_id       BIGINT NOT NULL,
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMIT;

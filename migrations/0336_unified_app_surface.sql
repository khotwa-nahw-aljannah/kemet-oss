-- The app as a third surface of the unified conversation, additive only.
--
-- Migration 0315 gave every trusted recipient a person_id and gave the
-- question a turn row, but only Telegram and WhatsApp were surfaces: the
-- provider check on kemet_trusted_recipients stops at those two, and the app
-- conversation tables arrived later (0335) with no link to a turn.
--
-- So a reply generated for a person can be written into their app
-- conversation too, exactly once per turn, and each app message can carry the
-- same delivery note the turn does. Nothing existing is altered, renamed or
-- dropped: the columns are nullable and no reader changes its meaning.
-- PostgreSQL 13+
-- Safe to execute repeatedly.

BEGIN;

SELECT pg_advisory_xact_lock(hashtext('kemet:migration:0336'));

-- Which person an app conversation belongs to. NULL keeps an older
-- conversation isolated until the owner's own channels are linked.
ALTER TABLE kemet_app_conversations
    ADD COLUMN IF NOT EXISTS person_id UUID;

CREATE INDEX IF NOT EXISTS kemet_app_conversations_person_idx
    ON kemet_app_conversations (owner_id, person_id)
    WHERE person_id IS NOT NULL;

-- Which turn an app message answers, and how each surface received it.
ALTER TABLE kemet_app_messages
    ADD COLUMN IF NOT EXISTS turn_id UUID;

ALTER TABLE kemet_app_messages
    ADD COLUMN IF NOT EXISTS delivery_note JSONB;

CREATE INDEX IF NOT EXISTS kemet_app_messages_turn_idx
    ON kemet_app_messages (turn_id)
    WHERE turn_id IS NOT NULL;

-- One answer per turn per app conversation. A retried fan-out then reads the
-- row it already wrote instead of writing the same reply twice.
CREATE UNIQUE INDEX IF NOT EXISTS kemet_app_messages_turn_outbound_uq
    ON kemet_app_messages (conversation_id, turn_id)
    WHERE turn_id IS NOT NULL AND direction = 'outbound';

COMMIT;

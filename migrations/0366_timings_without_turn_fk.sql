-- A timed turn does not have to be a messaging turn.
--
-- kemet_turn_timings.turn_id referenced kemet_turns(id), so a stage could
-- only be recorded for a turn that had a row in kemet_turns. The app chat
-- path never creates one, which is why every app turn was invisible here and
-- every speed number for the app had to be measured from outside.
--
-- The column stays (it is still the key); the foreign key goes. Timing rows
-- are measurement data: an orphan row left behind by a deleted turn is
-- harmless, while a missing row is a blind spot.
-- (١٨ ديسمبر ٢٠٢٦)

ALTER TABLE public.kemet_turn_timings
    DROP CONSTRAINT IF EXISTS kemet_turn_timings_turn_id_fkey;

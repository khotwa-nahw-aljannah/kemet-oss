-- 0326 named a column content_hash and its comment claimed more than the row
-- can prove: the value is the sha256 of the quoted evidence sentence, not of
-- the page it was read from, and this slice does not keep page text at draft
-- time. Renaming it to what it actually is, and saying the limit in the
-- catalogue itself, so nobody reads a stronger guarantee into the record than
-- it holds. The wrong claim is corrected here too, because an applied
-- migration is immutable and the comment lived in 0326.
--
-- Idempotent like every other file here: the suite re-applies the whole set
-- to one database, so the rename has to be a no-op the second time.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'kemet_claim_spans'
          AND column_name = 'content_hash'
    ) THEN
        ALTER TABLE public.kemet_claim_spans
            RENAME COLUMN content_hash TO evidence_hash;
    END IF;
END
$$;

COMMENT ON COLUMN public.kemet_claim_spans.evidence_hash IS
    'sha256 of the quoted evidence sentence in this row. Proves the quote was not edited after it was recorded; it does NOT prove the page still says it.';

COMMENT ON COLUMN public.kemet_claim_spans.quote_hash IS
    'sha256 of quote. Same value as evidence_hash in this slice, kept as its own column so a later slice can hash a larger span without changing this one.';

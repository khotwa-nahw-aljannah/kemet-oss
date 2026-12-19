-- Round nine: the claim ledger. A reply that states something checkable
-- should be able to say what carries it, and a claim nothing carries must
-- not be presented as if it were sourced. Two tables: the claim, and one row
-- per source sentence that carries it. These are Postgres rows rather than
-- process state, so the provenance survives a restart, and the verbatim
-- source sentence plus its hash means a later check can prove the source
-- still says it, or that it has changed.
CREATE TABLE IF NOT EXISTS public.kemet_claims (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id UUID NOT NULL
        REFERENCES public.kemet_users(id) ON DELETE CASCADE,
    turn_id TEXT,
    surface TEXT NOT NULL DEFAULT 'app',
    sentence TEXT NOT NULL,
    claim_type TEXT NOT NULL,
    figure TEXT,
    subject_key TEXT,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT kemet_claims_type_check CHECK (
        claim_type IN (
            'money', 'date', 'count', 'availability', 'named_fact'
        )
    ),
    CONSTRAINT kemet_claims_status_check CHECK (
        status IN ('sourced', 'unsourced')
    )
);

CREATE INDEX IF NOT EXISTS kemet_claims_owner_created_idx
    ON public.kemet_claims (owner_id, created_at DESC);

-- Two claims about the same product can be grouped without a traversal:
-- this is the whole of the "graph" in this slice.
CREATE INDEX IF NOT EXISTS kemet_claims_subject_idx
    ON public.kemet_claims (owner_id, subject_key);

CREATE INDEX IF NOT EXISTS kemet_claims_turn_idx
    ON public.kemet_claims (turn_id);

CREATE TABLE IF NOT EXISTS public.kemet_claim_spans (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    claim_id UUID NOT NULL
        REFERENCES public.kemet_claims(id) ON DELETE CASCADE,
    position INTEGER NOT NULL DEFAULT 0,
    source_kind TEXT NOT NULL DEFAULT 'web',
    url TEXT,
    domain TEXT,
    quote TEXT NOT NULL,
    quote_hash TEXT NOT NULL,
    content_hash TEXT,
    fetched_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS kemet_claim_spans_claim_idx
    ON public.kemet_claim_spans (claim_id, position);

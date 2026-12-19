-- سجل رفض بوابة السلامة: كل رفض بسببه، والتكرار بيفتح تحذير للمالك.
CREATE TABLE IF NOT EXISTS public.kemet_safety_audit (
    id         BIGSERIAL PRIMARY KEY,
    owner_id   UUID,
    question   TEXT NOT NULL,
    category   TEXT NOT NULL DEFAULT '',
    blocked    BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS kemet_safety_audit_owner_idx
    ON public.kemet_safety_audit (owner_id, created_at DESC);

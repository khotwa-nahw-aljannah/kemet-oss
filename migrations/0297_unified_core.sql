-- Reconstructed minimal core migration.
-- This file was authored from the stated 0298 dependency:
-- public.kemet_users(id) UUID PRIMARY KEY.
-- It is not recovered from an original project migration.

CREATE TABLE IF NOT EXISTS public.kemet_users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid()
);

COMMENT ON TABLE public.kemet_users IS
    'Minimal KEMET user identity table required by migration 0298.';

COMMENT ON COLUMN public.kemet_users.id IS
    'Stable UUID identity referenced by connector and outbox ownership records.';
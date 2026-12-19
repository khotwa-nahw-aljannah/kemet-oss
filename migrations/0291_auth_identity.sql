BEGIN;

-- Must run after 0297_unified_core.sql.
-- Must run before 0290_module_adapters.sql.
-- Safe to execute repeatedly.

-- No extension is required: gen_random_uuid() is built in since
-- PostgreSQL 13 and sha256() since PostgreSQL 11, so a plain
-- PostgreSQL install can run these migrations.

ALTER TABLE public.kemet_users
    ADD COLUMN IF NOT EXISTS email TEXT,
    ADD COLUMN IF NOT EXISTS password_hash TEXT,
    ADD COLUMN IF NOT EXISTS display_name TEXT,
    ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ;

ALTER TABLE public.kemet_users
    ALTER COLUMN created_at SET DEFAULT NOW(),
    ALTER COLUMN updated_at SET DEFAULT NOW();

-- Preserve pre-existing rows. New rows receive timestamps automatically.
UPDATE public.kemet_users
SET
    created_at = COALESCE(created_at, NOW()),
    updated_at = COALESCE(updated_at, created_at, NOW())
WHERE created_at IS NULL
   OR updated_at IS NULL;

ALTER TABLE public.kemet_users
    ALTER COLUMN created_at SET NOT NULL,
    ALTER COLUMN updated_at SET NOT NULL;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'public.kemet_users'::regclass
          AND conname = 'kemet_users_email_format_check'
    ) THEN
        ALTER TABLE public.kemet_users
            ADD CONSTRAINT kemet_users_email_format_check
            CHECK (
                email IS NULL
                OR (
                    length(email) <= 320
                    AND email = lower(trim(email))
                    AND email ~ '^[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+$'
                )
            );
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'public.kemet_users'::regclass
          AND conname = 'kemet_users_password_hash_check'
    ) THEN
        ALTER TABLE public.kemet_users
            ADD CONSTRAINT kemet_users_password_hash_check
            CHECK (
                password_hash IS NULL
                OR length(password_hash) BETWEEN 32 AND 512
            );
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'public.kemet_users'::regclass
          AND conname = 'kemet_users_display_name_check'
    ) THEN
        ALTER TABLE public.kemet_users
            ADD CONSTRAINT kemet_users_display_name_check
            CHECK (
                display_name IS NULL
                OR length(trim(display_name)) BETWEEN 1 AND 100
            );
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'public.kemet_users'::regclass
          AND conname = 'kemet_users_timestamps_check'
    ) THEN
        ALTER TABLE public.kemet_users
            ADD CONSTRAINT kemet_users_timestamps_check
            CHECK (updated_at >= created_at);
    END IF;
END
$$;

CREATE UNIQUE INDEX IF NOT EXISTS
    uq_kemet_users_email_lower
ON public.kemet_users (lower(email))
WHERE email IS NOT NULL;

CREATE INDEX IF NOT EXISTS
    ix_kemet_users_created_at
ON public.kemet_users (created_at DESC);


CREATE TABLE IF NOT EXISTS public.kemet_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL
        REFERENCES public.kemet_users(id)
        ON DELETE CASCADE,

    session_token_hash TEXT NOT NULL,

    expires_at TIMESTAMPTZ NOT NULL,

    revoked_at TIMESTAMPTZ NULL,

    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT kemet_sessions_token_hash_nonempty
        CHECK (length(session_token_hash) = 64),

    CONSTRAINT kemet_sessions_expiry_after_creation
        CHECK (expires_at > created_at),

    CONSTRAINT kemet_sessions_revocation_after_creation
        CHECK (revoked_at IS NULL OR revoked_at >= created_at)
);

CREATE UNIQUE INDEX IF NOT EXISTS
    uq_kemet_sessions_token_hash
ON public.kemet_sessions (session_token_hash);

CREATE INDEX IF NOT EXISTS
    ix_kemet_sessions_user_active
ON public.kemet_sessions (user_id, expires_at DESC)
WHERE revoked_at IS NULL;

CREATE INDEX IF NOT EXISTS
    ix_kemet_sessions_expiry
ON public.kemet_sessions (expires_at);

COMMIT;
BEGIN;

CREATE TABLE IF NOT EXISTS public.kemet_tasks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    owner_id UUID NOT NULL
        REFERENCES public.kemet_users(id)
        ON DELETE CASCADE,

    task_type TEXT NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    result JSONB,

    status TEXT NOT NULL DEFAULT 'queued',

    idempotency_key TEXT,

    attempt_count INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 3,

    lease_owner TEXT,
    lease_until TIMESTAMPTZ,

    scheduled_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,

    last_error TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT kemet_tasks_type_nonempty
        CHECK (length(trim(task_type)) > 0),

    CONSTRAINT kemet_tasks_payload_object
        CHECK (jsonb_typeof(payload) = 'object'),

    CONSTRAINT kemet_tasks_result_object
        CHECK (result IS NULL OR jsonb_typeof(result) = 'object'),

    CONSTRAINT kemet_tasks_status_valid
        CHECK (
            status IN (
                'queued',
                'running',
                'succeeded',
                'failed',
                'cancelled'
            )
        ),

    CONSTRAINT kemet_tasks_attempts_valid
        CHECK (
            attempt_count >= 0
            AND max_attempts >= 1
            AND attempt_count <= max_attempts
        ),

    CONSTRAINT kemet_tasks_lease_consistent
        CHECK (
            (lease_owner IS NULL AND lease_until IS NULL)
            OR
            (lease_owner IS NOT NULL AND lease_until IS NOT NULL)
        ),

    CONSTRAINT kemet_tasks_completion_consistent
        CHECK (
            (status IN ('succeeded', 'failed', 'cancelled')
                AND completed_at IS NOT NULL)
            OR
            (status IN ('queued', 'running')
                AND completed_at IS NULL)
        )
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_kemet_tasks_owner_idempotency
    ON public.kemet_tasks (owner_id, idempotency_key)
    WHERE idempotency_key IS NOT NULL;

CREATE INDEX IF NOT EXISTS ix_kemet_tasks_queue
    ON public.kemet_tasks (scheduled_at, created_at)
    WHERE status = 'queued';

CREATE INDEX IF NOT EXISTS ix_kemet_tasks_owner_created
    ON public.kemet_tasks (owner_id, created_at DESC);

CREATE INDEX IF NOT EXISTS ix_kemet_tasks_running_lease
    ON public.kemet_tasks (lease_until)
    WHERE status = 'running';

COMMIT;
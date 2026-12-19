-- User tasks on the server, additive only.
--
-- Until now a task lived in the desktop app's sqlite store, and the server
-- had no user tasks at all: public.kemet_tasks is the server's own job queue
-- (task_type, payload, attempts) and public.kemet_study_tasks is the
-- question-bank queue. Neither is the owner's to-do list, and widening
-- either would put the owner's data inside a worker's table.
--
-- So the to-do list gets its own pair of tables. Nothing existing is altered,
-- renamed or dropped.
-- PostgreSQL 13+
-- Safe to execute repeatedly.

BEGIN;

SELECT pg_advisory_xact_lock(hashtext('kemet:migration:0337'));

CREATE TABLE IF NOT EXISTS public.kemet_user_tasks (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id    UUID NOT NULL REFERENCES public.kemet_users(id) ON DELETE CASCADE,
    title       TEXT NOT NULL CHECK (length(btrim(title)) BETWEEN 1 AND 500),
    status      TEXT NOT NULL DEFAULT 'new'
                    CHECK (status IN ('new', 'active', 'blocked', 'done', 'dropped')),
    priority    TEXT NOT NULL DEFAULT 'normal'
                    CHECK (priority IN ('low', 'normal', 'high')),
    -- NULL when the sentence named no time: a missing time is never invented.
    due_at      TIMESTAMPTZ,
    source      TEXT NOT NULL DEFAULT 'app'
                    CHECK (source IN ('app', 'telegram', 'whatsapp', 'desktop')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS kemet_user_tasks_owner_due_idx
    ON public.kemet_user_tasks (owner_id, due_at NULLS LAST, created_at DESC);

CREATE INDEX IF NOT EXISTS kemet_user_tasks_owner_status_idx
    ON public.kemet_user_tasks (owner_id, status);

-- The same title at the same time is one task. A title repeated with another
-- time is a different task, which is what a student means.
CREATE UNIQUE INDEX IF NOT EXISTS kemet_user_tasks_dedupe_uq
    ON public.kemet_user_tasks (
        owner_id, lower(btrim(title)), COALESCE(due_at, 'epoch'::timestamptz)
    );

CREATE TABLE IF NOT EXISTS public.kemet_user_task_events (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    task_id      UUID NOT NULL
                     REFERENCES public.kemet_user_tasks(id) ON DELETE CASCADE,
    owner_id     UUID NOT NULL REFERENCES public.kemet_users(id) ON DELETE CASCADE,
    from_status  TEXT,
    to_status    TEXT,
    note         TEXT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS kemet_user_task_events_task_idx
    ON public.kemet_user_task_events (task_id, created_at);

COMMIT;

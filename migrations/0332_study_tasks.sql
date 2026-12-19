-- A review a student asked for while he was still there to ask.
--
-- One row is one job: the topic, the state, and what came of it. A student
-- may have one job running at a time (the partial index below), and the
-- daily cap is counted from this table, so nothing else has to remember it.

CREATE TABLE IF NOT EXISTS public.kemet_study_tasks (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    student_key text NOT NULL,
    kind text NOT NULL DEFAULT 'review',
    topic text NOT NULL,
    status text NOT NULL DEFAULT 'queued',
    question_count integer NOT NULL DEFAULT 0,
    note text,
    created_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz
);

CREATE UNIQUE INDEX IF NOT EXISTS kemet_study_tasks_one_running
    ON public.kemet_study_tasks (student_key)
    WHERE status IN ('queued', 'running');

CREATE INDEX IF NOT EXISTS kemet_study_tasks_recent
    ON public.kemet_study_tasks (student_key, created_at DESC);

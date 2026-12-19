-- Tool runs: one row per tool execution, additive only.
--
-- The tool engine executes real read-only tools; the owner needs to see what
-- ran, when, and whether it worked. Nothing existing is altered.
-- PostgreSQL 13+
-- Safe to execute repeatedly.

BEGIN;

SELECT pg_advisory_xact_lock(hashtext('kemet:migration:0338'));

CREATE TABLE IF NOT EXISTS public.kemet_tool_runs (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id    UUID NOT NULL REFERENCES public.kemet_users(id) ON DELETE CASCADE,
    tool        TEXT NOT NULL CHECK (length(btrim(tool)) BETWEEN 1 AND 80),
    ok          BOOLEAN NOT NULL,
    duration_ms INTEGER NOT NULL DEFAULT 0 CHECK (duration_ms >= 0),
    -- نوع الفشل بس (اسم الاستثناء أو السبب المختصر): النص التقني الكامل
    -- مايتخزنش هنا، عشان اللوج مايبقاش نسخة تانية من رسائل المستخدم.
    error_kind  TEXT NOT NULL DEFAULT '',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS kemet_tool_runs_owner_time
    ON public.kemet_tool_runs (owner_id, created_at DESC);

COMMIT;

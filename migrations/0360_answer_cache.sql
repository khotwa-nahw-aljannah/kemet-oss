-- كاش الإجابات (مواصفات v1.4، القسم ٢ و٥): صف لكل سؤال اترد عليه، وجدول
-- تسجيل لكل نظرة. المرحلة الحالية shadow: بنسجّل بس، ومابنخدمش من الكاش.
CREATE TABLE IF NOT EXISTS public.kemet_answer_cache (
    id              BIGSERIAL PRIMARY KEY,
    question_norm   TEXT NOT NULL,
    question_key    TEXT NOT NULL UNIQUE,
    answer          TEXT NOT NULL DEFAULT '',
    status          TEXT NOT NULL DEFAULT '',
    book            TEXT NOT NULL DEFAULT '',
    page            INTEGER,
    subject         TEXT NOT NULL DEFAULT '',
    owner_id        UUID,
    person_specific BOOLEAN NOT NULL DEFAULT false,
    volatile        BOOLEAN NOT NULL DEFAULT false,
    profile_sharia  BOOLEAN NOT NULL DEFAULT false,
    profile_live    BOOLEAN NOT NULL DEFAULT false,
    profile_mode    TEXT NOT NULL DEFAULT '',
    corpus_version  TEXT NOT NULL DEFAULT '',
    prompt_version  TEXT NOT NULL DEFAULT '',
    gate_version    INTEGER NOT NULL DEFAULT 0,
    model           TEXT NOT NULL DEFAULT '',
    provider_class  TEXT NOT NULL DEFAULT '',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_served_at  TIMESTAMPTZ,
    hit_count       INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS kemet_answer_cache_subject_idx
    ON public.kemet_answer_cache (subject);
CREATE INDEX IF NOT EXISTS kemet_answer_cache_created_idx
    ON public.kemet_answer_cache (created_at DESC);

-- كل نظرة: hit / miss / blocked_by:<rule>. في shadow بنسجّل اللي كان هيتحصل.
CREATE TABLE IF NOT EXISTS public.kemet_answer_cache_lookups (
    id           BIGSERIAL PRIMARY KEY,
    owner_id     UUID,
    question_key TEXT NOT NULL,
    outcome      TEXT NOT NULL,
    subject      TEXT NOT NULL DEFAULT '',
    profile_mode TEXT NOT NULL DEFAULT '',
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS kemet_answer_cache_lookups_key_idx
    ON public.kemet_answer_cache_lookups (question_key);
CREATE INDEX IF NOT EXISTS kemet_answer_cache_lookups_created_idx
    ON public.kemet_answer_cache_lookups (created_at DESC);

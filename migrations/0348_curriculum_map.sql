-- جدول المنهج: المواد ← الفروع ← البنوك، من فهرس بنك الأسئلة.
-- مفيش أسئلة هنا — بيانات مرجعية بس (مادة/فرع/بنك/كلمات مفتاحية).
CREATE TABLE IF NOT EXISTS public.kemet_curriculum (
    id            serial PRIMARY KEY,
    subject_id    text NOT NULL,
    subject_name  text NOT NULL,
    branch_id     text NOT NULL,
    branch_name   text NOT NULL,
    track         text NOT NULL DEFAULT '',
    bank_key      text NOT NULL UNIQUE,
    bank_name     text NOT NULL,
    questions     integer NOT NULL DEFAULT 0,
    keywords      text[] NOT NULL DEFAULT '{}',
    source_version text NOT NULL DEFAULT '',
    created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS kemet_curriculum_subject_idx
    ON public.kemet_curriculum (subject_id);

CREATE INDEX IF NOT EXISTS kemet_curriculum_keywords_idx
    ON public.kemet_curriculum USING gin (keywords);

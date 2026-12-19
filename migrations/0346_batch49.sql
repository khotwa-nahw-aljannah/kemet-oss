-- دفعة الـ٤٩ (١–٣): RAG من جدول واحد، صحة الأدوات، وسجل تصنيف المنهج.
-- كله جداول جديدة — مفيش أي تغيير على جداول موجودة.
-- pg_trgm مش مضمون على كل نسخة Postgres: بنجرّبه، ولو مش موجود بنكمل
-- بالـtsvector بس (البحث الضبابي يبقى اختياري مش شرط للإقلاع).
DO $$
BEGIN
    BEGIN
        CREATE EXTENSION IF NOT EXISTS pg_trgm;
    EXCEPTION WHEN OTHERS THEN
        RAISE NOTICE 'pg_trgm not available, fuzzy matching disabled';
    END;
END
$$;

CREATE TABLE IF NOT EXISTS public.kemet_documents (
    chunk_id  BIGSERIAL PRIMARY KEY,
    doc_id    TEXT NOT NULL,
    page      INTEGER NOT NULL DEFAULT 1,
    heading   TEXT NOT NULL DEFAULT '',
    body      TEXT NOT NULL,
    tsv       tsvector GENERATED ALWAYS AS (to_tsvector('simple', body)) STORED
);
CREATE INDEX IF NOT EXISTS kemet_documents_tsv_idx ON public.kemet_documents USING GIN (tsv);
DO $$
BEGIN
    BEGIN
        CREATE INDEX IF NOT EXISTS kemet_documents_trgm_idx
            ON public.kemet_documents USING GIN (body gin_trgm_ops);
    EXCEPTION WHEN OTHERS THEN
        RAISE NOTICE 'trgm index skipped';
    END;
END
$$;
CREATE INDEX IF NOT EXISTS kemet_documents_doc_idx ON public.kemet_documents (doc_id);

CREATE TABLE IF NOT EXISTS public.kemet_tool_health (
    tool      TEXT NOT NULL,
    ok        BOOLEAN NOT NULL,
    error     TEXT NOT NULL DEFAULT '',
    ran_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tool, ran_at)
);

CREATE TABLE IF NOT EXISTS public.kemet_curriculum_log (
    id        BIGSERIAL PRIMARY KEY,
    owner_id  UUID,
    question  TEXT NOT NULL,
    verdict   TEXT NOT NULL,
    chapter   TEXT NOT NULL DEFAULT '',
    confidence DOUBLE PRECISION NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

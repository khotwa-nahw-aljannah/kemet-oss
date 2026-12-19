-- دفتر الحصص اليومي للمزوّدين: صف واحد لكل (مزوّد، يوم).
--
-- المزوّدين المجانيين عندهم حد يومي، ولما يخلص بنحرق طلبات على الفاضي.
-- الجدول ده إضافة بس: مفيش أي جدول قديم بيتغيّر.
-- PostgreSQL 13+
-- آمن لو اتشغّل أكتر من مرة.

BEGIN;

SELECT pg_advisory_xact_lock(hashtext('kemet:migration:0341'));

CREATE TABLE IF NOT EXISTS public.kemet_provider_usage (
    provider   TEXT NOT NULL CHECK (length(btrim(provider)) BETWEEN 1 AND 40),
    day        DATE NOT NULL DEFAULT CURRENT_DATE,
    used       INTEGER NOT NULL DEFAULT 0 CHECK (used >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (provider, day)
);

CREATE INDEX IF NOT EXISTS kemet_provider_usage_day
    ON public.kemet_provider_usage (day);

COMMIT;

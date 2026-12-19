-- استهلاك كل مستخدم في اليوم: سقف يومي واضح بدل ما حد يسحب كل الحصة.
--
-- إضافة بس: جدول جديد، ومفيش أي جدول قديم بيتغيّر.
-- PostgreSQL 13+
-- آمن لو اتشغّل أكتر من مرة.

BEGIN;

SELECT pg_advisory_xact_lock(hashtext('kemet:migration:0343'));

CREATE TABLE IF NOT EXISTS public.kemet_user_usage (
    owner_id   UUID NOT NULL REFERENCES public.kemet_users(id) ON DELETE CASCADE,
    day        DATE NOT NULL DEFAULT CURRENT_DATE,
    used       INTEGER NOT NULL DEFAULT 0 CHECK (used >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (owner_id, day)
);

COMMIT;

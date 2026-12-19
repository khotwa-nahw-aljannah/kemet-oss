-- مصدر سقف كل صف في دفتر الحصص: رقم المزوّد المعلن، ولا بروفايل متحفظ،
-- ولا الحاجز التشغيلي بتاعنا. من غير العمود ده مش هتفرّق بين حيطة حصة
-- حقيقية وإعداداتك، والمقاييس هتكذب.
--
-- إضافة بس: عمود جديد بقيمة افتراضية، ومفيش أي عمود قديم بيتغيّر.
-- PostgreSQL 13+
-- آمن لو اتشغّل أكتر من مرة.

BEGIN;

SELECT pg_advisory_xact_lock(hashtext('kemet:migration:0342'));

ALTER TABLE public.kemet_provider_usage
    ADD COLUMN IF NOT EXISTS cap_source TEXT NOT NULL DEFAULT '';

COMMENT ON COLUMN public.kemet_provider_usage.cap_source IS
    'declared | conservative | ceiling — مصدر السقف المطبّق على الصف';

COMMIT;

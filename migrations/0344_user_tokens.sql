-- ميزانية التوكنز اليومية للمستخدم: عدّاد دخل وخروج جنب عدّاد الرسايل.
ALTER TABLE public.kemet_user_usage
    ADD COLUMN IF NOT EXISTS tokens_in BIGINT NOT NULL DEFAULT 0;

ALTER TABLE public.kemet_user_usage
    ADD COLUMN IF NOT EXISTS tokens_out BIGINT NOT NULL DEFAULT 0;

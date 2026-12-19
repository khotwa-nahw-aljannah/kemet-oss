-- إصدار البوابات بقى نص (الكوميت) مش رقم: أي نشر بيغيّر الكوميت، والصفوف
-- القديمة بتبقى miss من غير ما حد يفتكر يزوّد رقم. (١٧ ديسمبر ٢٠٢٦.)
ALTER TABLE public.kemet_answer_cache
    ALTER COLUMN gate_version TYPE TEXT USING gate_version::text;
ALTER TABLE public.kemet_answer_cache
    ALTER COLUMN gate_version SET DEFAULT '';

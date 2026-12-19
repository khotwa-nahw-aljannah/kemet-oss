-- السطر اليومي للمالك (§6) محتاج يعرف كل دور راح لمين: مزوّد بيتدرّب، مفتوح،
-- ولا no_train. النظرة بتتسجل قبل اختيار المزوّد، فبنحدّثها في آخر الدور.
ALTER TABLE public.kemet_answer_cache_lookups
    ADD COLUMN IF NOT EXISTS provider_class TEXT NOT NULL DEFAULT '';
ALTER TABLE public.kemet_answer_cache_lookups
    ADD COLUMN IF NOT EXISTS turn_status TEXT NOT NULL DEFAULT '';

-- مقاطع داخلية للاختبار (كتاب سنة تانية كإثبات تقني): معلّمة ومستبعدة من أي
-- مسار بيشوفه الطالب، ومربوطة باسم الكتاب الحقيقي.
ALTER TABLE public.kemet_documents
    ADD COLUMN IF NOT EXISTS internal_test boolean NOT NULL DEFAULT false;

ALTER TABLE public.kemet_documents
    ADD COLUMN IF NOT EXISTS source_name text NOT NULL DEFAULT '';

CREATE INDEX IF NOT EXISTS kemet_documents_internal_idx
    ON public.kemet_documents (internal_test);

-- عدّاد تكرار الكلمة (df) بيتحفظ في جدول بدل ما يتحسب من الأول بعد كل نشر.
-- القيمة بتتغير بس لما الكوربس يتغير، فحسابها كل إقلاع شغل مكرر.
CREATE TABLE IF NOT EXISTS public.kemet_term_df (
    term        TEXT PRIMARY KEY,
    doc_count   INTEGER NOT NULL,
    computed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

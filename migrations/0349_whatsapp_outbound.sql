-- عدّاد رسائل واتساب الصادرة: أول ١٠٠٠ رسالة خدمة شهريًا لكل رقم مجانية،
-- وبعدها كل رسالة بتتكلف. الجدول ده بيسجّل كل إرسال عشان السقف يتحسب.
CREATE TABLE IF NOT EXISTS public.kemet_whatsapp_outbound (
    id      bigserial PRIMARY KEY,
    sent_at timestamptz NOT NULL DEFAULT now(),
    kind    text NOT NULL DEFAULT '',
    ok      boolean NOT NULL DEFAULT true
);

CREATE INDEX IF NOT EXISTS kemet_whatsapp_outbound_sent_idx
    ON public.kemet_whatsapp_outbound (sent_at);

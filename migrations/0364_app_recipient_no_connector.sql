-- ١٨ ديسمبر ٢٠٢٦ — التطبيق نفسه قناة توصيل للتذكير.
--
-- قرار صاحب الحساب: «التذكير مايترفضش عشان مفيش قناة خارجية مربوطة، وحساب
-- جديد من غير قنوات لازم يوصله تذكيره». أربع قيود كانت بتمنع صف قناة =
-- التطبيق: connector_account_id NOT NULL في الجدولين، وقايمة provider في
-- الجدولين (telegram/whatsapp بس). كلها بتتوسّع هنا، من غير حساب موصّل وهمي.

ALTER TABLE public.kemet_trusted_recipients
    ALTER COLUMN connector_account_id DROP NOT NULL;

ALTER TABLE public.kemet_trusted_recipients
    DROP CONSTRAINT IF EXISTS kemet_trusted_recipients_connector_required;

ALTER TABLE public.kemet_trusted_recipients
    ADD CONSTRAINT kemet_trusted_recipients_connector_required
    CHECK (provider = 'app' OR connector_account_id IS NOT NULL);

ALTER TABLE public.kemet_trusted_recipients
    DROP CONSTRAINT IF EXISTS kemet_trusted_recipients_provider_check;

ALTER TABLE public.kemet_trusted_recipients
    ADD CONSTRAINT kemet_trusted_recipients_provider_check
    CHECK (provider = ANY (ARRAY['telegram'::text, 'whatsapp'::text, 'app'::text]));

ALTER TABLE public.kemet_reminders
    ALTER COLUMN connector_account_id DROP NOT NULL;

ALTER TABLE public.kemet_reminders
    DROP CONSTRAINT IF EXISTS kemet_reminders_connector_required;

ALTER TABLE public.kemet_reminders
    ADD CONSTRAINT kemet_reminders_connector_required
    CHECK (provider = 'app' OR connector_account_id IS NOT NULL);

ALTER TABLE public.kemet_reminders
    DROP CONSTRAINT IF EXISTS kemet_reminders_provider_check;

ALTER TABLE public.kemet_reminders
    ADD CONSTRAINT kemet_reminders_provider_check
    CHECK (provider = ANY (ARRAY['telegram'::text, 'whatsapp'::text, 'app'::text]));

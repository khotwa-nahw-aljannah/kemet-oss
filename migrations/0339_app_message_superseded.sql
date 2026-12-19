-- إعادة توليد رد: الرد القديم بيتعلّم "superseded" بدل ما يتشال،
-- فالتاريخ بيفضل كامل والمستخدم يشوف إن ده بديل مش رد أصلي.
ALTER TABLE kemet_app_messages
    DROP CONSTRAINT IF EXISTS kemet_app_messages_status_check;

ALTER TABLE kemet_app_messages
    ADD CONSTRAINT kemet_app_messages_status_check
    CHECK (status IN ('draft', 'approved', 'superseded'));

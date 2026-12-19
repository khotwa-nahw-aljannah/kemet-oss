-- سجل محاولات الرد: بصمة السؤال وحالتها بس — ممنوع أي نص إجابة هنا.
CREATE TABLE IF NOT EXISTS public.kemet_reply_attempts (
    owner_id   UUID        NOT NULL,
    fingerprint TEXT       NOT NULL,
    state      TEXT        NOT NULL CHECK (state IN ('in_flight', 'ok', 'failed')),
    reason     TEXT        NOT NULL DEFAULT '',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (owner_id, fingerprint)
);

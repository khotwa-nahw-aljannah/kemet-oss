-- سجل الأسئلة المعلّقة: كل سؤال كيميت قال فيه «مش متأكد» بيتكتب هنا بدل ما يخمّن.
-- صف واحد لكل سؤال معلّق، ومعه الحالة عشان يتابعها بعدين (مفيش قناة مدرس هنا).
CREATE TABLE IF NOT EXISTS public.kemet_pending_questions (
    id          BIGSERIAL PRIMARY KEY,
    owner_id    UUID,
    question    TEXT NOT NULL,
    subject     TEXT NOT NULL DEFAULT '',
    grade       TEXT NOT NULL DEFAULT '',
    attempts    TEXT NOT NULL DEFAULT '',
    model       TEXT NOT NULL DEFAULT '',
    reason      TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'open'
                    CHECK (status IN ('open', 'answered', 'dropped')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS kemet_pending_questions_owner_idx
    ON public.kemet_pending_questions (owner_id, created_at DESC);

CREATE INDEX IF NOT EXISTS kemet_pending_questions_status_idx
    ON public.kemet_pending_questions (status, created_at DESC);

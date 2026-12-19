-- مفاتيح idempotency للأدوات اللي بتعمل فعل: نفس المفتاح مايتنفّذش مرتين.
CREATE TABLE IF NOT EXISTS public.kemet_tool_idempotency (
    key       text PRIMARY KEY,
    tool      text NOT NULL,
    owner_id  text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS kemet_tool_idempotency_created_idx
    ON public.kemet_tool_idempotency (created_at);

-- ذاكرة المساعد والهوية: الجداول اللي كانت بتتعمل وقت الإقلاع بـCREATE IF
-- NOT EXISTS، بقت جزء من المخطط نفسه.
--
-- ليه: الإنشاء كان جوه try/except تحميل المنهج في app/main.py، فلو تحميل
-- المنهج فشل (أو اتعمل deploy على قاعدة فاضية والمسار ده وقع) الجداول مااتعملتش،
-- وكل كتابة ذاكرة بتفشل في صمت لأن النداءات كلها ملفوفة في try/except
-- («الذاكرة الواقعة ماتكسرش الرد»). يعني الحقيقة بتتقال ومابتتحفظش، والمستخدم
-- بيفتكر إن كيميت نسي. الجداول هنا بنفس الأعمدة اللي الكود بيكتبها بالحرف.

-- حقائق مسطحة + مصدرها + ثقتها (app/brain/assistant_memory.py).
CREATE TABLE IF NOT EXISTS public.kemet_user_facts (
    id bigserial PRIMARY KEY,
    user_id text NOT NULL,
    fact text NOT NULL,
    kind text NOT NULL DEFAULT 'fact',
    confidence double precision NOT NULL DEFAULT 0.8,
    fact_key text NOT NULL,
    source_message text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, fact_key)
);

CREATE INDEX IF NOT EXISTS kemet_user_facts_user_idx
    ON public.kemet_user_facts (user_id, updated_at DESC);

-- ملخصات الجلسات: اللي حصل في جلسة قديمة بيفضل موجود بعد ما الجلسة تقفل.
CREATE TABLE IF NOT EXISTS public.kemet_session_summaries (
    id bigserial PRIMARY KEY,
    user_id text NOT NULL,
    session_id text NOT NULL,
    summary text NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, session_id)
);

-- (قناة، معرّف) → صاحب حساب. ربط القنوات القديم؛ مايتغيّرش لأن كود بيقراه.
CREATE TABLE IF NOT EXISTS public.kemet_identities (
    id bigserial PRIMARY KEY,
    user_id text NOT NULL,
    channel text NOT NULL,
    handle text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (channel, handle)
);

-- كيانات وعلاقات ورصيد ثقة كل مجال (app/brain/entity_memory.py).
CREATE TABLE IF NOT EXISTS public.kemet_user_entities (
    id bigserial PRIMARY KEY,
    user_id text NOT NULL,
    name text NOT NULL,
    entity_key text NOT NULL,
    kind text NOT NULL DEFAULT 'شخص',
    domain text NOT NULL DEFAULT 'عام',
    confidence double precision NOT NULL DEFAULT 0.8,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, entity_key)
);

CREATE TABLE IF NOT EXISTS public.kemet_user_relations (
    id bigserial PRIMARY KEY,
    user_id text NOT NULL,
    subject_key text NOT NULL,
    relation text NOT NULL,
    object_key text NOT NULL,
    domain text NOT NULL DEFAULT 'عام',
    confidence double precision NOT NULL DEFAULT 0.8,
    confirmations integer NOT NULL DEFAULT 1,
    contradictions integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, subject_key, relation, object_key)
);

CREATE INDEX IF NOT EXISTS kemet_user_relations_user_idx
    ON public.kemet_user_relations (user_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS public.kemet_domain_trust (
    user_id text NOT NULL,
    domain text NOT NULL,
    confirmations integer NOT NULL DEFAULT 0,
    contradictions integer NOT NULL DEFAULT 0,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, domain)
);

CREATE TABLE IF NOT EXISTS public.kemet_fact_entities (
    user_id text NOT NULL,
    fact_key text NOT NULL,
    entity_key text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, fact_key, entity_key)
);

-- ربط القنوات الموثّق: نفس الشخص على تيليجرام وواتساب والتطبيق بمفتاح ذاكرة
-- واحد. الربط مش بيحصل بالتشابه (نفس الرقم على قناتين مش دليل)، بيحصل بكود
-- بيتولد على قناة وبيتكتب على التانية. من غيره كل (قناة، معرّف) شخص لوحده.
CREATE TABLE IF NOT EXISTS public.kemet_person_links (
    id uuid PRIMARY KEY,
    owner_id uuid NOT NULL,
    person_id uuid NOT NULL,
    channel text NOT NULL,
    handle_digest text NOT NULL,
    verified_via text NOT NULL DEFAULT 'code',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (owner_id, channel, handle_digest)
);

CREATE INDEX IF NOT EXISTS kemet_person_links_person_idx
    ON public.kemet_person_links (owner_id, person_id);

CREATE TABLE IF NOT EXISTS public.kemet_person_link_codes (
    id uuid PRIMARY KEY,
    owner_id uuid NOT NULL,
    person_id uuid NOT NULL,
    code_hash text NOT NULL,
    channel text NOT NULL,
    handle_digest text NOT NULL,
    attempts integer NOT NULL DEFAULT 0,
    used_at timestamptz,
    expires_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS kemet_person_link_codes_open_idx
    ON public.kemet_person_link_codes (owner_id, used_at, expires_at);

-- صندوق الخزنة اللي السيرفر بيشيله: مشفّر على الجهاز بمفتاح من عبارة
-- استرداد مش موجودة على السيرفر. العمود blob مشفّر ومفيش عمود مفتاح.
CREATE TABLE IF NOT EXISTS public.kemet_vault_boxes (
    owner_id uuid PRIMARY KEY,
    generation bigint NOT NULL DEFAULT 0,
    blob text NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now(),
    created_at timestamptz NOT NULL DEFAULT now()
);

-- طلبات محتاجة الجهاز (ذاكرة خاصة، تحكم في الجهاز) والجهاز مقفول:
-- بتستنى في الطابور وتتنفذ لما جهاز يفتح، والرد بيقول الحقيقة.
CREATE TABLE IF NOT EXISTS public.kemet_device_queue (
    id uuid PRIMARY KEY,
    owner_id uuid NOT NULL,
    kind text NOT NULL,
    payload jsonb NOT NULL DEFAULT '{}'::jsonb,
    status text NOT NULL DEFAULT 'pending',
    result jsonb,
    claimed_by text,
    claimed_at timestamptz,
    expires_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS kemet_device_queue_pending_idx
    ON public.kemet_device_queue (owner_id, status, expires_at);

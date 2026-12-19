-- migrations/0298_connectors_outbox.sql
-- KEMET unified connector / outbox schema.
-- PostgreSQL 15+
-- Safe to execute repeatedly.

BEGIN;

SELECT pg_advisory_xact_lock(hashtext('kemet:migration:0298'));

-- No extension is required: gen_random_uuid() is built in since
-- PostgreSQL 13 and sha256() since PostgreSQL 11, so a plain
-- PostgreSQL install can run these migrations.

-- ---------------------------------------------------------
-- Connector accounts
-- ---------------------------------------------------------

CREATE TABLE IF NOT EXISTS public.kemet_connector_accounts (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id            UUID NOT NULL
                            REFERENCES public.kemet_users(id)
                            ON DELETE CASCADE,
    provider            TEXT NOT NULL
                            CHECK (provider IN ('telegram', 'whatsapp')),
    external_account_id TEXT NOT NULL,
    display_name        TEXT,
    credential_ref      TEXT NOT NULL,
    status              TEXT NOT NULL DEFAULT 'active'
                            CHECK (status IN ('active', 'disabled', 'revoked')),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT kemet_connector_accounts_provider_external_uq
        UNIQUE (provider, external_account_id),

    CONSTRAINT kemet_connector_accounts_owner_id_uq
        UNIQUE (id, owner_id),

    CONSTRAINT kemet_connector_accounts_id_owner_provider_uq
        UNIQUE (id, owner_id, provider)
);

CREATE INDEX IF NOT EXISTS kemet_connector_accounts_owner_idx
    ON public.kemet_connector_accounts(owner_id, provider, status);

-- ---------------------------------------------------------
-- Trusted recipients
-- ---------------------------------------------------------

CREATE TABLE IF NOT EXISTS public.kemet_trusted_recipients (
    id                       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id                 UUID NOT NULL
                                REFERENCES public.kemet_users(id)
                                ON DELETE CASCADE,
    connector_account_id     UUID NOT NULL,
    provider                 TEXT NOT NULL
                                CHECK (provider IN ('telegram', 'whatsapp')),
    provider_recipient_id    TEXT NOT NULL,
    display_name             TEXT,
    verified_at              TIMESTAMPTZ,
    revoked_at               TIMESTAMPTZ,

    -- WhatsApp compliance state. Telegram does not use these fields.
    whatsapp_opt_in_at       TIMESTAMPTZ,
    whatsapp_opt_out_at      TIMESTAMPTZ,
    service_window_expires_at TIMESTAMPTZ,

    source_event_id          TEXT,
    created_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at               TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT kemet_trusted_recipients_account_fk
        FOREIGN KEY (connector_account_id, owner_id, provider)
        REFERENCES public.kemet_connector_accounts(id, owner_id, provider)
        ON DELETE CASCADE,

    CONSTRAINT kemet_trusted_recipients_account_identity_uq
        UNIQUE (connector_account_id, provider_recipient_id),

    CONSTRAINT kemet_trusted_recipients_composite_uq
        UNIQUE (id, connector_account_id, owner_id, provider)
);

CREATE INDEX IF NOT EXISTS kemet_trusted_recipients_owner_idx
    ON public.kemet_trusted_recipients(owner_id, provider, revoked_at);

CREATE INDEX IF NOT EXISTS kemet_trusted_recipients_verified_idx
    ON public.kemet_trusted_recipients(connector_account_id, verified_at)
    WHERE revoked_at IS NULL;

-- ---------------------------------------------------------
-- Outbox
-- ---------------------------------------------------------

CREATE TABLE IF NOT EXISTS public.kemet_connector_outbox (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id            UUID NOT NULL,
    connector_account_id UUID NOT NULL,
    recipient_id        UUID NOT NULL,
    provider            TEXT NOT NULL
                            CHECK (provider IN ('telegram', 'whatsapp')),

    status              TEXT NOT NULL DEFAULT 'draft'
                            CHECK (status IN (
                                'draft',
                                'approved',
                                'queued',
                                'sending',
                                'sent',
                                'failed',
                                'uncertain',
                                'cancelled'
                            )),

    delivery_outcome    TEXT NOT NULL DEFAULT 'pending'
                            CHECK (delivery_outcome IN (
                                'pending',
                                'confirmed',
                                'rejected',
                                'uncertain'
                            )),

    message_kind        TEXT NOT NULL DEFAULT 'text'
                            CHECK (message_kind IN ('text', 'template')),

    payload             JSONB NOT NULL,
    payload_digest      TEXT NOT NULL,
    approval_hash       TEXT,

    idempotency_key     TEXT,
    attempt_count       INTEGER NOT NULL DEFAULT 0
                            CHECK (attempt_count >= 0),
    max_attempts        INTEGER NOT NULL DEFAULT 3
                            CHECK (max_attempts BETWEEN 1 AND 10),

    lease_owner         TEXT,
    lease_until         TIMESTAMPTZ,

    provider_message_id TEXT,
    last_error          TEXT,

    approved_at         TIMESTAMPTZ,
    queued_at           TIMESTAMPTZ,
    sending_started_at  TIMESTAMPTZ,
    sent_at             TIMESTAMPTZ,
    completed_at        TIMESTAMPTZ,

    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT kemet_outbox_account_fk
        FOREIGN KEY (connector_account_id, owner_id, provider)
        REFERENCES public.kemet_connector_accounts(id, owner_id, provider)
        ON DELETE RESTRICT,

    CONSTRAINT kemet_outbox_recipient_fk
        FOREIGN KEY (
            recipient_id,
            connector_account_id,
            owner_id,
            provider
        )
        REFERENCES public.kemet_trusted_recipients(
            id,
            connector_account_id,
            owner_id,
            provider
        )
        ON DELETE RESTRICT,

    CONSTRAINT kemet_outbox_id_owner_uq
        UNIQUE (id, owner_id),

    CONSTRAINT kemet_outbox_idempotency_uq
        UNIQUE (owner_id, idempotency_key),

    CONSTRAINT kemet_outbox_digest_format_ck
        CHECK (payload_digest ~ '^[0-9a-f]{64}$'),

    CONSTRAINT kemet_outbox_approval_hash_format_ck
        CHECK (
            approval_hash IS NULL
            OR approval_hash ~ '^[0-9a-f]{64}$'
        ),

    CONSTRAINT kemet_outbox_sending_lease_ck
        CHECK (
            status <> 'sending'
            OR (lease_owner IS NOT NULL AND lease_until IS NOT NULL)
        ),

    CONSTRAINT kemet_outbox_uncertain_terminal_ck
        CHECK (
            delivery_outcome <> 'uncertain'
            OR status IN ('uncertain', 'sent', 'failed')
        )
);

CREATE INDEX IF NOT EXISTS kemet_outbox_dispatch_idx
    ON public.kemet_connector_outbox(
        status, delivery_outcome, queued_at, created_at
    )
    WHERE status IN ('approved', 'queued');

CREATE INDEX IF NOT EXISTS kemet_outbox_owner_idx
    ON public.kemet_connector_outbox(owner_id, created_at DESC);

CREATE INDEX IF NOT EXISTS kemet_outbox_account_idx
    ON public.kemet_connector_outbox(connector_account_id, created_at DESC);

CREATE INDEX IF NOT EXISTS kemet_outbox_expired_lease_idx
    ON public.kemet_connector_outbox(lease_until)
    WHERE status = 'sending';

CREATE INDEX IF NOT EXISTS kemet_outbox_provider_message_idx
    ON public.kemet_connector_outbox(provider, provider_message_id)
    WHERE provider_message_id IS NOT NULL;

-- ---------------------------------------------------------
-- Append-only provider delivery events
-- ---------------------------------------------------------

CREATE TABLE IF NOT EXISTS public.kemet_delivery_events (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    connector_account_id UUID NOT NULL,
    owner_id            UUID NOT NULL,
    provider            TEXT NOT NULL
                            CHECK (provider IN ('telegram', 'whatsapp')),

    outbox_id           UUID,
    source_event_id     TEXT NOT NULL,
    event_digest        TEXT NOT NULL,
    event_type          TEXT NOT NULL,
    provider_message_id TEXT,

    payload             JSONB NOT NULL DEFAULT '{}'::jsonb,
    occurred_at         TIMESTAMPTZ NOT NULL,
    received_at         TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT kemet_delivery_events_account_fk
        FOREIGN KEY (connector_account_id, owner_id, provider)
        REFERENCES public.kemet_connector_accounts(id, owner_id, provider)
        ON DELETE RESTRICT,

    CONSTRAINT kemet_delivery_events_outbox_fk
        FOREIGN KEY (outbox_id, owner_id)
        REFERENCES public.kemet_connector_outbox(id, owner_id)
        ON DELETE RESTRICT,

    CONSTRAINT kemet_delivery_events_source_uq
        UNIQUE (connector_account_id, source_event_id),

    CONSTRAINT kemet_delivery_events_digest_ck
        CHECK (event_digest ~ '^[0-9a-f]{64}$'),

    CONSTRAINT kemet_delivery_events_id_account_uq
        UNIQUE (id, connector_account_id, owner_id, provider)
);

CREATE INDEX IF NOT EXISTS kemet_delivery_events_outbox_idx
    ON public.kemet_delivery_events(outbox_id, occurred_at DESC);

CREATE INDEX IF NOT EXISTS kemet_delivery_events_provider_message_idx
    ON public.kemet_delivery_events(
        provider, provider_message_id, occurred_at DESC
    )
    WHERE provider_message_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS kemet_delivery_events_owner_idx
    ON public.kemet_delivery_events(owner_id, received_at DESC);

-- ---------------------------------------------------------
-- Delivery safety records
-- ---------------------------------------------------------

CREATE TABLE IF NOT EXISTS public.kemet_delivery_safety (
    outbox_id           UUID PRIMARY KEY,
    owner_id            UUID NOT NULL,
    safety_state        TEXT NOT NULL
                            CHECK (safety_state IN (
                                'terminal_uncertain',
                                'terminal_sent',
                                'terminal_failed',
                                'review_required'
                            )),
    source_status       TEXT NOT NULL,
    reason              TEXT NOT NULL,
    evidence_event_id   UUID,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT kemet_delivery_safety_outbox_fk
        FOREIGN KEY (outbox_id, owner_id)
        REFERENCES public.kemet_connector_outbox(id, owner_id)
        ON DELETE RESTRICT,

    CONSTRAINT kemet_delivery_safety_event_fk
        FOREIGN KEY (evidence_event_id)
        REFERENCES public.kemet_delivery_events(id)
        ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS kemet_delivery_safety_owner_idx
    ON public.kemet_delivery_safety(owner_id, safety_state);

-- ---------------------------------------------------------
-- Reconciliation attempts and evidence
-- ---------------------------------------------------------

CREATE TABLE IF NOT EXISTS public.kemet_delivery_reconciliations (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    outbox_id           UUID NOT NULL,
    owner_id            UUID NOT NULL,
    provider            TEXT NOT NULL
                            CHECK (provider IN ('telegram', 'whatsapp')),

    result              TEXT NOT NULL
                            CHECK (result IN (
                                'confirmed_sent',
                                'confirmed_failed',
                                'no_evidence',
                                'manual_review',
                                'provider_unavailable'
                            )),

    evidence_event_id   UUID,
    provider_message_id TEXT,
    details             JSONB NOT NULL DEFAULT '{}'::jsonb,
    checked_at          TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT kemet_reconciliation_outbox_fk
        FOREIGN KEY (outbox_id, owner_id)
        REFERENCES public.kemet_connector_outbox(id, owner_id)
        ON DELETE RESTRICT,

    CONSTRAINT kemet_reconciliation_event_fk
        FOREIGN KEY (evidence_event_id)
        REFERENCES public.kemet_delivery_events(id)
        ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS kemet_reconciliation_outbox_idx
    ON public.kemet_delivery_reconciliations(outbox_id, checked_at DESC);

CREATE INDEX IF NOT EXISTS kemet_reconciliation_owner_idx
    ON public.kemet_delivery_reconciliations(owner_id, checked_at DESC);

-- ---------------------------------------------------------
-- Webhook event idempotency
-- ---------------------------------------------------------

CREATE TABLE IF NOT EXISTS public.kemet_connector_webhook_events (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    connector_account_id UUID NOT NULL,
    owner_id            UUID NOT NULL,
    provider            TEXT NOT NULL
                            CHECK (provider IN ('telegram', 'whatsapp')),
    source_event_id     TEXT NOT NULL,
    event_digest        TEXT NOT NULL,
    processing_status   TEXT NOT NULL DEFAULT 'received'
                            CHECK (processing_status IN (
                                'received',
                                'processing',
                                'processed',
                                'failed'
                            )),
    received_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at        TIMESTAMPTZ,
    last_error          TEXT,

    CONSTRAINT kemet_webhook_account_fk
        FOREIGN KEY (connector_account_id, owner_id, provider)
        REFERENCES public.kemet_connector_accounts(id, owner_id, provider)
        ON DELETE RESTRICT,

    CONSTRAINT kemet_webhook_source_uq
        UNIQUE (connector_account_id, source_event_id),

    CONSTRAINT kemet_webhook_digest_ck
        CHECK (event_digest ~ '^[0-9a-f]{64}$')
);

CREATE INDEX IF NOT EXISTS kemet_webhook_processing_idx
    ON public.kemet_connector_webhook_events(processing_status, received_at);

-- ---------------------------------------------------------
-- updated_at trigger
-- ---------------------------------------------------------

CREATE OR REPLACE FUNCTION public.kemet_set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$;

DO $$
DECLARE
    t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY[
        'kemet_connector_accounts',
        'kemet_trusted_recipients',
        'kemet_connector_outbox',
        'kemet_delivery_safety'
    ]
    LOOP
        EXECUTE format(
            'DROP TRIGGER IF EXISTS %I ON public.%I',
            t || '_updated_at_trg', t
        );

        EXECUTE format(
            'CREATE TRIGGER %I BEFORE UPDATE ON public.%I
             FOR EACH ROW EXECUTE FUNCTION public.kemet_set_updated_at()',
            t || '_updated_at_trg', t
        );
    END LOOP;
END $$;

-- ---------------------------------------------------------
-- Immutable delivery history
-- ---------------------------------------------------------

CREATE OR REPLACE FUNCTION public.kemet_reject_delivery_event_mutation()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'kemet_delivery_events is append-only';
END;
$$;

DROP TRIGGER IF EXISTS kemet_delivery_events_immutable_trg
    ON public.kemet_delivery_events;

CREATE TRIGGER kemet_delivery_events_immutable_trg
BEFORE UPDATE OR DELETE ON public.kemet_delivery_events
FOR EACH ROW
EXECUTE FUNCTION public.kemet_reject_delivery_event_mutation();

COMMIT;

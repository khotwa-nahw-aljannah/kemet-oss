-- migrations/0299_legacy_data_cutover.sql
-- KEMET connector/outbox legacy cutover.
-- PostgreSQL 15+
-- Transactional and re-runnable.

BEGIN;

SELECT pg_advisory_xact_lock(hashtext('kemet:migration:0299'));

CREATE TABLE IF NOT EXISTS public.kemet_schema_migrations (
    version       TEXT PRIMARY KEY,
    applied_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    details       JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS public.kemet_cutover_0299_audit (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_table    TEXT NOT NULL,
    target_table    TEXT NOT NULL,
    source_count    BIGINT NOT NULL,
    inserted_count  BIGINT NOT NULL,
    skipped_count   BIGINT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (source_table, target_table)
);

CREATE TABLE IF NOT EXISTS public.kemet_legacy_uncertain_deliveries_0299 (
    legacy_outbox_id TEXT PRIMARY KEY,
    owner_id         UUID NOT NULL,
    provider         TEXT NOT NULL,
    payload_digest   TEXT,
    legacy_status    TEXT NOT NULL,
    reason           TEXT NOT NULL,
    quarantined_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Verify all target tables exist.
DO $$
DECLARE
    t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY[
        'kemet_connector_accounts',
        'kemet_trusted_recipients',
        'kemet_connector_outbox',
        'kemet_delivery_events',
        'kemet_delivery_safety',
        'kemet_delivery_reconciliations',
        'kemet_connector_webhook_events'
    ]
    LOOP
        IF to_regclass('public.' || t) IS NULL THEN
            RAISE EXCEPTION '0299: required target table % is missing', t;
        END IF;
    END LOOP;
END $$;

-- ---------------------------------------------------------
-- 1. Connector accounts
-- Expected legacy columns:
-- id, user_id, provider, external_account_id,
-- display_name, credential_ref, status, created_at, updated_at
-- ---------------------------------------------------------

DO $$
DECLARE
    n BIGINT;
    inserted BIGINT;
BEGIN
    IF to_regclass('public.pwa_connector_accounts_294') IS NOT NULL THEN

        IF (
            SELECT count(*)
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = 'pwa_connector_accounts_294'
              AND column_name = ANY (ARRAY[
                'id','user_id','provider','external_account_id',
                'display_name','credential_ref','status',
                'created_at','updated_at'
              ])
        ) <> 9 THEN
            RAISE EXCEPTION
                '0299: pwa_connector_accounts_294 schema mismatch';
        END IF;

        SELECT count(*) INTO n FROM public.pwa_connector_accounts_294;

        INSERT INTO public.kemet_connector_accounts (
            id, owner_id, provider, external_account_id,
            display_name, credential_ref, status,
            created_at, updated_at
        )
        SELECT
            id::uuid, user_id::uuid, provider, external_account_id,
            display_name, credential_ref,
            CASE WHEN status IN ('active','disabled','revoked')
                 THEN status ELSE 'disabled' END,
            COALESCE(created_at, now()),
            COALESCE(updated_at, created_at, now())
        FROM public.pwa_connector_accounts_294
        ON CONFLICT (id) DO NOTHING;

        GET DIAGNOSTICS inserted = ROW_COUNT;

        INSERT INTO public.kemet_cutover_0299_audit (
            source_table, target_table, source_count,
            inserted_count, skipped_count
        )
        VALUES (
            'pwa_connector_accounts_294',
            'kemet_connector_accounts',
            n, inserted, n - inserted
        )
        ON CONFLICT (source_table, target_table) DO NOTHING;
    END IF;
END $$;

-- ---------------------------------------------------------
-- 2. Trusted recipients
-- Expected legacy columns:
-- id, user_id, connector_account_id, provider,
-- provider_recipient_id, display_name, verified_at,
-- revoked_at, source_event_id, created_at, updated_at
-- ---------------------------------------------------------

DO $$
DECLARE
    n BIGINT;
    inserted BIGINT;
BEGIN
    IF to_regclass('public.pwa_trusted_recipients_296') IS NOT NULL THEN

        IF (
            SELECT count(*)
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = 'pwa_trusted_recipients_296'
              AND column_name = ANY (ARRAY[
                'id','user_id','connector_account_id','provider',
                'provider_recipient_id','display_name','verified_at',
                'revoked_at','source_event_id','created_at','updated_at'
              ])
        ) <> 11 THEN
            RAISE EXCEPTION
                '0299: pwa_trusted_recipients_296 schema mismatch';
        END IF;

        SELECT count(*) INTO n
        FROM public.pwa_trusted_recipients_296;

        INSERT INTO public.kemet_trusted_recipients (
            id, owner_id, connector_account_id, provider,
            provider_recipient_id, display_name, verified_at,
            revoked_at, source_event_id, created_at, updated_at
        )
        SELECT
            id::uuid, user_id::uuid, connector_account_id::uuid,
            provider, provider_recipient_id, display_name,
            verified_at, revoked_at, source_event_id,
            COALESCE(created_at, now()),
            COALESCE(updated_at, created_at, now())
        FROM public.pwa_trusted_recipients_296
        ON CONFLICT (id) DO NOTHING;

        GET DIAGNOSTICS inserted = ROW_COUNT;

        INSERT INTO public.kemet_cutover_0299_audit (
            source_table, target_table, source_count,
            inserted_count, skipped_count
        )
        VALUES (
            'pwa_trusted_recipients_296',
            'kemet_trusted_recipients',
            n, inserted, n - inserted
        )
        ON CONFLICT (source_table, target_table) DO NOTHING;
    END IF;
END $$;

-- ---------------------------------------------------------
-- 3. Outbox messages
-- Expected legacy columns:
-- id, user_id, connector_account_id, recipient_id, provider,
-- status, delivery_outcome, message_kind, payload, payload_digest,
-- approval_hash, idempotency_key, attempt_count, max_attempts,
-- provider_message_id, last_error, approved_at, queued_at,
-- sending_started_at, sent_at, completed_at, created_at, updated_at
-- ---------------------------------------------------------

DO $$
DECLARE
    n BIGINT;
    inserted BIGINT;
BEGIN
    IF to_regclass('public.pwa_connector_outbox_294') IS NOT NULL THEN

        IF (
            SELECT count(*)
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = 'pwa_connector_outbox_294'
              AND column_name = ANY (ARRAY[
                'id','user_id','connector_account_id','recipient_id',
                'provider','status','delivery_outcome','message_kind',
                'payload','payload_digest','approval_hash','idempotency_key',
                'attempt_count','max_attempts','provider_message_id',
                'last_error','approved_at','queued_at','sending_started_at',
                'sent_at','completed_at','created_at','updated_at'
              ])
        ) <> 23 THEN
            RAISE EXCEPTION
                '0299: pwa_connector_outbox_294 schema mismatch';
        END IF;

        SELECT count(*) INTO n FROM public.pwa_connector_outbox_294;

        -- Never overwrite a row with a different owner or payload digest.
        IF EXISTS (
            SELECT 1
            FROM public.pwa_connector_outbox_294 old
            JOIN public.kemet_connector_outbox new
              ON new.id = old.id::uuid
            WHERE new.owner_id <> old.user_id::uuid
               OR new.payload_digest <> old.payload_digest
        ) THEN
            RAISE EXCEPTION
                '0299: outbox collision; owner or payload digest differs';
        END IF;

        INSERT INTO public.kemet_connector_outbox (
            id, owner_id, connector_account_id, recipient_id, provider,
            status, delivery_outcome, message_kind, payload,
            payload_digest, approval_hash, idempotency_key,
            attempt_count, max_attempts, provider_message_id,
            last_error, approved_at, queued_at, sending_started_at,
            sent_at, completed_at, created_at, updated_at
        )
        SELECT
            old.id::uuid,
            old.user_id::uuid,
            old.connector_account_id::uuid,
            old.recipient_id::uuid,
            old.provider,

            CASE
                WHEN lower(old.delivery_outcome) = 'uncertain'
                    OR lower(old.status) = 'sending'
                    THEN 'uncertain'
                WHEN old.status IN (
                    'draft','approved','queued','sending',
                    'sent','failed','uncertain','cancelled'
                ) THEN old.status
                ELSE 'failed'
            END,

            CASE
                WHEN lower(old.delivery_outcome) = 'uncertain'
                    OR lower(old.status) = 'sending'
                    THEN 'uncertain'
                WHEN old.delivery_outcome IN (
                    'pending','confirmed','rejected','uncertain'
                ) THEN old.delivery_outcome
                WHEN old.status = 'sent' THEN 'confirmed'
                WHEN old.status = 'failed' THEN 'rejected'
                ELSE 'pending'
            END,

            COALESCE(old.message_kind, 'text'),
            old.payload,
            old.payload_digest,
            old.approval_hash,
            old.idempotency_key,
            COALESCE(old.attempt_count, 0),
            COALESCE(old.max_attempts, 3),
            old.provider_message_id,
            old.last_error,
            old.approved_at,
            old.queued_at,
            old.sending_started_at,
            old.sent_at,
            old.completed_at,
            COALESCE(old.created_at, now()),
            COALESCE(old.updated_at, old.created_at, now())
        FROM public.pwa_connector_outbox_294 old
        ON CONFLICT (id) DO NOTHING;

        GET DIAGNOSTICS inserted = ROW_COUNT;

        INSERT INTO public.kemet_cutover_0299_audit (
            source_table, target_table, source_count,
            inserted_count, skipped_count
        )
        VALUES (
            'pwa_connector_outbox_294',
            'kemet_connector_outbox',
            n, inserted, n - inserted
        )
        ON CONFLICT (source_table, target_table) DO NOTHING;

        -- Explicit quarantine for uncertain and in-flight legacy sends.
        INSERT INTO public.kemet_legacy_uncertain_deliveries_0299 (
            legacy_outbox_id, owner_id, provider,
            payload_digest, legacy_status, reason
        )
        SELECT
            old.id::text,
            old.user_id::uuid,
            old.provider,
            old.payload_digest,
            old.status,
            CASE
                WHEN lower(old.delivery_outcome) = 'uncertain'
                    THEN 'legacy_delivery_outcome_uncertain'
                WHEN lower(old.status) = 'sending'
                    THEN 'legacy_worker_was_in_sending_state'
                ELSE 'legacy_delivery_state_ambiguous'
            END
        FROM public.pwa_connector_outbox_294 old
        WHERE lower(COALESCE(old.delivery_outcome, '')) = 'uncertain'
           OR lower(COALESCE(old.status, '')) = 'sending'
        ON CONFLICT (legacy_outbox_id) DO NOTHING;

        INSERT INTO public.kemet_delivery_safety (
            outbox_id, owner_id, safety_state, source_status, reason
        )
        SELECT
            old.id::uuid,
            old.user_id::uuid,
            'terminal_uncertain',
            old.status,
            'legacy_uncertain_or_in_flight_message'
        FROM public.pwa_connector_outbox_294 old
        WHERE lower(COALESCE(old.delivery_outcome, '')) = 'uncertain'
           OR lower(COALESCE(old.status, '')) = 'sending'
        ON CONFLICT (outbox_id) DO NOTHING;

        UPDATE public.kemet_connector_outbox new
        SET status = 'uncertain',
            delivery_outcome = 'uncertain',
            lease_owner = NULL,
            lease_until = NULL,
            updated_at = now()
        FROM public.pwa_connector_outbox_294 old
        WHERE new.id = old.id::uuid
          AND (
              lower(COALESCE(old.delivery_outcome, '')) = 'uncertain'
              OR lower(COALESCE(old.status, '')) = 'sending'
          );
    END IF;
END $$;

-- ---------------------------------------------------------
-- 4. Delivery events
-- Expected legacy columns:
-- id, outbox_id, provider, event_type, provider_message_id,
-- payload, occurred_at, created_at
-- Account and owner are resolved from the migrated outbox row.
-- ---------------------------------------------------------

DO $$
DECLARE
    n BIGINT;
    inserted BIGINT;
BEGIN
    IF to_regclass('public.pwa_connector_delivery_events_296') IS NOT NULL THEN

        IF (
            SELECT count(*)
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = 'pwa_connector_delivery_events_296'
              AND column_name = ANY (ARRAY[
                'id','outbox_id','provider','event_type',
                'provider_message_id','payload','occurred_at','created_at'
              ])
        ) <> 8 THEN
            RAISE EXCEPTION
                '0299: pwa_connector_delivery_events_296 schema mismatch';
        END IF;

        SELECT count(*) INTO n
        FROM public.pwa_connector_delivery_events_296;

        IF EXISTS (
            SELECT 1
            FROM public.pwa_connector_delivery_events_296 old
            LEFT JOIN public.kemet_connector_outbox o
              ON o.id = old.outbox_id::uuid
            WHERE o.id IS NULL
        ) THEN
            RAISE EXCEPTION
                '0299: delivery event references missing migrated outbox row';
        END IF;

        INSERT INTO public.kemet_delivery_events (
            id, connector_account_id, owner_id, provider,
            outbox_id, source_event_id, event_digest,
            event_type, provider_message_id, payload,
            occurred_at, received_at
        )
        SELECT
            old.id::uuid,
            o.connector_account_id,
            o.owner_id,
            old.provider,
            old.outbox_id::uuid,
            'legacy:' || old.id::text,
            encode(sha256(convert_to(old.payload::text, 'UTF8')), 'hex'),
            old.event_type,
            old.provider_message_id,
            COALESCE(old.payload, '{}'::jsonb),
            COALESCE(old.occurred_at, old.created_at, now()),
            COALESCE(old.created_at, now())
        FROM public.pwa_connector_delivery_events_296 old
        JOIN public.kemet_connector_outbox o
          ON o.id = old.outbox_id::uuid
        ON CONFLICT (id) DO NOTHING;

        GET DIAGNOSTICS inserted = ROW_COUNT;

        INSERT INTO public.kemet_cutover_0299_audit (
            source_table, target_table, source_count,
            inserted_count, skipped_count
        )
        VALUES (
            'pwa_connector_delivery_events_296',
            'kemet_delivery_events',
            n, inserted, n - inserted
        )
        ON CONFLICT (source_table, target_table) DO NOTHING;
    END IF;
END $$;

-- ---------------------------------------------------------
-- 5. Verification before commit
-- ---------------------------------------------------------

DO $$
BEGIN
    -- Every old uncertain/in-flight record must have a quarantine row.
    IF to_regclass('public.pwa_connector_outbox_294') IS NOT NULL THEN
        IF EXISTS (
            SELECT 1
            FROM public.pwa_connector_outbox_294 old
            WHERE lower(COALESCE(old.delivery_outcome, '')) = 'uncertain'
               OR lower(COALESCE(old.status, '')) = 'sending'
            EXCEPT
            SELECT
                q.legacy_outbox_id::uuid,
                q.owner_id,
                q.provider,
                q.legacy_status,
                q.payload_digest,
                NULL::text,
                NULL::text,
                NULL::text,
                NULL::text,
                NULL::text,
                NULL::integer,
                NULL::integer,
                NULL::text,
                NULL::text,
                NULL::timestamptz,
                NULL::timestamptz,
                NULL::timestamptz,
                NULL::timestamptz,
                NULL::timestamptz,
                NULL::timestamptz,
                NULL::timestamptz,
                NULL::timestamptz,
                NULL::timestamptz
            FROM public.kemet_legacy_uncertain_deliveries_0299 q
        ) THEN
            RAISE EXCEPTION
                '0299 verification failed: uncertain legacy row not quarantined';
        END IF;
    END IF;

    IF EXISTS (
        SELECT 1
        FROM public.kemet_connector_outbox
        WHERE delivery_outcome = 'uncertain'
          AND status IN ('approved','queued','sending')
    ) THEN
        RAISE EXCEPTION
            '0299 verification failed: uncertain outbox row remains dispatchable';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM public.kemet_delivery_events e
        LEFT JOIN public.kemet_connector_outbox o
          ON o.id = e.outbox_id
        WHERE o.id IS NULL
    ) THEN
        RAISE EXCEPTION
            '0299 verification failed: orphan delivery event';
    END IF;
END $$;

INSERT INTO public.kemet_schema_migrations(version, details)
VALUES (
    '0299',
    jsonb_build_object(
        'migration', 'legacy_connector_outbox_cutover',
        'legacy_tables_retained', true,
        'uncertain_messages', 'quarantined_and_terminal',
        'delivery_events', 'copied_append_only'
    )
)
ON CONFLICT (version) DO NOTHING;

COMMIT;

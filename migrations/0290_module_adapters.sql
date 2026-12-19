BEGIN;

-- Migration 0290
-- Must run after 0297_unified_core.sql and before 0298_connectors_outbox.sql.
-- Re-runnable: all objects use IF NOT EXISTS.

CREATE TABLE IF NOT EXISTS public.kemet_memory_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    owner_id UUID NOT NULL
        REFERENCES public.kemet_users(id)
        ON DELETE CASCADE,

    memory_type TEXT NOT NULL,
    content TEXT NOT NULL,

    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    archived_at TIMESTAMPTZ NULL,
    deleted_at TIMESTAMPTZ NULL,

    CONSTRAINT kemet_memory_items_type_nonempty
        CHECK (length(trim(memory_type)) > 0),

    CONSTRAINT kemet_memory_items_content_nonempty
        CHECK (length(trim(content)) > 0),

    CONSTRAINT kemet_memory_items_metadata_object
        CHECK (jsonb_typeof(metadata) = 'object'),

    CONSTRAINT kemet_memory_items_timestamps_valid
        CHECK (updated_at >= created_at)
);

CREATE INDEX IF NOT EXISTS ix_kemet_memory_items_owner
    ON public.kemet_memory_items (owner_id);

CREATE INDEX IF NOT EXISTS ix_kemet_memory_items_owner_type
    ON public.kemet_memory_items (owner_id, memory_type);

CREATE INDEX IF NOT EXISTS ix_kemet_memory_items_owner_updated
    ON public.kemet_memory_items (owner_id, updated_at DESC);

CREATE INDEX IF NOT EXISTS ix_kemet_memory_items_active
    ON public.kemet_memory_items (owner_id, updated_at DESC)
    WHERE archived_at IS NULL
      AND deleted_at IS NULL;

CREATE INDEX IF NOT EXISTS ix_kemet_memory_items_metadata_gin
    ON public.kemet_memory_items
    USING GIN (metadata);


CREATE TABLE IF NOT EXISTS public.kemet_vault_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    owner_id UUID NOT NULL
        REFERENCES public.kemet_users(id)
        ON DELETE CASCADE,

    item_id TEXT NOT NULL,

    encrypted_envelope JSONB NOT NULL,

    revision BIGINT NOT NULL DEFAULT 1,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT kemet_vault_items_owner_item_unique
        UNIQUE (owner_id, item_id),

    CONSTRAINT kemet_vault_items_item_id_nonempty
        CHECK (length(trim(item_id)) > 0),

    CONSTRAINT kemet_vault_items_revision_positive
        CHECK (revision > 0),

    CONSTRAINT kemet_vault_items_envelope_object
        CHECK (jsonb_typeof(encrypted_envelope) = 'object'),

    CONSTRAINT kemet_vault_items_timestamps_valid
        CHECK (updated_at >= created_at)
);

CREATE INDEX IF NOT EXISTS ix_kemet_vault_items_owner
    ON public.kemet_vault_items (owner_id);

CREATE INDEX IF NOT EXISTS ix_kemet_vault_items_owner_updated
    ON public.kemet_vault_items (owner_id, updated_at DESC);


-- Record the migration if the migration registry already exists.
-- The registry is created by migration 0299, which runs later.
-- Therefore this migration deliberately does not depend on it.

COMMIT;
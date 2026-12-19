from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class MemoryAdapterError(Exception):
    pass


class MemoryNotFound(MemoryAdapterError):
    pass


class MemoryConflict(MemoryAdapterError):
    pass


class MemoryAdapter:
    """
    Owner-scoped PostgreSQL persistence for KEMET memory items.

    Expected table: kemet_memory_items

    Expected columns:
      id UUID PRIMARY KEY
      owner_id UUID NOT NULL
      memory_type TEXT NOT NULL
      content TEXT NOT NULL
      metadata JSONB NOT NULL DEFAULT '{}'
      created_at TIMESTAMPTZ NOT NULL
      updated_at TIMESTAMPTZ NOT NULL
      archived_at TIMESTAMPTZ NULL
      deleted_at TIMESTAMPTZ NULL

    The adapter stores user-approved memory content. It does not access the
    encrypted Vault and must not be used for passwords, tokens or credentials.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _serialize(row: Any) -> dict:
        # Every caller passes a RowMapping from result.mappings(), which is
        # itself a mapping and has no _mapping attribute; a Row and a plain
        # dict both work through the same expression.
        mapping = getattr(row, "_mapping", row)
        return {
            "id": str(mapping["id"]),
            "memory_type": mapping["memory_type"],
            "content": mapping["content"],
            "metadata": mapping["metadata"] or {},
            "created_at": mapping["created_at"].isoformat()
            if mapping["created_at"] else None,
            "updated_at": mapping["updated_at"].isoformat()
            if mapping["updated_at"] else None,
            "archived_at": mapping["archived_at"].isoformat()
            if mapping["archived_at"] else None,
        }

    async def create(
        self,
        *,
        owner_id: UUID,
        content: str,
        memory_type: str = "fact",
        metadata: dict | None = None,
    ) -> dict:
        content = content.strip()
        memory_type = memory_type.strip()

        if not content:
            raise ValueError("Memory content cannot be empty.")
        if len(content) > 12000:
            raise ValueError("Memory content exceeds the maximum length.")
        if not memory_type or len(memory_type) > 64:
            raise ValueError("Invalid memory type.")

        memory_id = uuid4()
        now = datetime.now(timezone.utc)

        result = await self.session.execute(
            text(
                """
                INSERT INTO kemet_memory_items (
                    id,
                    owner_id,
                    memory_type,
                    content,
                    metadata,
                    created_at,
                    updated_at
                )
                VALUES (
                    :id,
                    :owner_id,
                    :memory_type,
                    :content,
                    CAST(:metadata AS jsonb),
                    :now,
                    :now
                )
                RETURNING
                    id, memory_type, content, metadata,
                    created_at, updated_at, archived_at
                """
            ),
            {
                "id": memory_id,
                "owner_id": owner_id,
                "memory_type": memory_type,
                "content": content,
                "metadata": _json(metadata or {}),
                "now": now,
            },
        )

        row = result.mappings().one()
        await self.session.flush()
        return self._serialize(row)

    async def get(
        self,
        *,
        owner_id: UUID,
        memory_id: UUID,
    ) -> dict:
        result = await self.session.execute(
            text(
                """
                SELECT
                    id, memory_type, content, metadata,
                    created_at, updated_at, archived_at
                FROM kemet_memory_items
                WHERE id = :id
                  AND owner_id = :owner_id
                  AND deleted_at IS NULL
                """
            ),
            {
                "id": memory_id,
                "owner_id": owner_id,
            },
        )

        row = result.mappings().first()
        if row is None:
            raise MemoryNotFound("Memory item was not found.")

        return self._serialize(row)

    async def list(
        self,
        *,
        owner_id: UUID,
        limit: int = 50,
        include_archived: bool = False,
        before: datetime | None = None,
    ) -> list[dict]:
        if not 1 <= limit <= 200:
            raise ValueError("limit must be between 1 and 200.")

        result = await self.session.execute(
            text(
                """
                SELECT
                    id, memory_type, content, metadata,
                    created_at, updated_at, archived_at
                FROM kemet_memory_items
                WHERE owner_id = :owner_id
                  AND deleted_at IS NULL
                  AND (
                        :include_archived
                        OR archived_at IS NULL
                  )
                  AND (
                        CAST(:before AS timestamptz) IS NULL
                        OR created_at < CAST(:before AS timestamptz)
                  )
                ORDER BY created_at DESC, id DESC
                LIMIT :limit
                """
            ),
            {
                "owner_id": owner_id,
                "include_archived": include_archived,
                "before": before,
                "limit": limit,
            },
        )

        return [
            self._serialize(row)
            for row in result.mappings().all()
        ]

    async def update(
        self,
        *,
        owner_id: UUID,
        memory_id: UUID,
        content: str | None = None,
        memory_type: str | None = None,
        metadata: dict | None = None,
    ) -> dict:
        if content is not None:
            content = content.strip()
            if not content:
                raise ValueError("Memory content cannot be empty.")
            if len(content) > 12000:
                raise ValueError("Memory content exceeds the maximum length.")

        if memory_type is not None:
            memory_type = memory_type.strip()
            if not memory_type or len(memory_type) > 64:
                raise ValueError("Invalid memory type.")

        result = await self.session.execute(
            text(
                """
                UPDATE kemet_memory_items
                SET
                    content = COALESCE(:content, content),
                    memory_type = COALESCE(:memory_type, memory_type),
                    metadata = CASE
                        WHEN :metadata_present
                        THEN CAST(:metadata AS jsonb)
                        ELSE metadata
                    END,
                    updated_at = :now
                WHERE id = :id
                  AND owner_id = :owner_id
                  AND deleted_at IS NULL
                RETURNING
                    id, memory_type, content, metadata,
                    created_at, updated_at, archived_at
                """
            ),
            {
                "id": memory_id,
                "owner_id": owner_id,
                "content": content,
                "memory_type": memory_type,
                "metadata_present": metadata is not None,
                "metadata": _json(metadata or {}),
                "now": datetime.now(timezone.utc),
            },
        )

        row = result.mappings().first()
        if row is None:
            raise MemoryNotFound("Memory item was not found.")

        await self.session.flush()
        return self._serialize(row)

    async def archive(
        self,
        *,
        owner_id: UUID,
        memory_id: UUID,
    ) -> dict:
        result = await self.session.execute(
            text(
                """
                UPDATE kemet_memory_items
                SET archived_at = :now,
                    updated_at = :now
                WHERE id = :id
                  AND owner_id = :owner_id
                  AND deleted_at IS NULL
                RETURNING
                    id, memory_type, content, metadata,
                    created_at, updated_at, archived_at
                """
            ),
            {
                "id": memory_id,
                "owner_id": owner_id,
                "now": datetime.now(timezone.utc),
            },
        )

        row = result.mappings().first()
        if row is None:
            raise MemoryNotFound("Memory item was not found.")

        await self.session.flush()
        return self._serialize(row)

    async def restore(
        self,
        *,
        owner_id: UUID,
        memory_id: UUID,
    ) -> dict:
        result = await self.session.execute(
            text(
                """
                UPDATE kemet_memory_items
                SET archived_at = NULL,
                    updated_at = :now
                WHERE id = :id
                  AND owner_id = :owner_id
                  AND deleted_at IS NULL
                RETURNING
                    id, memory_type, content, metadata,
                    created_at, updated_at, archived_at
                """
            ),
            {
                "id": memory_id,
                "owner_id": owner_id,
                "now": datetime.now(timezone.utc),
            },
        )

        row = result.mappings().first()
        if row is None:
            raise MemoryNotFound("Memory item was not found.")

        await self.session.flush()
        return self._serialize(row)

    async def delete(
        self,
        *,
        owner_id: UUID,
        memory_id: UUID,
    ) -> bool:
        result = await self.session.execute(
            text(
                """
                UPDATE kemet_memory_items
                SET deleted_at = :now,
                    updated_at = :now
                WHERE id = :id
                  AND owner_id = :owner_id
                  AND deleted_at IS NULL
                RETURNING id
                """
            ),
            {
                "id": memory_id,
                "owner_id": owner_id,
                "now": datetime.now(timezone.utc),
            },
        )

        deleted = result.first() is not None
        await self.session.flush()
        return deleted


def _json(value: dict) -> str:
    import json
    return json.dumps(
        value,
        ensure_ascii=False,
        separators=(",", ":"),
    )
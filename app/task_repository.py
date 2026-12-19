from __future__ import annotations

import json
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class TaskRepositoryError(Exception):
    pass


class TaskNotFound(TaskRepositoryError):
    pass


class TaskConflict(TaskRepositoryError):
    pass


class TaskRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _task(row: Any) -> dict[str, Any]:
        return {
            "id": row["id"],
            "owner_id": row["owner_id"],
            "task_type": row["task_type"],
            "payload": row["payload"],
            "result": row["result"],
            "status": row["status"],
            "idempotency_key": row["idempotency_key"],
            "attempt_count": row["attempt_count"],
            "max_attempts": row["max_attempts"],
            "lease_owner": row["lease_owner"],
            "lease_until": row["lease_until"],
            "scheduled_at": row["scheduled_at"],
            "started_at": row["started_at"],
            "completed_at": row["completed_at"],
            "last_error": row["last_error"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    async def create(
        self,
        *,
        owner_id: UUID,
        task_type: str,
        payload: dict[str, Any],
        idempotency_key: str | None = None,
        max_attempts: int = 3,
        scheduled_at: Any = None,
    ) -> dict[str, Any]:
        task_type = task_type.strip()

        if not task_type:
            raise ValueError("task_type is required.")

        if not isinstance(payload, dict):
            raise ValueError("payload must be an object.")

        if not 1 <= max_attempts <= 10:
            raise ValueError("max_attempts must be between 1 and 10.")

        result = await self.session.execute(
            text(
                """
                INSERT INTO public.kemet_tasks (
                    id,
                    owner_id,
                    task_type,
                    payload,
                    idempotency_key,
                    max_attempts,
                    scheduled_at
                )
                VALUES (
                    :id,
                    :owner_id,
                    :task_type,
                    CAST(:payload AS jsonb),
                    :idempotency_key,
                    :max_attempts,
                    COALESCE(:scheduled_at, NOW())
                )
                ON CONFLICT (owner_id, idempotency_key)
                    WHERE idempotency_key IS NOT NULL
                DO NOTHING
                RETURNING *
                """
            ),
            {
                "id": uuid4(),
                "owner_id": owner_id,
                "task_type": task_type,
                "payload": json.dumps(payload),
                "idempotency_key": idempotency_key,
                "max_attempts": max_attempts,
                "scheduled_at": scheduled_at,
            },
        )

        row = result.mappings().first()

        if row is None and idempotency_key is not None:
            result = await self.session.execute(
                text(
                    """
                    SELECT *
                    FROM public.kemet_tasks
                    WHERE owner_id = :owner_id
                      AND idempotency_key = :idempotency_key
                    LIMIT 1
                    """
                ),
                {
                    "owner_id": owner_id,
                    "idempotency_key": idempotency_key,
                },
            )
            row = result.mappings().first()

        if row is None:
            await self.session.rollback()
            raise TaskConflict("Task could not be created.")

        await self.session.commit()
        return self._task(row)

    async def get(
        self,
        *,
        owner_id: UUID,
        task_id: UUID,
    ) -> dict[str, Any] | None:
        result = await self.session.execute(
            text(
                """
                SELECT *
                FROM public.kemet_tasks
                WHERE id = :task_id
                  AND owner_id = :owner_id
                LIMIT 1
                """
            ),
            {"task_id": task_id, "owner_id": owner_id},
        )

        row = result.mappings().first()
        return self._task(row) if row else None

    async def list_owned(
        self,
        *,
        owner_id: UUID,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        allowed = {
            "queued",
            "running",
            "succeeded",
            "failed",
            "cancelled",
        }

        if status is not None and status not in allowed:
            raise ValueError("Invalid task status.")

        clauses = ["owner_id = :owner_id"]
        params: dict[str, Any] = {
            "owner_id": owner_id,
            "limit": max(1, min(limit, 200)),
            "offset": max(0, offset),
        }

        if status:
            clauses.append("status = :status")
            params["status"] = status

        result = await self.session.execute(
            text(
                f"""
                SELECT *
                FROM public.kemet_tasks
                WHERE {" AND ".join(clauses)}
                ORDER BY created_at DESC, id DESC
                LIMIT :limit OFFSET :offset
                """
            ),
            params,
        )

        return [self._task(row) for row in result.mappings().all()]

    async def cancel(
        self,
        *,
        owner_id: UUID,
        task_id: UUID,
    ) -> bool:
        result = await self.session.execute(
            text(
                """
                UPDATE public.kemet_tasks
                SET
                    status = 'cancelled',
                    completed_at = NOW(),
                    lease_owner = NULL,
                    lease_until = NULL,
                    updated_at = NOW()
                WHERE id = :task_id
                  AND owner_id = :owner_id
                  AND status = 'queued'
                """
            ),
            {"task_id": task_id, "owner_id": owner_id},
        )

        await self.session.commit()
        return bool(result.rowcount)

    async def claim_one(
        self,
        *,
        worker_id: str,
        lease_seconds: int = 60,
    ) -> dict[str, Any] | None:
        if not worker_id.strip():
            raise ValueError("worker_id is required.")

        lease_seconds = max(10, min(lease_seconds, 3600))

        result = await self.session.execute(
            text(
                """
                WITH candidate AS (
                    SELECT id
                    FROM public.kemet_tasks
                    WHERE status = 'queued'
                      AND scheduled_at <= NOW()
                      AND attempt_count < max_attempts
                    ORDER BY scheduled_at, created_at, id
                    FOR UPDATE SKIP LOCKED
                    LIMIT 1
                )
                UPDATE public.kemet_tasks AS task
                SET
                    status = 'running',
                    lease_owner = :worker_id,
                    lease_until = NOW()
                        + (:lease_seconds * INTERVAL '1 second'),
                    attempt_count = attempt_count + 1,
                    started_at = COALESCE(started_at, NOW()),
                    updated_at = NOW()
                FROM candidate
                WHERE task.id = candidate.id
                RETURNING task.*
                """
            ),
            {
                "worker_id": worker_id,
                "lease_seconds": lease_seconds,
            },
        )

        row = result.mappings().first()
        await self.session.commit()
        return self._task(row) if row else None

    async def complete(
        self,
        *,
        task_id: UUID,
        worker_id: str,
        result_data: dict[str, Any],
    ) -> bool:
        result = await self.session.execute(
            text(
                """
                UPDATE public.kemet_tasks
                SET
                    status = 'succeeded',
                    result = CAST(:result AS jsonb),
                    completed_at = NOW(),
                    lease_owner = NULL,
                    lease_until = NULL,
                    last_error = NULL,
                    updated_at = NOW()
                WHERE id = :task_id
                  AND status = 'running'
                  AND lease_owner = :worker_id
                  AND lease_until > NOW()
                """
            ),
            {
                "task_id": task_id,
                "worker_id": worker_id,
                "result": json.dumps(result_data),
            },
        )

        await self.session.commit()
        return bool(result.rowcount)

    async def fail(
        self,
        *,
        task_id: UUID,
        worker_id: str,
        error: str,
        retry_delay_seconds: int = 30,
    ) -> str | None:
        delay = max(1, min(retry_delay_seconds, 86400))

        result = await self.session.execute(
            text(
                """
                UPDATE public.kemet_tasks
                SET
                    status = CASE
                        WHEN attempt_count < max_attempts
                        THEN 'queued'
                        ELSE 'failed'
                    END,
                    scheduled_at = CASE
                        WHEN attempt_count < max_attempts
                        THEN NOW() + (:delay * INTERVAL '1 second')
                        ELSE scheduled_at
                    END,
                    completed_at = CASE
                        WHEN attempt_count < max_attempts
                        THEN NULL
                        ELSE NOW()
                    END,
                    lease_owner = NULL,
                    lease_until = NULL,
                    last_error = :error,
                    updated_at = NOW()
                WHERE id = :task_id
                  AND status = 'running'
                  AND lease_owner = :worker_id
                  AND lease_until > NOW()
                RETURNING status
                """
            ),
            {
                "task_id": task_id,
                "worker_id": worker_id,
                "delay": delay,
                "error": error[:2000],
            },
        )

        row = result.mappings().first()
        await self.session.commit()
        return row["status"] if row else None

    async def renew_lease(
        self,
        *,
        task_id: UUID,
        worker_id: str,
        lease_seconds: int = 60,
    ) -> bool:
        lease_seconds = max(10, min(lease_seconds, 3600))

        result = await self.session.execute(
            text(
                """
                UPDATE public.kemet_tasks
                SET
                    lease_until = NOW()
                        + (:lease_seconds * INTERVAL '1 second'),
                    updated_at = NOW()
                WHERE id = :task_id
                  AND status = 'running'
                  AND lease_owner = :worker_id
                  AND lease_until > NOW()
                """
            ),
            {
                "task_id": task_id,
                "worker_id": worker_id,
                "lease_seconds": lease_seconds,
            },
        )

        await self.session.commit()
        return bool(result.rowcount)

    async def recover_expired_leases(self) -> int:
        """
        Recover expired worker leases.

        A task is requeued only while attempts remain. Exhausted tasks
        become failed. This is safe for internal task handlers; handlers
        that cause external side effects must implement their own
        idempotency and reconciliation.
        """
        result = await self.session.execute(
            text(
                """
                UPDATE public.kemet_tasks
                SET
                    status = CASE
                        WHEN attempt_count < max_attempts
                        THEN 'queued'
                        ELSE 'failed'
                    END,
                    completed_at = CASE
                        WHEN attempt_count < max_attempts
                        THEN NULL
                        ELSE NOW()
                    END,
                    lease_owner = NULL,
                    lease_until = NULL,
                    last_error = COALESCE(
                        last_error,
                        'Worker lease expired.'
                    ),
                    updated_at = NOW()
                WHERE status = 'running'
                  AND lease_until <= NOW()
                """
            )
        )

        await self.session.commit()
        return result.rowcount or 0
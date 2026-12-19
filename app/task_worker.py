from __future__ import annotations

import asyncio
import logging
import os
import socket
from collections.abc import Awaitable, Callable
from typing import Any
from uuid import UUID

from app.db import SessionFactory
from app.task_repository import TaskRepository


logger = logging.getLogger(__name__)

TaskHandler = Callable[
    [dict[str, Any], UUID],
    Awaitable[dict[str, Any]],
]


class _LeaseLost(Exception):
    pass


class TaskWorker:
    """
    Database-backed task worker.

    Handlers must be explicitly registered. The worker never evaluates
    code supplied in a task payload and never imports arbitrary modules
    based on task data.
    """

    def __init__(
        self,
        *,
        session_factory: Any = SessionFactory,
        handlers: dict[str, TaskHandler],
        worker_id: str | None = None,
        lease_seconds: int = 60,
        poll_seconds: float = 2.0,
    ):
        self.session_factory = session_factory
        self.handlers = dict(handlers)
        self.worker_id = worker_id or (
            f"{socket.gethostname()}-{os.getpid()}"
        )
        self.lease_seconds = max(10, min(lease_seconds, 3600))
        self.poll_seconds = max(0.25, poll_seconds)
        self._stopping = False

        if not self.handlers:
            raise ValueError("At least one task handler must be registered.")

    async def _renew_while_running(
        self,
        task_id: UUID,
        handler_task: asyncio.Task,
    ) -> bool:
        interval = self.lease_seconds / 3

        while not handler_task.done():
            await asyncio.sleep(interval)

            async with self.session_factory() as session:
                renewed = await TaskRepository(session).renew_lease(
                    task_id=task_id,
                    worker_id=self.worker_id,
                    lease_seconds=self.lease_seconds,
                )

            if not renewed:
                return False

        return True

    async def _run_with_lease(
        self,
        task_id: UUID,
        handler: TaskHandler,
        payload: dict[str, Any],
        owner_id: UUID,
    ) -> dict[str, Any]:
        handler_task = asyncio.create_task(
            handler(payload, owner_id)
        )

        heartbeat_task = asyncio.create_task(
            self._renew_while_running(task_id, handler_task)
        )

        try:
            done, _ = await asyncio.wait(
                {handler_task, heartbeat_task},
                return_when=asyncio.FIRST_COMPLETED,
            )

            if heartbeat_task in done:
                if not heartbeat_task.result():
                    raise _LeaseLost(
                        f"Lease lost for task {task_id}."
                    )

            return await handler_task

        finally:
            if not handler_task.done():
                handler_task.cancel()

            if not heartbeat_task.done():
                heartbeat_task.cancel()

            await asyncio.gather(
                handler_task,
                heartbeat_task,
                return_exceptions=True,
            )

    async def run_once(self) -> bool:
        async with self.session_factory() as session:
            await TaskRepository(session).recover_expired_leases()

        async with self.session_factory() as session:
            repository = TaskRepository(session)

            task = await repository.claim_one(
                worker_id=self.worker_id,
                lease_seconds=self.lease_seconds,
            )

        if task is None:
            return False

        task_id = task["id"]
        task_type = task["task_type"]
        owner_id = task["owner_id"]

        handler = self.handlers.get(task_type)

        if handler is None:
            async with self.session_factory() as session:
                await TaskRepository(session).fail(
                    task_id=task_id,
                    worker_id=self.worker_id,
                    error=f"No handler registered for task type: {task_type}",
                    retry_delay_seconds=86400,
                )
            return True

        try:
            result = await self._run_with_lease(
                task_id,
                handler,
                task["payload"],
                owner_id,
            )

            if not isinstance(result, dict):
                raise TypeError("Task handlers must return a dictionary.")

            async with self.session_factory() as session:
                completed = await TaskRepository(session).complete(
                    task_id=task_id,
                    worker_id=self.worker_id,
                    result_data=result,
                )

            if not completed:
                logger.warning(
                    "Task %s completed after its lease was lost.",
                    task_id,
                )

        except _LeaseLost:
            logger.warning(
                "Task %s execution stopped because its lease was lost.",
                task_id,
            )

        except asyncio.CancelledError:
            raise

        except Exception as exc:
            logger.exception("Task %s failed.", task_id)

            async with self.session_factory() as session:
                await TaskRepository(session).fail(
                    task_id=task_id,
                    worker_id=self.worker_id,
                    error=f"{type(exc).__name__}: {exc}",
                )

        return True

    async def run_forever(self) -> None:
        self._stopping = False

        while not self._stopping:
            try:
                did_work = await self.run_once()

                if not did_work:
                    await asyncio.sleep(self.poll_seconds)

            except asyncio.CancelledError:
                raise

            except Exception:
                logger.exception("Task worker iteration failed.")
                await asyncio.sleep(self.poll_seconds)

    def stop(self) -> None:
        self._stopping = True

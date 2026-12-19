"""Run the delivery worker loop inside the web server process.

Switch: KEMET_EMBED_WORKER=true. With it on, one service (the web server)
is enough on a host: approved messages, reminders and rings are handled by
a background task that lives and dies with the server. With it off (the
default) nothing changes and scripts/run_worker.py runs as its own process.

Use ONE of the two. Also run the server as a single process (no
--workers N), or each process would start its own loop.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from typing import Any

logger = logging.getLogger(__name__)


async def embedded_worker_loop(stop: asyncio.Event, *, poll_seconds: float) -> None:
    # Imported here so the web server does not load worker code when off.
    from scripts import run_worker

    worker = run_worker.build_worker()
    print(json.dumps({"embedded_worker": "started"}), flush=True)
    while not stop.is_set():
        await run_worker.beat()
        try:
            await run_worker.run_once(worker)
        except Exception as exc:  # keep the loop alive on a bad row
            logger.warning("embedded worker pass failed: %s", type(exc).__name__)
        with contextlib.suppress(asyncio.TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=poll_seconds)


def start(settings: Any) -> tuple[asyncio.Task, asyncio.Event] | None:
    if not getattr(settings, "embed_worker", False):
        return None
    stop = asyncio.Event()
    task = asyncio.create_task(
        embedded_worker_loop(stop, poll_seconds=float(settings.worker_poll_seconds))
    )
    return task, stop


async def shutdown(handle: tuple[asyncio.Task, asyncio.Event] | None) -> None:
    if handle is None:
        return
    task, stop = handle
    stop.set()
    try:
        await asyncio.wait_for(task, timeout=5)
    except (asyncio.TimeoutError, Exception):
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await task

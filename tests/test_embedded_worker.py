import asyncio
from types import SimpleNamespace

import pytest

from app import embedded_worker


def test_off_by_default_starts_nothing():
    assert embedded_worker.start(SimpleNamespace(embed_worker=False, worker_poll_seconds=1)) is None


async def test_loop_beats_runs_passes_survives_errors_and_stops(monkeypatch):
    from scripts import run_worker

    calls = {"beat": 0, "run": 0}

    async def beat():
        calls["beat"] += 1

    async def run_once(worker):
        calls["run"] += 1
        if calls["run"] == 1:
            raise RuntimeError("bad row")
        return 0

    monkeypatch.setattr(run_worker, "beat", beat)
    monkeypatch.setattr(run_worker, "run_once", run_once)
    monkeypatch.setattr(run_worker, "build_worker", lambda: object())

    handle = embedded_worker.start(SimpleNamespace(embed_worker=True, worker_poll_seconds=0.05))
    assert handle is not None
    await asyncio.sleep(0.3)
    await embedded_worker.shutdown(handle)
    assert calls["beat"] >= 2 and calls["run"] >= 2
    assert handle[0].done()

"""الفحص الليلي: بعد منتصف الليل، مرة واحدة في اليوم، وبحد زمني."""

import datetime as dt

import pytest

from app import nightly_health, tool_health


def setup_function():
    nightly_health.reset()


def test_it_does_not_run_before_three_am():
    assert nightly_health.due(dt.datetime(2026, 12, 15, 1, 0)) is False
    assert nightly_health.due(dt.datetime(2026, 12, 15, 3, 1)) is True


@pytest.mark.asyncio
async def test_it_runs_once_per_day(db_session_factory, monkeypatch):
    calls = {"n": 0}

    async def fake_report(session):
        calls["n"] += 1
        return {"ran": 1, "passed": 1, "failed": [], "disabled": []}

    monkeypatch.setattr(tool_health, "report", fake_report)
    async with db_session_factory() as session:
        first = await nightly_health.run_once(session, dt.datetime(2026, 12, 15, 3, 30))
        second = await nightly_health.run_once(session, dt.datetime(2026, 12, 15, 4, 0))

    assert first is not None and second is None
    assert calls["n"] == 1


@pytest.mark.asyncio
async def test_a_slow_run_is_cut_off_and_recorded(db_session_factory, monkeypatch):
    import asyncio

    async def slow_report(session):
        await asyncio.sleep(5)
        return {}

    monkeypatch.setattr(tool_health, "report", slow_report)
    monkeypatch.setenv("KEMET_NIGHTLY_MAX_SECONDS", "0.05")
    async with db_session_factory() as session:
        report = await nightly_health.run_once(session, dt.datetime(2026, 12, 16, 3, 30))

    assert report["timed_out"] is True


@pytest.mark.asyncio
async def test_a_crash_does_not_raise(db_session_factory, monkeypatch):
    async def broken_report(session):
        raise RuntimeError("وقعت")

    monkeypatch.setattr(tool_health, "report", broken_report)
    async with db_session_factory() as session:
        report = await nightly_health.run_once(session, dt.datetime(2026, 12, 17, 3, 30))

    assert report is None


def test_the_switch_is_on_by_default_and_can_be_turned_off(monkeypatch):
    monkeypatch.delenv("KEMET_NIGHTLY_HEALTH", raising=False)
    assert nightly_health.enabled() is True
    monkeypatch.setenv("KEMET_NIGHTLY_HEALTH", "0")
    assert nightly_health.enabled() is False

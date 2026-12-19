"""عدّاد رسائل واتساب الصادرة + السقف الشهري."""

import pytest

from app.brain import whatsapp_quota


def test_cap_and_warning_come_from_environment(monkeypatch):
    monkeypatch.setenv("KEMET_WHATSAPP_MONTHLY_CAP", "50")
    monkeypatch.setenv("KEMET_WHATSAPP_WARN_AT", "45")
    assert whatsapp_quota.cap() == 50
    assert whatsapp_quota.warn_at() == 45


@pytest.mark.asyncio
async def test_below_the_warning_nothing_is_flagged(monkeypatch):
    async def fake_count():
        return 10

    monkeypatch.setattr(whatsapp_quota, "month_count", fake_count)
    decision = await whatsapp_quota.decision()
    assert decision["allowed"] is True
    assert decision["warn"] is False
    assert decision["remaining"] == 990


@pytest.mark.asyncio
async def test_near_the_cap_warns_but_still_sends(monkeypatch):
    async def fake_count():
        return 950

    monkeypatch.setattr(whatsapp_quota, "month_count", fake_count)
    decision = await whatsapp_quota.decision()
    assert decision["allowed"] is True
    assert decision["warn"] is True
    assert decision["remaining"] == 50


@pytest.mark.asyncio
async def test_at_the_cap_sending_stops(monkeypatch):
    async def fake_count():
        return 1000

    monkeypatch.setattr(whatsapp_quota, "month_count", fake_count)
    decision = await whatsapp_quota.decision()
    assert decision["allowed"] is False
    assert decision["remaining"] == 0
    assert "موقوف" in decision["reason"]


@pytest.mark.asyncio
async def test_a_broken_counter_does_not_kill_the_channel(monkeypatch):
    async def boom():
        raise RuntimeError("db down")

    monkeypatch.setattr(whatsapp_quota, "month_count", boom)
    decision = await whatsapp_quota.decision()
    assert decision["allowed"] is True
    assert decision["degraded"] is True


def test_every_send_goes_through_the_counter():
    """الحاجز والعدّاد جوه نقطة الإرسال الوحيدة — الاختبار بيفشل لو اتشالوا."""
    from pathlib import Path

    source = (Path(__file__).resolve().parent.parent /
              "app" / "adapters" / "whatsapp.py").read_text(encoding="utf-8")
    assert "whatsapp_quota.decision()" in source
    assert "whatsapp_quota.record(" in source

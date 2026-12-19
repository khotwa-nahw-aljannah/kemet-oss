"""d14-4، d14-5، ورسالة رفض الصوت (d14-1ب).

القواعد تحت الاختبار: المشغّل اللي مالوش عنوان بيوقف التنفيذ بدل ما يفترض
الأمان، الحجز على السقف بيترجع لو الإرسال فشل، ورفض الصوت بيقول للطالب
حاجة ينفّعها.
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kemet_ext import browser_agent, proactive


class NoUrlDriver:
    """مشغّل مالوش عنوان حالي، زي ما كان بيحصل قبل الإصلاح."""

    def __init__(self):
        self.actions = []

    def goto(self, url):
        self.actions.append(("goto", url))

    def click(self, selector):
        self.actions.append(("click", selector))

    def type(self, selector, text):
        self.actions.append(("type", selector, text))

    def scroll(self, dy):
        self.actions.append(("scroll", dy))

    def text(self):
        return ""

    def screenshot(self):
        return b""

    def close(self):
        pass


class UrlDriver(NoUrlDriver):
    def __init__(self, url):
        super().__init__()
        self._url = url

    @property
    def current_url(self):
        return self._url


def _policy():
    return browser_agent.Policy(max_steps=3)


def test_d14_4_a_driver_without_a_url_stops_the_run():
    agent = browser_agent.Agent(driver=NoUrlDriver(), policy=_policy())

    result = agent.run([browser_agent.Step("goto", "https://example.com/")])

    assert result.stopped == "blocked"
    assert "العنوان" in result.reason


def test_d14_4_a_redirect_to_an_outside_domain_is_blocked():
    agent = browser_agent.Agent(
        driver=UrlDriver("https://evil.test/landing"), policy=_policy()
    )

    result = agent.run([browser_agent.Step("goto", "https://example.com/")])

    assert result.stopped == "blocked"
    assert "evil.test" in result.reason


def test_d14_4_an_allowed_landing_page_passes():
    agent = browser_agent.Agent(
        driver=UrlDriver("https://example.com/inside"), policy=_policy()
    )

    result = agent.run([browser_agent.Step("goto", "https://example.com/")])

    assert result.stopped != "blocked"


def test_d14_5_the_decision_alone_records_nothing():
    store = _MemoryStore()
    memory = proactive.Remembered(store)
    now = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
    candidate = proactive.Candidate(
        kind="study", text="راجع النحو عشر دقايق", due_at=now
    )

    decision = memory.decide_for(
        "ahmed", now, candidates=(candidate,), env={"KEMET_PROACTIVE": "1"}
    )

    assert decision.send is True
    assert memory.state("ahmed")["sent_today"] == 0


def test_d14_5_recording_happens_only_after_a_real_send():
    store = _MemoryStore()
    memory = proactive.Remembered(store)
    now = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
    candidate = proactive.Candidate(
        kind="study", text="راجع النحو عشر دقايق", due_at=now
    )
    decision = memory.decide_for(
        "ahmed", now, candidates=(candidate,), env={"KEMET_PROACTIVE": "1"}
    )

    memory.record_sent("ahmed", decision, now)

    state = memory.state("ahmed")
    assert state["sent_today"] == 1
    assert state["sent_keys"]


def test_d14_1b_the_refusal_line_is_actionable():
    from app import transcribe as app_transcribe

    assert "ابعت كتابة" in app_transcribe.VOICE_REFUSED_LINE
    assert app_transcribe.VOICE_REFUSED_LINE.strip()


class _MemoryStore:
    """أبسط مخزن للحالة: dict في الذاكرة، بلا تشفير ولا قرص."""

    def __init__(self):
        self.data = {}

    def get(self, person, key, default=None):
        return self.data.get((person, key), default)

    def set(self, person, key, value):
        self.data[(person, key)] = value

    def update(self, person, key, change):
        self.data[(person, key)] = change(self.data.get((person, key)))
        return self.data[(person, key)]

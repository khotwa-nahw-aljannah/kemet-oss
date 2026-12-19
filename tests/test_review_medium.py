"""بنود المراجعة المتوسطة d14-6 وd14-8 وd14-9 وd14-13.

كل اختبار هنا بيفشل على الكود القديم وبيعدّي بعد الإصلاح.
"""
from __future__ import annotations

import os
import stat
from datetime import datetime, timedelta, timezone

import pytest

from kemet_ext import browser_agent, proactive, speech
from kemet_ext import transcribe as rules_transcribe

NOW = datetime(2026, 12, 13, 15, 0, tzinfo=timezone.utc)
OPEN = {proactive.FLAG: "1"}


def cand(text="مذاكرة الفيزياء", kind="task_due", due="past", key="k1"):
    if due == "past":
        due = NOW - timedelta(minutes=5)
    return proactive.Candidate(kind, text, due, key)


class BrokenStore:
    """مخزن بيرمي استثناء في القراءة (قاعدة واقعة، ملف تالف…)."""

    def get(self, person, namespace, default=None):
        raise RuntimeError("database is down")

    def set(self, *args, **kwargs):
        raise RuntimeError("database is down")


class OkStore:
    def __init__(self):
        self.data = {}

    def get(self, person, namespace, default=None):
        return self.data.get((person, namespace), default)

    def set(self, person, namespace, value):
        self.data[(person, namespace)] = value

    def update(self, person, namespace, change):
        self.data[(person, namespace)] = change(self.data.get((person, namespace)))


def test_d14_8_an_unreadable_state_does_not_reset_the_daily_cap():
    """قبل الإصلاح: أي خطأ قراءة كان بيرجّع {}، يعني السقف اتصفّر وبيتبعت تاني."""
    remembered = proactive.Remembered(BrokenStore())

    with pytest.raises(proactive.StateUnavailable):
        remembered.state("ahmed")


def test_d14_8_nothing_is_sent_when_the_state_cannot_be_read():
    remembered = proactive.Remembered(BrokenStore())

    decision = remembered.decide_for("ahmed", NOW, candidates=[cand()], env=OPEN)

    assert decision.send is False
    assert "الحالة مش متاحة" in decision.reason


def test_d14_8_a_healthy_store_still_sends():
    """الإصلاح ماينفعش يقفل الإرسال العادي."""
    remembered = proactive.Remembered(OkStore())

    decision = remembered.decide_for("ahmed", NOW, candidates=[cand()], env=OPEN)

    assert decision.send is True


def test_d14_9_an_approval_request_without_an_owner_is_refused():
    """قبل الإصلاح: الطلب بيتعمل، و«أيوه» بترفضه للأبد لأنه مالوش صاحب."""
    approvals = proactive.Approvals()
    proposal = proactive.Proposal(key="k1", text="مذاكرة الفيزياء؟")

    with pytest.raises(ValueError):
        approvals.open(proposal)
    with pytest.raises(ValueError):
        approvals.open(proposal, person_id="   ")


def test_d14_9_a_request_with_an_owner_is_accepted_by_that_owner():
    approvals = proactive.Approvals()
    proposal = proactive.Proposal(key="k1", text="مذاكرة الفيزياء؟")

    request_id = approvals.open(proposal, person_id="ahmed", now=NOW)
    accepted = approvals.accept(request_id, confirmed=True, person_id="ahmed", now=NOW)

    assert accepted.key == "k1"


def test_d14_13_long_text_is_split_whole_not_cut_silently():
    """قبل الإصلاح: النص كان بيتقص عند ٣٠٠٠ حرف من غير أي إشارة."""
    body = "جملة رقم واحد. " * 400          # ~٦٠٠٠ حرف
    sentences = speech.split_sentences(body)

    assert sum(len(s) for s in sentences) > speech.MAX_SPEECH_CHARS


def test_d14_13_the_plan_says_when_part_of_the_text_is_not_spoken():
    body = "جملة رقم واحد. " * 400
    plan = speech.plan(body)

    assert plan.truncated is True
    assert plan.segments[-1].text == speech.TRUNCATED_NOTE


def test_d14_13_short_text_is_not_marked_as_truncated():
    plan = speech.plan("ازيك يا أحمد. عامل إيه؟")

    assert plan.truncated is False
    assert all(s.text != speech.TRUNCATED_NOTE for s in plan.segments)


class FakeDriver:
    def screenshot(self):
        return b"\x89PNG\r\n\x1a\n" + b"0" * 32


def test_d14_6_page_screenshots_are_private_on_disk(tmp_path):
    """قبل الإصلاح: الصورة كانت بتتكتب بصلاحيات الملف الافتراضية (0644)."""
    out_dir = tmp_path / "shots"
    log = browser_agent.StepLog(index=0, action="screenshot", status="ok")

    browser_agent.Agent(driver=FakeDriver(), out_dir=str(out_dir))._snap(0, log)

    mode = stat.S_IMODE(os.stat(log.screenshot_path).st_mode)
    assert mode == 0o600
    assert stat.S_IMODE(os.stat(out_dir).st_mode) == 0o700


def test_d14_11_the_audio_limits_are_one_rule_not_two():
    """قبل الإصلاح: app كان ٤ ميجا/١٨٠ث وkemet_ext ٢٥ ميجا/٣٠٠ث."""
    from app.config import Settings

    settings = Settings()

    assert settings.stt_max_bytes == rules_transcribe.MAX_BYTES
    assert settings.stt_max_seconds == rules_transcribe.MAX_SECONDS


def test_d14_12_a_slow_dns_lookup_gives_up_instead_of_hanging():
    """قبل الإصلاح: socket.getaddrinfo كان بيتنادى متزامن بلا مهلة."""
    import time as _time

    def slow(host, port):
        _time.sleep(1.0)
        return []

    start = _time.time()
    with pytest.raises(browser_agent.HostLookupFailed):
        browser_agent.resolve_host("example.com", slow, timeout=0.2)
    assert _time.time() - start < 0.8


def test_d14_12_a_dns_problem_is_not_reported_as_a_blocked_address():
    """«مش بيتحل» مش «ممنوع»: الرسالة لازم تفرّق بينهم."""
    def failing(host, port):
        raise OSError("dns is down")

    ok, why = browser_agent.safe_url("http://example.com/x", resolver=failing)

    assert ok is False
    assert "مشكلة شبكة" in why
    assert "ممنوع" not in why


def test_d14_12_a_private_address_is_still_refused_as_blocked():
    def private(host, port):
        return [(2, 1, 6, "", ("10.0.0.5", 0))]

    ok, why = browser_agent.safe_url("http://internal.example/x", resolver=private)

    assert ok is False
    assert "داخلي" in why


# بند المراجعة px-3-4 — الدليل على إنه مقفول
def test_d14_10_a_pending_approval_survives_a_restart():
    """قبل الإصلاح: `_pending` dict في العملية، فأي إعادة تشغيل بتضيّع الطلب."""
    store = OkStore()
    proposal = proactive.Proposal(key="k1", text="مذاكرة الفيزياء؟", action="task_due")

    first = proactive.Approvals(store=store)
    request_id = first.open(proposal, person_id="ahmed", now=NOW)

    second = proactive.Approvals(store=store)      # عملية جديدة، ذاكرة فاضية
    accepted = second.accept(request_id, confirmed=True, person_id="ahmed", now=NOW)

    assert accepted.key == "k1"


def test_d14_10_an_expired_request_is_not_accepted_after_a_restart():
    store = OkStore()
    proposal = proactive.Proposal(key="k1", text="مذاكرة الفيزياء؟")

    first = proactive.Approvals(store=store, ttl_minutes=15)
    request_id = first.open(proposal, person_id="ahmed", now=NOW)

    later = NOW + timedelta(minutes=30)
    second = proactive.Approvals(store=store, ttl_minutes=15)
    with pytest.raises(proactive.ApprovalError):
        second.accept(request_id, confirmed=True, person_id="ahmed", now=later)


def test_d14_10_another_person_still_cannot_accept_a_persisted_request():
    store = OkStore()
    proposal = proactive.Proposal(key="k1", text="مذاكرة الفيزياء؟")

    first = proactive.Approvals(store=store)
    request_id = first.open(proposal, person_id="ahmed", now=NOW)

    second = proactive.Approvals(store=store)
    with pytest.raises(proactive.ApprovalError):
        second.accept(request_id, confirmed=True, person_id="someone-else", now=NOW)


def test_d14_14_a_note_is_display_text_not_a_danger_word():
    """قبل الإصلاح: الملاحظة كانت بتتفحص كأنها فعل، فشرح زي ده كان بيوقف read."""
    step = browser_agent.Step("read", note="الخطوة دي قراءة بس — مش ادفع ولا اشتري")

    assert browser_agent.needs_approval(step) == ""


def test_d14_14_a_danger_word_in_the_action_still_counts():
    step = browser_agent.Step("click", "#pay-now")

    assert browser_agent.needs_approval(step) != ""


def test_d14_16_the_oldest_due_candidate_is_picked_first():
    """قبل الإصلاح: أول واحد في ترتيب المستدعي، مش الأقدم استحقاقًا."""
    recent = proactive.Candidate("task_due", "حديث", NOW - timedelta(minutes=5), "k2")
    old = proactive.Candidate("task_due", "قديم", NOW - timedelta(hours=5), "k1")

    picked = proactive._pick([recent, old], NOW)

    assert picked.key == "k1"


def test_d14_16_a_task_due_beats_a_reminder_at_the_same_time():
    reminder = proactive.Candidate("reminder", "تذكير", NOW - timedelta(hours=1), "k9")
    task = proactive.Candidate("task_due", "مهمة", NOW - timedelta(hours=1), "k8")

    assert proactive._pick([reminder, task], NOW).key == "k8"

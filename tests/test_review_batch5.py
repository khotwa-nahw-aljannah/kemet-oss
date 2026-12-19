"""دفعة خامسة: مبادرة دقيقة، tutor مايعلّقش، وفحص صدق متوصّل."""
from __future__ import annotations

from datetime import timedelta

import pytest

from kemet_ext import entry, honesty, proactive, tutor


NOW = proactive.__dict__.get("datetime").utcnow  # noqa: F841 — للتوضيح فقط


# ------------------------------------------------------- px-3-9
def test_a_due_candidate_is_picked():
    from datetime import datetime

    moment = datetime(2026, 12, 13, 15, 0)
    cand = proactive.Candidate("task_due", "مذاكرة", due_at=moment - timedelta(hours=1))
    decision = proactive.decide(moment, candidates=[cand], env={proactive.FLAG: "1"})
    assert decision.send is True


def test_an_undated_candidate_is_skipped_even_if_it_is_the_only_one():
    from datetime import datetime

    moment = datetime(2026, 12, 13, 15, 0)
    cand = proactive.Candidate("task_due", "مذاكرة")
    decision = proactive.decide(moment, candidates=[cand], env={proactive.FLAG: "1"})
    assert decision.send is False


# ------------------------------------------------------- px-3-8
def test_a_dead_child_does_not_hang_the_checker():
    ok, detail = tutor.check_answer("py-01", "import os")     # بيقع فورًا
    assert ok is False
    assert detail


def test_a_slow_answer_times_out_instead_of_hanging():
    ok, detail = tutor.check_answer(
        "py-01", "while True:\n    pass\n", timeout=0.3)
    assert ok is False and "وقت" in detail


def test_a_correct_answer_still_passes():
    ok, _ = tutor.check_answer("py-01", "def greet(name):\n    return f'أهلاً يا {name}'\n")
    assert ok is True


# ------------------------------------------------------- px-2-13
def test_invented_history_is_refused():
    assert "invented_history" in honesty.check("زي ما قلتلك قبل كده، القاهرة كبيرة", [],
                                               has_history=False)


def test_entry_does_not_repeat_a_history_claim():
    answer = entry.respond("إيه رأيك في القاهرة",
                           model=lambda p: "زي ما قلتلك قبل كده، القاهرة كبيرة")
    assert "مفيش سجل" in answer.text


def test_entry_flags_a_claim_without_a_verified_result():
    answer = entry.respond("إيه رأيك في القاهرة",
                           model=lambda p: "حجزت لك الأوضة")
    assert "من غير نتيجة" in answer.text

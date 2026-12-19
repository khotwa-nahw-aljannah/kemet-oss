"""دفعة رابعة: توقيت المستخدم، جدولة صادقة، بحث نضيف، وOCR مش بيحرّف."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from kemet_ext import assemble, ocr, proactive, scheduler, websearch


# ------------------------------------------------------- px-3-10
def test_quiet_hours_follow_the_users_timezone():
    # ٢١:٠٠ UTC = ٢٣:٠٠ في القاهرة → ساعات هدوء
    moment = datetime(2026, 12, 13, 21, 0, tzinfo=timezone.utc)
    assert proactive.in_quiet_hours(moment, tz="Africa/Cairo") is True
    assert proactive.in_quiet_hours(moment, tz="UTC") is False


def test_suggest_passes_the_configured_timezone():
    rt = assemble.build({proactive.FLAG: "1", "KEMET_TIMEZONE": "Africa/Cairo"}, open_bot=True)
    moment = datetime(2026, 12, 13, 21, 0, tzinfo=timezone.utc)
    out = rt.suggest(moment, candidates=(proactive.Candidate("task_due", "مهمة"),),
                     last_user_message_at=datetime(2026, 12, 13, 10, 0, tzinfo=timezone.utc))
    assert out.send is False and out.reason == "ساعات هدوء"


# ------------------------------------------------------- px-3-12
def test_a_bad_due_time_is_refused_at_add():
    with pytest.raises(ValueError):
        scheduler.Scheduler(execute=lambda job, step: True).add("مهمة", due_at="بكرة الصبح")


def test_a_bad_due_time_is_not_run_immediately():
    job = scheduler.Job(text="مهمة", due_at="مش ميعاد")
    assert job.due(datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)) is False


def test_a_naive_now_does_not_crash_the_tick():
    sched = scheduler.Scheduler(execute=lambda job, step: True)
    sched.add("مهمة", due_at="2026-12-13T12:00:00+00:00", steps=["a"])
    ran = sched.tick(device_online=True, now=datetime(2026, 12, 13, 13, 0))
    assert ran and ran[0].status == "done"


def test_one_crashing_job_does_not_stop_the_batch():
    def execute(job, step):
        if job.text == "وقع":
            raise RuntimeError("واقع")
        return True

    sched = scheduler.Scheduler(execute=execute)
    sched.add("وقع", steps=["a"])
    sched.add("تمام", steps=["a"])
    ran = sched.tick(device_online=True)
    assert [job.status for job in ran] == ["paused", "done"]


def test_a_job_fails_after_the_attempt_cap():
    sched = scheduler.Scheduler(execute=lambda job, step: False)
    job = sched.add("مهمة", steps=["a"])
    for _ in range(3):
        sched.tick(device_online=True)
    assert job.status == "failed"


# ------------------------------------------------------- px-3-6 / 3-13
def test_the_query_is_redacted_before_searching():
    seen = {}

    def transport(url):
        seen["url"] = url
        return {"query": {"search": []}}

    websearch.search("رقمي 01000000000 إيه أسعار الذهب", transport)
    assert "01000000000" not in seen["url"]
    assert "%5B" in seen["url"] or "[" in seen["url"] or "رقم" not in seen["url"]


def test_a_personal_question_is_not_searched_at_all():
    def transport(_url):
        raise AssertionError("البحث اتنفذ على سؤال شخصي")

    out = websearch.search("دور في ملفاتي على كلمة النحو", transport)
    assert out.ok is False and "جهازه" in out.reason


def test_a_network_failure_is_not_reported_as_no_results():
    def transport(_url):
        raise ConnectionError("مقطوع")

    out = websearch.search("أسعار الذهب", transport)
    assert out.ok is False
    line = websearch.answer_line(out)
    assert line.startswith("حاولت أبحث") and "فشل" in line


def test_a_broken_payload_does_not_crash_the_search():
    out = websearch.search("أسعار الذهب", lambda _url: ["مش", "JSON"])
    assert out.ok is False


def test_a_javascript_link_is_dropped():
    payload = {"results": [{"url": "javascript:alert(1)", "title": "خطر"},
                           {"url": "https://example.com/x", "title": "تمام"}]}
    results = websearch.parse_searx(payload)
    assert [r.title for r in results] == ["تمام"]


# ------------------------------------------------------- px-3-14
def test_the_ocr_does_not_rewrite_arabic_letters():
    assert ocr.clean_text("إلى مستشفى على") == "إلى مستشفى على"


def test_the_ocr_still_tidies_spaces():
    assert ocr.clean_text("نص   فيه    مسافات") == "نص فيه مسافات"

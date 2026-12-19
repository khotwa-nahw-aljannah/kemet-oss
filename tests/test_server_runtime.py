"""تشغيل ٢٤ ساعة: سيرفر والجهاز مقفول، استئناف، وسجل لكل خطوة."""
from __future__ import annotations

from kemet_ext import server_runtime as sr


def test_a_web_job_runs_with_the_device_off():
    runner = sr.Runner(execute=lambda job, step: True)
    job = runner.add("ابحث لي عن سعر الكتاب")
    done = runner.run_once(device_online=False, steps=["بحث"])
    assert job.status == "done"
    assert done and job.kind == "server"


def test_a_device_job_waits_for_the_device():
    runner = sr.Runner(execute=lambda job, step: True)
    job = runner.add("افتح البرنامج واضغط على زرار")
    runner.run_once(device_online=False, steps=["ضغط"])
    assert job.status == "queued"
    assert job.verified_steps == []


def test_a_device_job_runs_once_the_device_is_on():
    runner = sr.Runner(execute=lambda job, step: True)
    job = runner.add("اضغط على زرار الحفظ")
    runner.run_once(device_online=True, steps=["ضغط"])
    assert job.status == "done"


def test_a_closed_device_pauses_a_running_job():
    runner = sr.Runner(execute=lambda job, step: True)
    job = runner.add("اضغط على زرار")
    job.status = "running"
    paused = runner.pause_for_offline_device()
    assert paused and job.status == "paused"
    assert "آخر خطوة" in job.note


def test_resuming_skips_verified_steps():
    runner = sr.Runner(execute=lambda job, step: True)
    job = runner.add("اضغط على زرار")
    job.verified_steps = ["خطوة ١"]
    seen = []
    runner.execute = lambda j, step: seen.append(step) or True
    runner.run_once(device_online=True, steps=["خطوة ١", "خطوة ٢"])
    assert seen == ["خطوة ٢"]
    assert job.status == "done"


def test_a_failed_verification_pauses_the_job():
    runner = sr.Runner(execute=lambda job, step: True)
    job = runner.add("اضغط على زرار")
    runner.execute = lambda j, step: False
    runner.run_once(device_online=True, steps=["خطوة ١"])
    assert job.status == "paused"
    assert job.verified_steps == []


def test_every_step_is_written_in_the_audit():
    runner = sr.Runner(execute=lambda job, step: True)
    job = runner.add("ابحث في الويب")
    runner.run_once(device_online=False, steps=["بحث", "تلخيص"])
    assert [e.step for e in job.audit] == ["بحث", "تلخيص"]
    assert "عملت بحث" in job.audit[0].line()


def test_the_report_shows_what_was_read_and_done():
    job = sr.Job("ابحث")
    job.record("بحث", "قراءة", read="٣ مصادر", did="ملخص")
    job.status = "done"
    text = job.report()
    assert "قرّيت" not in text
    assert "قريت ٣ مصادر" in text and "عملت ملخص" in text


def test_the_model_reply_is_purged_but_the_audit_stays():
    job = sr.Job("ابحث")
    job.last_model_reply = "نص طويل"
    job.record("بحث", "تنفيذ", did="ملخص")
    sr.purge_model_reply(job)
    assert job.last_model_reply == ""
    assert job.audit


def test_heavy_files_stay_on_the_device():
    job = sr.Job("لخّص المستند")
    job.heavy_files = ["/home/user/scan.pdf"]
    plan = sr.what_to_send(job)
    assert plan["keep_on_device"] == ["/home/user/scan.pdf"]
    assert plan["send"] == []


def test_the_job_announces_its_type():
    assert "جهازك" in sr.Job("اضغط على الشاشة").announce()
    assert "السيرفر" in sr.Job("ابحث في الويب").announce()


def test_resume_notes_name_the_last_verified_step():
    runner = sr.Runner(execute=lambda job, step: True)
    job = runner.add("اضغط على زرار")
    job.status = "paused"
    job.verified_steps = ["خطوة ١", "خطوة ٢"]
    assert "خطوة ٢" in runner.resume_notes()[0]


def test_the_limits_are_written_down():
    limits = sr.limits()
    assert "مقفول" in limits["server_runs"]
    assert "بتفضل على الجهاز" in limits["heavy_files"]

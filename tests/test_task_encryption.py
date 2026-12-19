"""المهام مشفّرة على القرص، وإعادة المحاولة محصورة في الـidempotent."""
from __future__ import annotations

import pytest

from kemet_ext import executor, tasks

KEY = bytes(range(32))


# بند المراجعة px-2-2 — الدليل على إنه مقفول
def test_the_task_title_is_not_plain_text_on_disk(tmp_path):
    db = tmp_path / "tasks.sqlite"
    store = tasks.TaskStore(str(db), owner="p", key=KEY)
    store.create("مراجعة النحو بكرة")
    assert "مراجعة النحو".encode("utf-8") not in db.read_bytes()


def test_the_title_reads_back_after_reopening(tmp_path):
    db = tmp_path / "tasks.sqlite"
    tasks.TaskStore(str(db), owner="p", key=KEY).create("مراجعة النحو بكرة")
    again = tasks.TaskStore(str(db), owner="p", key=KEY)
    assert [t.title for t in again.list()] == ["مراجعة النحو بكرة"]


def test_the_due_time_is_encrypted_too(tmp_path):
    db = tmp_path / "tasks.sqlite"
    store = tasks.TaskStore(str(db), owner="p", key=KEY)
    store.create("مهمة", due="2026-12-20 09:00")
    assert b"2026-12-20" not in db.read_bytes()
    assert store.list()[0].due == "2026-12-20 09:00"


def test_a_wrong_key_is_refused_not_garbled(tmp_path):
    db = tmp_path / "tasks.sqlite"
    tasks.TaskStore(str(db), owner="p", key=KEY).create("مراجعة النحو")
    with pytest.raises(Exception):
        tasks.TaskStore(str(db), owner="p", key=bytes(32)).list()


def test_an_encrypted_task_without_a_key_is_refused(tmp_path):
    db = tmp_path / "tasks.sqlite"
    tasks.TaskStore(str(db), owner="p", key=KEY).create("مراجعة النحو")
    with pytest.raises(tasks.TaskError):
        tasks.TaskStore(str(db), owner="p").list()


def test_plain_tasks_still_work_without_a_key():
    store = tasks.TaskStore()
    store.create("مهمة عادية")
    assert store.list()[0].title == "مهمة عادية"


def _failing_step(**kw):
    return executor.Step(key="s1", action="send", params={}, **kw)


# بند المراجعة px-2-6 — الدليل على إنه مقفول
def test_a_non_idempotent_step_is_never_retried():
    calls = []

    def send(**_params):
        calls.append(1)
        raise RuntimeError("الشبكة وقعت")

    run = executor.Executor(tools={"send": send},
                            verifiers={"send": lambda out: True})
    report = run.run("t1", [_failing_step(idempotent=False, max_attempts=3)])
    assert len(calls) == 1
    assert report.done is False


def test_an_idempotent_step_may_be_retried():
    calls = []

    def send(**_params):
        calls.append(1)
        raise RuntimeError("الشبكة وقعت")

    run = executor.Executor(tools={"send": send},
                            verifiers={"send": lambda out: True})
    run.run("t1", [_failing_step(idempotent=True, max_attempts=3)])
    assert len(calls) == 3


def test_assemble_uses_the_data_key_for_tasks(tmp_path):
    from kemet_ext import assemble

    db = tmp_path / "tasks.sqlite"
    env = {"KEMET_TASKS_DB": str(db), "KEMET_DATA_KEY": "a" * 64}
    rt = assemble.build(env, open_bot=True)
    rt.pipeline.store_for("person-1").create("مراجعة النحو بكرة")
    assert "مراجعة النحو".encode("utf-8") not in db.read_bytes()


def test_assemble_says_so_when_tasks_would_be_plain_text(tmp_path):
    from kemet_ext import assemble

    rt = assemble.build({"KEMET_TASKS_DB": str(tmp_path / "t.sqlite")}, open_bot=True)
    assert any("مش مشفّرة" in item for item in rt.missing)

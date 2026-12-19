"""مهام كل شخص معزولة: محدش يشوف مهام التاني، حتى على نفس القاعدة."""
from __future__ import annotations

import sqlite3

import pytest

from kemet_ext import assemble, channel, identity, tasks, webhook_guard


# بند المراجعة px-1-3 — الدليل على إنه مقفول
def test_two_owners_on_one_database_do_not_see_each_other(tmp_path):
    db = str(tmp_path / "tasks.sqlite")
    a = tasks.TaskStore(db, owner="person-a")
    b = tasks.TaskStore(db, owner="person-b")
    a.create("مراجعة النحو")
    assert [t.title for t in a.list()] == ["مراجعة النحو"]
    assert b.list() == []


def test_another_owner_cannot_open_the_task_by_id(tmp_path):
    db = str(tmp_path / "tasks.sqlite")
    a = tasks.TaskStore(db, owner="person-a")
    b = tasks.TaskStore(db, owner="person-b")
    task = a.create("مراجعة النحو")
    with pytest.raises(tasks.TaskError):
        b.get(task.id)


def test_owner_counts_are_separate(tmp_path):
    db = str(tmp_path / "tasks.sqlite")
    a = tasks.TaskStore(db, owner="person-a")
    b = tasks.TaskStore(db, owner="person-b")
    a.create("مهمة أ")
    b.create("مهمة ب")
    b.create("مهمة ب٢")
    assert a.summary()["total"] == 1
    assert b.summary()["total"] == 2


def test_a_store_without_an_owner_still_works():
    store = tasks.TaskStore()
    store.create("مهمة")
    assert [t.title for t in store.list()] == ["مهمة"]


def test_an_old_database_gets_the_owner_column(tmp_path):
    db = str(tmp_path / "old.sqlite")
    conn = sqlite3.connect(db)
    conn.execute(
        "CREATE TABLE tasks (id TEXT PRIMARY KEY, title TEXT NOT NULL, status TEXT NOT NULL,"
        " priority TEXT NOT NULL, due TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)"
    )
    conn.execute("INSERT INTO tasks VALUES ('t1','قديمة','new','normal',NULL,'x','x')")
    conn.commit()
    conn.close()

    store = tasks.TaskStore(db, owner="person-a")
    store.create("جديدة")
    assert [t.title for t in store.list()] == ["جديدة"]


def _inbound(person_number, text, update):
    return channel.Inbound("telegram", person_number, update, text)


def test_the_pipeline_keeps_each_persons_tasks_apart(tmp_path):
    db = str(tmp_path / "tasks.sqlite")
    guard = webhook_guard.Guard(open_bot=True)
    pipe = channel.Pipeline(
        guard=guard, identity=identity.IdentityMap(),
        store_for=lambda person: tasks.TaskStore(db, owner=person),
    )
    assert pipe.handle(_inbound("555555", "اعمل مهمة مراجعة النحو بكرة", "u-1")).sendable
    mine = pipe.handle(_inbound("555555", "مهامي", "u-2"))
    theirs = pipe.handle(_inbound("777777", "مهامي", "u-3"))
    assert "مراجعة النحو" in mine.text
    assert "مراجعة النحو" not in theirs.text


def test_assemble_gives_each_person_their_own_store(tmp_path):
    db = str(tmp_path / "tasks.sqlite")
    rt = assemble.build({"KEMET_TASKS_DB": db}, open_bot=True)
    rt.handle(_inbound("555555", "اعمل مهمة مراجعة النحو بكرة", "u-1"))
    assert [t.title for t in rt.pipeline.store_for("person-x").list()] == []
    assert rt.pipeline.store_for("person-x") is not rt.pipeline.store_for("person-y")

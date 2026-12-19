import pytest

from kemet_ext.tasks import TaskError, TaskStore


def store():
    return TaskStore()


def test_a_new_task_starts_new():
    s = store()
    t = s.create("راجع رياضيات")
    assert t.status == "new" and t.id.startswith("task-")


def test_an_empty_title_is_refused():
    with pytest.raises(TaskError):
        store().create("   ")


def test_status_moves_are_recorded_in_order():
    s = store()
    t = s.create("مهمة")
    s.update_status(t.id, "active")
    s.update_status(t.id, "blocked")
    s.update_status(t.id, "active")
    kinds = [k for k, _, _ in s.events(t.id)]
    assert kinds == ["created", "status", "status", "status"]
    assert s.events(t.id)[-1][1] == "blocked->active"


def test_a_skipped_step_is_refused():
    s = store()
    t = s.create("مهمة")
    with pytest.raises(TaskError):
        s.update_status(t.id, "done")


def test_summary_counts_every_status():
    s = store()
    a = s.create("أ")
    b = s.create("ب")
    s.update_status(b.id, "active")
    assert s.summary() == {"new": 1, "active": 1, "blocked": 0, "done": 0, "dropped": 0, "total": 2}


def test_list_filters_by_status():
    s = store()
    a = s.create("أ")
    s.create("ب")
    s.update_status(a.id, "active")
    assert [t.title for t in s.list(status="active")] == ["أ"]


def test_a_note_is_kept_and_rejects_empty():
    s = store()
    t = s.create("مهمة")
    s.add_note(t.id, "اتكلمت مع المدرس")
    assert s.get(t.id).notes == ["اتكلمت مع المدرس"]
    with pytest.raises(TaskError):
        s.add_note(t.id, "  ")


def test_tasks_survive_a_reopen(tmp_path):
    path = str(tmp_path / "tasks.db")
    s = TaskStore(path)
    t = s.create("مهمة محفوظة")
    again = TaskStore(path)
    assert again.get(t.id).title == "مهمة محفوظة"


def test_an_unknown_task_is_an_error():
    with pytest.raises(TaskError):
        store().get("task-nope")

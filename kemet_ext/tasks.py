"""Task creation and status for KEMET.

Pure standard library. No network. Status changes are recorded as events so a
status question ("what happened to task 3?") is answerable from the store.
"""
from __future__ import annotations

import base64
import sqlite3
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Iterable

STATUSES = ("new", "active", "blocked", "done", "dropped")
PRIORITIES = ("low", "normal", "high")

# Allowed moves. Anything else is refused rather than silently accepted.
TRANSITIONS = {
    "new": ("active", "dropped"),
    "active": ("blocked", "done", "dropped"),
    "blocked": ("active", "dropped"),
    "done": ("active",),
    "dropped": ("new",),
}


MAX_NOTE = 500
MAX_TASKS_PER_OWNER = 500


class TaskError(ValueError):
    """A refused task operation."""


def _valid_due(value: str) -> bool:
    for pattern in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            datetime.strptime(str(value), pattern)
            return True
        except ValueError:
            continue
    return False


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class Task:
    title: str
    id: str = field(default_factory=lambda: "task-" + uuid.uuid4().hex[:12])
    status: str = "new"
    priority: str = "normal"
    due: str | None = None
    notes: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=_now)
    updated_at: str = field(default_factory=_now)


class TaskStore:
    """A small persistent task store.

    ``path`` is a sqlite path; ``:memory:`` keeps everything in this process.
    """

    def __init__(self, path: str = ":memory:", *, owner: str = "",
                 key: bytes | None = None) -> None:
        self.owner = (owner or "").strip()
        self._key = key
        # RLock: الكتابة الواحدة بتمسك القفل من أول العدّ لحد الـcommit،
        # والقراءة اللي جوه الكتابة مش بتعمل deadlock.
        self._lock = threading.RLock()
        if path not in (":memory:", ""):
            import os

            parent = os.path.dirname(path)
            if parent:
                os.makedirs(parent, exist_ok=True)
        self._db = sqlite3.connect(path, check_same_thread=False, timeout=10)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA busy_timeout=5000")
        self._db.execute(
            """CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY, title TEXT NOT NULL, status TEXT NOT NULL,
                priority TEXT NOT NULL, due TEXT, created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL, owner TEXT NOT NULL DEFAULT '')"""
        )
        columns = {row["name"] for row in self._db.execute("PRAGMA table_info(tasks)")}
        if "owner" not in columns:
            # قاعدة قديمة: بنزوّد العمود بدل ما نكسر بيانات موجودة.
            self._db.execute("ALTER TABLE tasks ADD COLUMN owner TEXT NOT NULL DEFAULT ''")
        self._db.execute(
            """CREATE TABLE IF NOT EXISTS task_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL,
                kind TEXT NOT NULL, detail TEXT, at TEXT NOT NULL)"""
        )
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS task_notes (task_id TEXT, note TEXT, at TEXT)"
        )
        self._db.commit()

    # -- تشفير العنوان ----------------------------------------------------
    def _seal(self, value: str | None) -> str | None:
        if value is None or self._key is None:
            return value
        from . import privacy

        sealed = privacy.seal(self._key, str(value).encode("utf-8"), aad=b"kemet-task")
        return "enc:" + base64.b64encode(sealed).decode("ascii")

    def _open(self, value: str | None) -> str | None:
        if value is None or not str(value).startswith("enc:"):
            return value
        if self._key is None:
            raise TaskError("المهمة مشفّرة ومفيش مفتاح — مش هقراها كأنها نص عادي")
        from . import privacy

        raw = base64.b64decode(str(value)[4:])
        return privacy.open_sealed(self._key, raw, aad=b"kemet-task").decode("utf-8")

    # -- creation ---------------------------------------------------------
    def create(self, title: str, *, priority: str = "normal", due: str | None = None) -> Task:
        title = (title or "").strip()
        if not title:
            raise TaskError("a task needs a title")
        if len(title) > 200:
            raise TaskError("title is longer than 200 characters")
        if due and not _valid_due(due):
            raise TaskError("الميعاد لازم يكون ISO مثل 2026-12-20 09:00")
        if priority not in PRIORITIES:
            raise TaskError(f"priority must be one of {PRIORITIES}")
        with self._lock:
            count = self._db.execute(
                "SELECT COUNT(*) FROM tasks WHERE owner=?", (self.owner,)).fetchone()[0]
            if count >= MAX_TASKS_PER_OWNER:
                raise TaskError(f"وصلت لحد {MAX_TASKS_PER_OWNER} مهمة — اقفل شوية منهم")
            task = Task(title=title, priority=priority, due=due)
            self._db.execute(
                "INSERT INTO tasks (id,title,status,priority,due,created_at,updated_at,owner)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (task.id, self._seal(task.title), task.status, task.priority,
                 self._seal(task.due), task.created_at, task.updated_at, self.owner),
            )
            self._event(task.id, "created", task.status)
            self._db.commit()
        return task

    # -- reads ------------------------------------------------------------
    def _owns(self, row) -> bool:
        return not self.owner or row["owner"] == self.owner

    def get(self, task_id: str) -> Task:
        row = self._db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row is None or not self._owns(row):
            raise TaskError(f"no task {task_id}")
        notes = [r["note"] for r in self._db.execute(
            "SELECT note FROM task_notes WHERE task_id=? ORDER BY at, rowid", (task_id,))]
        return Task(title=self._open(row["title"]), id=row["id"], status=row["status"],
                    priority=row["priority"], due=self._open(row["due"]), notes=notes,
                    created_at=row["created_at"], updated_at=row["updated_at"])

    def list(self, *, status: str | None = None, priority: str | None = None) -> list[Task]:
        sql = "SELECT id FROM tasks"
        where, args = [], []
        if self.owner:
            where.append("owner=?")
            args.append(self.owner)
        if status:
            where.append("status=?")
            args.append(status)
        if priority:
            where.append("priority=?")
            args.append(priority)
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY created_at, id"
        return [self.get(r["id"]) for r in self._db.execute(sql, args)]

    def events(self, task_id: str) -> list[tuple[str, str | None, str]]:
        return [(r["kind"], r["detail"], r["at"]) for r in self._db.execute(
            "SELECT kind, detail, at FROM task_events WHERE task_id=? ORDER BY id", (task_id,))]

    def summary(self) -> dict[str, int]:
        counts = {s: 0 for s in STATUSES}
        sql = "SELECT status, COUNT(*) n FROM tasks"
        args: list = []
        if self.owner:
            sql += " WHERE owner=?"
            args.append(self.owner)
        sql += " GROUP BY status"
        for row in self._db.execute(sql, args):
            counts[row["status"]] = row["n"]
        counts["total"] = sum(counts[s] for s in STATUSES)
        return counts

    # -- writes -----------------------------------------------------------
    def update_status(self, task_id: str, status: str) -> Task:
        if status not in STATUSES:
            raise TaskError(f"status must be one of {STATUSES}")
        task = self.get(task_id)
        if status == task.status:
            return task
        if status not in TRANSITIONS[task.status]:
            raise TaskError(f"cannot move {task.status} -> {status}")
        at = _now()
        with self._lock:
            self._db.execute(
                "UPDATE tasks SET status=?, updated_at=? WHERE id=?", (status, at, task_id))
            self._event(task_id, "status", f"{task.status}->{status}")
            self._db.commit()
        return self.get(task_id)

    def add_note(self, task_id: str, note: str) -> Task:
        note = (note or "").strip()
        if not note:
            raise TaskError("an empty note is not recorded")
        if len(note) > MAX_NOTE:
            raise TaskError(f"الملاحظة أطول من {MAX_NOTE} حرف")
        self.get(task_id)
        at = _now()
        with self._lock:
            self._db.execute(
                "INSERT INTO task_notes (task_id,note,at) VALUES (?,?,?)", (task_id, note, at))
            self._db.execute("UPDATE tasks SET updated_at=? WHERE id=?", (at, task_id))
            self._event(task_id, "note", note[:120])
            self._db.commit()
        return self.get(task_id)

    def _event(self, task_id: str, kind: str, detail: str | None) -> None:
        self._db.execute(
            "INSERT INTO task_events (task_id,kind,detail,at) VALUES (?,?,?,?)",
            (task_id, kind, detail, _now()))

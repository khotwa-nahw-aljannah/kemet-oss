"""تقدّم دروس البرمجة في مخزن دائم.

النسخة الأولى كانت بتحفظ التقدّم في الذاكرة، فأي إعادة تشغيل بترجّع الطالب
لأول درس. المخزن هنا sqlite بنفس شكل `tasks.TaskStore` (مسار + مالك + مفتاح
تشفير اختياري)، فالتقدّم بيعيش بعد إعادة التشغيل.

مش بنخزّن كود الطالب ولا إجاباته — بس أرقام الدروس اللي عدّاها ووقتها.
"""
from __future__ import annotations

import os
import sqlite3
import threading
from datetime import datetime, timezone

from . import privacy

_SCHEMA = """
CREATE TABLE IF NOT EXISTS tutor_progress (
    owner      TEXT NOT NULL,
    lesson_id  TEXT NOT NULL,
    passed_at  TEXT NOT NULL,
    PRIMARY KEY (owner, lesson_id)
)
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class TutorStore:
    """التقدّم لمادة واحدة (owner) في ملف sqlite واحد."""

    def __init__(self, path: str = ":memory:", *, owner: str = "",
                 key: bytes | None = None) -> None:
        self.owner = (owner or "").strip()
        self._key = key
        self._lock = threading.RLock()
        if path not in (":memory:", ""):
            parent = os.path.dirname(path)
            if parent:
                os.makedirs(parent, exist_ok=True)
        self._db = sqlite3.connect(path or ":memory:", check_same_thread=False)
        self._db.execute(_SCHEMA)
        self._db.commit()

    def _seal(self, value: str) -> str:
        if self._key is None:
            return value
        sealed = privacy.seal(self._key, value.encode("utf-8"), aad=b"kemet-tutor")
        import base64

        return base64.b64encode(sealed).decode("ascii")

    def _open(self, raw: str) -> str:
        if self._key is None:
            return raw
        import base64

        return privacy.open_sealed(self._key, base64.b64decode(raw.encode("ascii")),
                                   aad=b"kemet-tutor").decode("utf-8")

    def passed(self) -> list[str]:
        with self._lock:
            rows = self._db.execute(
                "SELECT lesson_id FROM tutor_progress WHERE owner = ? ORDER BY passed_at",
                (self._seal(self.owner),),
            ).fetchall()
        return [self._open(row[0]) for row in rows]

    def record(self, lesson_id: str) -> None:
        with self._lock:
            self._db.execute(
                "INSERT OR IGNORE INTO tutor_progress (owner, lesson_id, passed_at) "
                "VALUES (?, ?, ?)",
                (self._seal(self.owner), self._seal(lesson_id), _now()),
            )
            self._db.commit()

    def forget(self, lesson_id: str) -> None:
        with self._lock:
            self._db.execute(
                "DELETE FROM tutor_progress WHERE owner = ? AND lesson_id = ?",
                (self._seal(self.owner), self._seal(lesson_id)),
            )
            self._db.commit()

    def close(self) -> None:
        with self._lock:
            self._db.close()

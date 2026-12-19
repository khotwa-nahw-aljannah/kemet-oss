"""Retry dedupe, allowlist, daily caps and a kill switch for the channel.

From the Telegram build guide: Telegram resends an update when a reply is slow,
so the same update id must not be handled twice; a personal bot starts closed
behind an allowlist; there is a per-person daily cap and a total cap because one
bored person can burn the budget in a night; and one command stops the spending.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import dataclass, field

from . import privacy


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str


@dataclass
class Guard:
    allowed_ids: tuple[str, ...] = ()
    open_bot: bool = False
    per_person_daily: int = 40
    total_daily: int = 200
    _seen: set[str] = field(default_factory=set)
    _per_person: dict[str, int] = field(default_factory=dict)
    _total: int = 0
    _killed: bool = False
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    _pending: dict[str, str] = field(default_factory=dict, repr=False)
    path: str = ""
    key: bytes = field(default=b"", repr=False)
    _db: sqlite3.Connection | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if not self.allowed_ids and not self.open_bot:
            raise ValueError("بوت شخصي لازم قايمة أرقام مسموح لها، أو open_bot=True صريح")
        if self.path:
            if not self.key or len(self.key) != 32:
                raise ValueError("حفظ الحراسة محتاج مفتاح ٣٢ بايت")
            self._db = sqlite3.connect(self.path)
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS guard_state (id INTEGER PRIMARY KEY CHECK (id=1),"
                " sealed BLOB NOT NULL)"
            )
            self._db.commit()
            self._load()

    # ---------------------------------------------------------- الحفظ
    def _load(self) -> None:
        if self._db is None:
            return
        row = self._db.execute("SELECT sealed FROM guard_state WHERE id=1").fetchone()
        if row is None:
            return
        data = json.loads(privacy.open_sealed(self.key, row[0], aad=b"kemet-guard"))
        self._seen = set(data.get("seen", []))
        self._per_person = dict(data.get("per_person", {}))
        self._total = int(data.get("total", 0))
        self._killed = bool(data.get("killed", False))

    def _save(self) -> None:
        if self._db is None:
            return
        blob = json.dumps({"seen": sorted(self._seen), "per_person": self._per_person,
                           "total": self._total, "killed": self._killed}).encode("utf-8")
        sealed = privacy.seal(self.key, blob, aad=b"kemet-guard")
        self._db.execute("INSERT OR REPLACE INTO guard_state (id, sealed) VALUES (1, ?)",
                         (sealed,))
        self._db.commit()

    def kill(self) -> None:
        self._killed = True
        self._save()

    def revive(self) -> None:
        self._killed = False
        self._save()

    @property
    def killed(self) -> bool:
        return self._killed

    def accept(self, update_id: str, person_id: str) -> Decision:
        """حجز التحديث: بيتحسب «شافه» بس لما المعالجة تنجح (`finish`)."""
        if not update_id:
            return Decision(False, "no_update_id")
        with self._lock:
            if self._killed:
                return Decision(False, "killed")
            if update_id in self._seen or update_id in self._pending:
                return Decision(False, "duplicate")
            if not self.open_bot and person_id not in self.allowed_ids:
                return Decision(False, "not_allowed")
            if self._per_person.get(person_id, 0) >= self.per_person_daily:
                return Decision(False, "person_limit")
            if self._total >= self.total_daily:
                return Decision(False, "total_limit")
            self._pending[update_id] = person_id
            self._per_person[person_id] = self._per_person.get(person_id, 0) + 1
            self._total += 1
        self._save()
        return Decision(True, "ok")

    def finish(self, update_id: str, *, ok: bool) -> None:
        """خلصت المعالجة: نجحت = التحديث خلاص اتعالج؛ فشلت = الحجز بيترجع."""
        with self._lock:
            person = self._pending.pop(update_id, None)
            if person is None:
                return
            if ok:
                self._seen.add(update_id)
            else:
                self._per_person[person] = max(0, self._per_person.get(person, 1) - 1)
                self._total = max(0, self._total - 1)
        self._save()

    def new_day(self) -> None:
        """Reset the counters, keep the seen ids so a late retry is still a retry."""
        with self._lock:
            self._per_person.clear()
            self._total = 0
        self._save()

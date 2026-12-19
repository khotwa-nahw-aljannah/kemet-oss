"""Three-layer companion memory with per-person isolation.

From the Telegram build guide: a recent window clipped by tokens (not by
message count), a running summary, and flat facts that carry the message that
stated them. Every row carries the person id taken from the update itself; no
module-level "current person" exists, because two messages in the same second
would cross.
"""
from __future__ import annotations

import base64
import os
import secrets
import sqlite3
import threading
from dataclasses import dataclass
from datetime import datetime, timezone

from . import privacy

SEALED_PREFIX = "enc:"
AAD_CONTEXT = b"mem/v1"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def tokens(text: str) -> int:
    """نفس مقياس ميزانية السياق — مقياسين مختلفين معناه قص غير متوقع."""
    from .context_budget import tokens as budget_tokens

    return budget_tokens(text)


class MemoryError(ValueError):
    pass


@dataclass(frozen=True)
class Fact:
    person_id: str
    key: str
    value: str
    source_message_id: str
    updated_at: str


class CompanionMemory:
    """ذاكرة الشخص: مربوطة بمفتاح، ومسجّلة باسم الجدول والصف في الـAAD.

    المسار مطلوب صريح: الافتراضي القديم ``:memory:`` كان بيضيّع الذاكرة
    كلها مع أول restart من غير ما حد ياخد باله.
    """

    def __init__(self, path: str, *, key: bytes | None = None) -> None:
        if not path:
            raise MemoryError("لازم مسار للذاكرة — :memory: بالاختيار الصريح")
        if path != ":memory:" and key is None:
            raise MemoryError("ذاكرة على القرص محتاجة مفتاح تشفير")
        if key is not None and len(key) != 32:
            raise MemoryError("مفتاح الذاكرة لازم ٣٢ بايت")
        self.path = path
        self._key = key
        self._lock = threading.RLock()
        self.plaintext_rows = 0      # صفوف قديمة اتقريت من غير تشفير
        self._db = sqlite3.connect(path, check_same_thread=False, timeout=10)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA busy_timeout=5000")
        self._db.execute("PRAGMA secure_delete=ON")   # الحذف بيمسح فعلاً
        if path != ":memory:":
            try:
                os.chmod(path, 0o600)      # ذاكرة الشخص مش للقراءة العامة
            except OSError:
                pass
        self._db.execute(
            """CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT, person_id TEXT NOT NULL,
                role TEXT NOT NULL, text TEXT NOT NULL, message_id TEXT NOT NULL DEFAULT '',
                at TEXT NOT NULL)"""
        )
        self._db.execute(
            """CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT, person_id TEXT NOT NULL,
                kind TEXT NOT NULL, text TEXT NOT NULL, when_hint TEXT NOT NULL DEFAULT '',
                source_message_id TEXT NOT NULL, at TEXT NOT NULL)"""
        )
        self._db.execute(
            """CREATE TABLE IF NOT EXISTS summaries (
                person_id TEXT PRIMARY KEY, text TEXT NOT NULL, at TEXT NOT NULL)"""
        )
        self._db.execute(
            """CREATE TABLE IF NOT EXISTS facts (
                person_id TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL,
                source_message_id TEXT NOT NULL, updated_at TEXT NOT NULL,
                PRIMARY KEY (person_id, key))"""
        )
        self._add_rid_columns()
        self._db.execute(
            "CREATE INDEX IF NOT EXISTS messages_person_idx ON messages(person_id, id)")
        self._db.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS messages_source_idx"
            " ON messages(person_id, message_id) WHERE message_id != ''")
        self._db.commit()

    def _add_rid_columns(self) -> None:
        for table in ("messages", "events", "summaries", "facts"):
            columns = {row[1] for row in self._db.execute(f"PRAGMA table_info({table})")}
            if "rid" not in columns:
                self._db.execute(
                    f"ALTER TABLE {table} ADD COLUMN rid TEXT NOT NULL DEFAULT ''")

    # -- تشفير الحقول ------------------------------------------------------
    def _aad(self, table: str, person_id: str, rid: str) -> bytes:
        def part(value: str) -> bytes:
            raw = value.encode("utf-8")
            return len(raw).to_bytes(4, "big") + raw
        return AAD_CONTEXT + part(table) + part(person_id) + part(rid)

    def _seal(self, table: str, person_id: str, rid: str, value: str) -> str:
        if self._key is None:
            return value
        sealed = privacy.seal(self._key, value.encode("utf-8"),
                              aad=self._aad(table, person_id, rid))
        return SEALED_PREFIX + base64.b64encode(sealed).decode("ascii")

    def _open(self, table: str, person_id: str, rid: str, value: str) -> str:
        text = value or ""
        if not text.startswith(SEALED_PREFIX):
            self.plaintext_rows += 1      # صف قديم قبل التشفير
            return text
        if self._key is None:
            raise MemoryError("الذاكرة مشفّرة ومفيش مفتاح")
        raw = base64.b64decode(text[len(SEALED_PREFIX):])
        return privacy.open_sealed(self._key, raw,
                                   aad=self._aad(table, person_id, rid)).decode("utf-8")

    @staticmethod
    def _new_rid() -> str:
        return secrets.token_hex(8)

    # -- layer 1: recent window -------------------------------------------
    def add_message(self, person_id: str, role: str, text: str, message_id: str = "") -> None:
        if not person_id:
            raise MemoryError("a message needs the person id from the update itself")
        if role not in ("user", "assistant"):
            raise MemoryError("role must be user or assistant")
        if not (text or "").strip():
            raise MemoryError("an empty message is not stored")
        rid = self._new_rid()
        with self._lock:
            self._db.execute(
                "INSERT INTO messages (person_id, role, text, message_id, at, rid)"
                " VALUES (?,?,?,?,?,?)",
                (person_id, role, self._seal("messages", person_id, rid, text.strip()),
                 message_id or "", _now(), rid))
            self._db.commit()

    def recent(self, person_id: str, *, max_tokens: int = 200,
               limit: int = 400) -> list[tuple[str, str]]:
        # حد صريح للقراءة: التاريخ كله مش بيتقري كل رد عشان نوقف عند الحد.
        rows = self._db.execute(
            "SELECT role, text, rid FROM messages WHERE person_id=? ORDER BY id DESC LIMIT ?",
            (person_id, max(1, int(limit)))).fetchall()
        kept: list[tuple[str, str]] = []
        used = 0
        for role, sealed, rid in rows:
            text = self._open("messages", person_id, rid, sealed)
            cost = tokens(text)
            if used + cost > max_tokens:
                break
            kept.append((role, text))
            used += cost
        return list(reversed(kept))

    # -- layer 2: running summary -----------------------------------------
    def set_summary(self, person_id: str, text: str) -> None:
        if not person_id or not (text or "").strip():
            raise MemoryError("a summary needs a person and text")
        rid = self._new_rid()
        with self._lock:
            self._db.execute(
                "INSERT INTO summaries (person_id, text, at, rid) VALUES (?,?,?,?) "
                "ON CONFLICT(person_id) DO UPDATE SET text=excluded.text, at=excluded.at,"
                " rid=excluded.rid",
                (person_id, self._seal("summaries", person_id, rid, text.strip()), _now(), rid))
            self._db.commit()

    def summary(self, person_id: str) -> str:
        row = self._db.execute(
            "SELECT text, rid FROM summaries WHERE person_id=?", (person_id,)).fetchone()
        return self._open("summaries", person_id, row[1], row[0]) if row else ""

    # -- layer 3: flat facts ----------------------------------------------
    def remember(self, person_id: str, key: str, value: str, *, source_message_id: str,
                 verify_source: bool = True) -> Fact:
        """الافتراضي: المصدر بيتفحص. تعطيله لازم يكون قرار صريح من المتصل."""
        if not (person_id and key and value):
            raise MemoryError("a fact needs person, key and value")
        if not (source_message_id or "").strip():
            raise MemoryError("a fact must name the message that stated it")
        if verify_source:
            row = self._db.execute(
                "SELECT role FROM messages WHERE person_id=? AND message_id=?",
                (person_id, source_message_id)).fetchone()
            if row is None:
                raise MemoryError("المصدر مش موجود في رسايل الشخص ده")
            if row[0] != "user":
                raise MemoryError("كلام البوت مش حقيقة: الحقائق بتيجي من رسالة الشخص بس")
        at = _now()
        rid = self._new_rid()
        with self._lock:
            self._db.execute(
                "INSERT INTO facts (person_id, key, value, source_message_id, updated_at, rid)"
                " VALUES (?,?,?,?,?,?) "
                "ON CONFLICT(person_id, key) DO UPDATE SET value=excluded.value, "
                "source_message_id=excluded.source_message_id, updated_at=excluded.updated_at,"
                " rid=excluded.rid",
                (person_id, key, self._seal("facts", person_id, rid, value.strip()),
                 source_message_id, at, rid))
            self._db.commit()
        return Fact(person_id, key, value.strip(), source_message_id, at)

    def facts(self, person_id: str) -> list[Fact]:
        rows = self._db.execute(
            "SELECT person_id, key, value, source_message_id, updated_at, rid FROM facts "
            "WHERE person_id=? ORDER BY key", (person_id,)).fetchall()
        return [Fact(person_id, key, self._open("facts", person_id, rid, value),
                     source_message_id, updated_at)
                for person_id, key, value, source_message_id, updated_at, rid in rows]

    # -- events layer: things that happened, with a time hint --------------
    def add_event(self, person_id: str, kind: str, text: str, *, source_message_id: str,
                  when_hint: str = "") -> None:
        if not (person_id and kind and text):
            raise MemoryError("an event needs person, kind and text")
        if not (source_message_id or "").strip():
            raise MemoryError("an event must name the message that mentioned it")
        if self._db.execute("SELECT 1 FROM events WHERE person_id=? AND source_message_id=? AND text=?",
                            (person_id, source_message_id, text.strip())).fetchone():
            return  # same message said it twice: one event
        rid = self._new_rid()
        with self._lock:
            self._db.execute(
                "INSERT INTO events (person_id, kind, text, when_hint, source_message_id, at, rid)"
                " VALUES (?,?,?,?,?,?,?)",
                (person_id, kind, self._seal("events", person_id, rid, text.strip()),
                 when_hint, source_message_id, _now(), rid))
            self._db.commit()

    def events(self, person_id: str, *, limit: int = 20) -> list[tuple[str, str, str]]:
        rows = self._db.execute(
            "SELECT kind, text, when_hint, rid FROM events WHERE person_id=? "
            "ORDER BY id DESC LIMIT ?", (person_id, limit)).fetchall()
        return [(kind, self._open("events", person_id, rid, text), when_hint)
                for kind, text, when_hint, rid in rows]

    def forget(self, person_id: str, key: str) -> None:
        with self._lock:
            self._db.execute("DELETE FROM facts WHERE person_id=? AND key=?", (person_id, key))
            self._db.commit()

    def delete_person(self, person_id: str) -> None:
        """Honour a delete request: every layer goes."""
        with self._lock:
            # أسماء الجداول من القاعدة نفسها: جدول جديد مايتنسيش.
            tables = [row[0] for row in self._db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
                " AND name NOT LIKE 'sqlite_%'")]
            for table in tables:
                columns = {row[1] for row in self._db.execute(f"PRAGMA table_info({table})")}
                if "person_id" in columns:
                    self._db.execute(f"DELETE FROM {table} WHERE person_id=?", (person_id,))
            self._db.commit()
            # DELETE لوحده بيسيب البايتات في الصفحات وفي الـWAL.
            try:
                self._db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                self._db.execute("VACUUM")
            except Exception:  # noqa: BLE001 — قاعدة مقفولة: الحذف تم برضه
                pass

    def everything_for(self, person_id: str) -> dict:
        return {"recent": self.recent(person_id), "summary": self.summary(person_id),
                "facts": [(f.key, f.value) for f in self.facts(person_id)],
                "events": self.events(person_id)}

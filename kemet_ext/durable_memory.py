"""ذاكرة دائمة: كل اللي بينه وبين كيميت محفوظ، ومفيش نسيان صامت.

القواعد:
- تخزين إضافي (append-only): المحادثات والملاحظات والقرارات بتتضاف، ومفيش
  تقليم تلقائي ولا حذف صامت. الحذف بأمر صريح من صاحب الحساب بس.
- المحتوى مشفّر على جهازه (نفس خزنة `localstore`).
- الاسترجاع بيفضل شغال مع الوقت: فهرس معكوس + ملخصات طويلة المدى بتتحسب
  من القديم من غير ما تمسحه.
"""
from __future__ import annotations

import math
import sqlite3
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

from . import privacy
from .memory import normalise

KINDS = ("message", "note", "decision", "summary")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class Record:
    kind: str
    text: str
    role: str = ""
    at: str = field(default_factory=_now)
    id: str = field(default_factory=lambda: "m-" + uuid.uuid4().hex[:10])
    tags: tuple[str, ...] = ()
    rolled: bool = False
    rolled: bool = False


class DurableMemory:
    """مخزن إضافي مع فهرس. مفيش دالة تقليم، وده مقصود."""

    def __init__(self, path: str | None = None, *, key: bytes | None = None) -> None:
        self.path = path
        self._key = key
        self.records: list[Record] = []
        self._index: dict[str, set[int]] = {}
        self._tokens: list[list[str]] = []
        self._db: sqlite3.Connection | None = None
        if path:
            if not key:
                raise ValueError("التخزين الدائم محتاج مفتاح ٣٢ بايت")
            if len(key) != 32:
                raise privacy.PrivacyError("المفتاح لازم 32 بايت")
            self._db = sqlite3.connect(path)
            self._db.row_factory = sqlite3.Row
            self._db.execute(
                """CREATE TABLE IF NOT EXISTS durable_records (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT UNIQUE NOT NULL,
                    kind TEXT NOT NULL, role TEXT NOT NULL, at TEXT NOT NULL,
                    tags TEXT NOT NULL, sealed BLOB NOT NULL,
                    rolled INTEGER NOT NULL DEFAULT 0)"""
            )
            columns = {row["name"] for row in self._db.execute(
                "PRAGMA table_info(durable_records)")}
            if "rolled" not in columns:
                self._db.execute(
                    "ALTER TABLE durable_records ADD COLUMN rolled INTEGER NOT NULL DEFAULT 0")
            self._db.commit()
            self._load()

    @property
    def durable(self) -> bool:
        """بيكتب على قرص ومشفّر فعلًا؟ مش مجرد كلام في docstring."""
        return self._db is not None and self._key is not None

    def _load(self) -> None:
        assert self._db is not None and self._key is not None
        for row in self._db.execute(
                "SELECT id, kind, role, at, tags, sealed, rolled FROM durable_records"
                " ORDER BY seq"):
            text = privacy.open_sealed(self._key, row["sealed"],
                                       aad=row["id"].encode("utf-8")).decode("utf-8")
            record = Record(kind=row["kind"], text=text, role=row["role"],
                            at=row["at"], id=row["id"],
                            tags=tuple(filter(None, row["tags"].split(","))),
                            rolled=bool(row["rolled"]))
            self._remember(record)

    def _remember(self, record: Record) -> None:
        position = len(self.records)
        self.records.append(record)
        tokens = normalise(record.text)
        self._tokens.append(tokens)
        for token in set(tokens):
            self._index.setdefault(token, set()).add(position)

    # ------------------------------------------------------------- كتابة
    def add(self, kind: str, text: str, *, role: str = "",
            tags: tuple[str, ...] = (), at: str = "") -> Record:
        if kind not in KINDS:
            raise ValueError(f"نوع مش معروف: {kind}")
        body = (text or "").strip()
        if not body:
            raise ValueError("مفيش نص يتخزن")
        record = Record(kind=kind, text=body, role=role, tags=tuple(tags),
                        at=at or _now())
        self._remember(record)
        if self._db is not None and self._key is not None:
            sealed = privacy.seal(self._key, body.encode("utf-8"),
                                  aad=record.id.encode("utf-8"))
            self._db.execute(
                "INSERT INTO durable_records (id,kind,role,at,tags,sealed)"
                " VALUES (?,?,?,?,?,?)",
                (record.id, record.kind, record.role, record.at,
                 ",".join(record.tags), sealed),
            )
            self._db.commit()
        return record

    def add_turn(self, user_text: str, assistant_text: str) -> tuple[Record, Record]:
        return (self.add("message", user_text, role="user"),
                self.add("message", assistant_text, role="assistant"))

    # ------------------------------------------------------------- قراءة
    def search(self, query: str, *, k: int = 5) -> list[Record]:
        tokens = normalise(query or "")
        if not tokens:
            return []
        scores: dict[int, float] = {}
        total = max(1, len(self.records))
        for token in tokens:
            positions = self._index.get(token, set())
            if not positions:
                continue
            idf = math.log(1 + total / (1 + len(positions)))
            for position in positions:
                scores[position] = scores.get(position, 0.0) + idf
        ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
        return [self.records[position] for position, _ in ranked[:k]]

    def count(self, kind: str | None = None) -> int:
        if kind is None:
            return len(self.records)
        return sum(1 for record in self.records if record.kind == kind)

    def old_records(self, *, days: int, now: datetime | None = None) -> list[Record]:
        """القديم اللي لسه ماتلخّصش، ومن غير الملخصات نفسها."""
        now = now or datetime.now(timezone.utc)
        out = []
        for record in self.records:
            if record.rolled or record.kind == "summary":
                continue
            try:
                at = datetime.fromisoformat(record.at)
            except ValueError:
                continue
            if at.tzinfo is None:
                at = at.replace(tzinfo=timezone.utc)
            if (now - at).days >= days:
                out.append(record)
        return out

    # ------------------------------------------------------------- حذف
    def delete(self, record_id: str, *, by_user: bool, reason: str = "") -> bool:
        """الحذف بأمر صريح بس — ومفيش حذف تلقائي في أي مكان في الملف."""
        if not by_user:
            raise PermissionError("الحذف بأمر صاحب الحساب بس")
        for position, record in enumerate(self.records):
            if record.id == record_id:
                self.records.pop(position)
                self._tokens.pop(position)
                self._reindex()
                if self._db is not None:
                    self._db.execute("DELETE FROM durable_records WHERE id=?", (record_id,))
                    self._db.commit()
                return True
        return False

    def _reindex(self) -> None:
        self._index = {}
        for position, tokens in enumerate(self._tokens):
            for token in set(tokens):
                self._index.setdefault(token, set()).add(position)

    # ------------------------------------------------------------- ملخصات
    def rollup(self, *, days: int = 30, now: datetime | None = None) -> Record | None:
        """ملخص طويل المدى من القديم — من غير ما يمسح حاجة، ومن غير تكرار.

        العناصر اللي اتلخّصت بتتعلم `rolled=True`، فالنداء الجاي بياخد الجديد بس.
        """
        old = self.old_records(days=days, now=now)
        if not old:
            return None
        shown = old[:5]
        head = " | ".join(record.text[:60] for record in shown)
        tail = f" (أول {len(shown)} من {len(old)})" if len(old) > len(shown) else ""
        record = self.add("summary", f"ملخص {len(old)} عنصر قديم{tail}: {head}",
                          tags=("rollup",))
        for item in old:
            item.rolled = True
            if self._db is not None:
                self._db.execute("UPDATE durable_records SET rolled=1 WHERE id=?",
                                 (item.id,))
        if self._db is not None:
            self._db.commit()
        return record

    def stats(self) -> dict:
        return {"records": len(self.records),
                "messages": self.count("message"),
                "notes": self.count("note"),
                "decisions": self.count("decision"),
                "summaries": self.count("summary")}


def statement(memory: "DurableMemory | None" = None) -> str:
    """الكلام بيتقال على قد اللي متعمل فعلًا، مش أكتر."""
    if memory is not None and not memory.durable:
        return ("الذاكرة هنا في الرام بس: بتضيع لما العملية تقفل. "
                "عشان تبقى مشفّرة على القرص لازم مسار ومفتاح.")
    return ("كل اللي بينه وبين كيميت بيتخزن على جهازه مشفّر، مفيش تقليم تلقائي "
            "ولا حذف صامت، والاسترجاع شغال مع الوقت بفهرس وملخصات، "
            "والحذف بأمر صريح منه بس.")

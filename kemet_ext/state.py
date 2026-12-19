"""حالة صغيرة بتفضل بعد القفل: عدّادات المبادرة، وآخر مرة اتقال فيها تذكير.

من غير الملف ده، أي إعادة تشغيل بتصفّر «اقتراح واحد في اليوم» وبتخلّي التذكير
يضرب نفس الميعاد تاني. القيم مشفّرة، ومربوطة بالشخص والاسم.
"""
from __future__ import annotations

import json
import sqlite3
import struct
import threading

from . import privacy


class StateError(RuntimeError):
    """مفتاح ناقص أو قيمة تالفة."""


class StateStore:
    def __init__(self, path: str, *, key: bytes) -> None:
        if not key or len(key) != 32:
            raise StateError("حفظ الحالة محتاج مفتاح ٣٢ بايت")
        self.path = path
        self._key = key
        self._lock = threading.RLock()
        self.corrupt = 0          # صفوف تالفة اتقريت (للتنبيه، مش للسكوت)
        self.legacy_reads = 0     # صفوف اتقريت بالـAAD القديم
        self._db = sqlite3.connect(path, check_same_thread=False, timeout=10,
                                   isolation_level=None)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA busy_timeout=5000")
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS state (person TEXT NOT NULL, name TEXT NOT NULL,"
            " sealed BLOB NOT NULL, PRIMARY KEY (person, name))"
        )
        columns = {row[1] for row in self._db.execute("PRAGMA table_info(state)")}
        if "ver" not in columns:
            # قاعدة قديمة: بنزوّد عمود الإصدار بدل ما نكسر البيانات الموجودة.
            self._db.execute("ALTER TABLE state ADD COLUMN ver INTEGER NOT NULL DEFAULT 0")
        self._db.commit()

    @staticmethod
    def _part(value: bytes) -> bytes:
        return struct.pack(">I", len(value)) + value

    def _aad(self, person: str, name: str, ver: int = 0) -> bytes:
        """AAD بترميز طول: "a|b"+"c" و"a"+"b|c" مش هيتلخبطوا، وفيه سياق ونسخة صيغة."""
        return (b"state/v2" + self._part(b"state") + self._part(person.encode("utf-8"))
                + self._part(name.encode("utf-8")) + self._part(str(int(ver)).encode("ascii")))

    def _aad_old(self, person: str, name: str) -> bytes:
        return f"{person}|{name}".encode("utf-8")

    def _open_row(self, sealed: bytes, person: str, name: str, ver: int) -> bytes:
        """يفك بالصيغة الجديدة، وبيرجع للقديمة مرة واحدة بس لو الصف قديم."""
        try:
            return privacy.open_sealed(self._key, sealed, aad=self._aad(person, name, ver))
        except privacy.PrivacyError:
            plain = privacy.open_sealed(self._key, sealed, aad=self._aad_old(person, name))
            self.legacy_reads += 1
            return plain

    def get(self, person: str, name: str, default=None, *, on_corrupt: str = "raise"):
        """on_corrupt="raise" (الافتراضي، فشل مغلق) أو "default" مع عدّاد."""
        if on_corrupt not in ("raise", "default"):
            raise ValueError("on_corrupt لازم يكون raise أو default")
        row = self._db.execute(
            "SELECT sealed, ver FROM state WHERE person=? AND name=?", (person, name)).fetchone()
        if row is None:
            return default
        try:
            raw = self._open_row(row[0], person, name, int(row[1] or 0))
            return json.loads(raw.decode("utf-8"))
        except Exception as exc:  # noqa: BLE001 — قيمة تالفة
            self.corrupt += 1
            if on_corrupt == "default":
                return default
            raise StateError(f"حالة تالفة: {name} ({type(exc).__name__})") from exc

    def _next_ver(self, person: str, name: str) -> int:
        row = self._db.execute(
            "SELECT ver FROM state WHERE person=? AND name=?", (person, name)).fetchone()
        return (int(row[0]) + 1) if row else 1

    def _write(self, person: str, name: str, value) -> None:
        ver = self._next_ver(person, name)
        blob = json.dumps(value, ensure_ascii=False).encode("utf-8")
        sealed = privacy.seal(self._key, blob, aad=self._aad(person, name, ver))
        self._db.execute(
            "INSERT INTO state (person, name, sealed, ver) VALUES (?,?,?,?)"
            " ON CONFLICT(person, name) DO UPDATE SET sealed=excluded.sealed,"
            " ver=excluded.ver",
            (person, name, sealed, ver),
        )

    def update(self, person: str, name: str, change) -> object:
        """قراءة وتعديل وكتابة في معاملة واحدة: مفيش تحديث بيضيع بين نسختين."""
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                try:
                    current = self.get(person, name, None)
                except StateError:
                    current = None          # صف تالف = نبدأ من جديد، مش نقع
                new = change(current)
                self._write(person, name, new)
                self._db.execute("COMMIT")
            except Exception:
                self._db.execute("ROLLBACK")
                raise
        return new

    def set(self, person: str, name: str, value) -> None:
        with self._lock:
            self._write(person, name, value)
            self._db.commit()

    def clear(self, person: str, name: str) -> None:
        self._db.execute("DELETE FROM state WHERE person=? AND name=?", (person, name))
        self._db.commit()

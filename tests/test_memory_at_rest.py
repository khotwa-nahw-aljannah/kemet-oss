"""جولة ٣ — الذاكرة: قفل، تشفير على القرص، وربط الصف بمكانه."""
from __future__ import annotations

import os
import sqlite3
import stat
import threading

import pytest

from kemet_ext import companion_memory as cm

KEY = bytes(range(32))


def test_a_memory_without_a_path_is_refused():
    with pytest.raises(cm.MemoryError):
        cm.CompanionMemory("")


def test_a_disk_memory_without_a_key_is_refused(tmp_path):
    with pytest.raises(cm.MemoryError, match="مفتاح"):
        cm.CompanionMemory(str(tmp_path / "mem.db"))


def test_memory_that_survives_a_restart_is_the_default_for_a_path(tmp_path):
    path = str(tmp_path / "mem.db")
    first = cm.CompanionMemory(path, key=KEY)
    first.add_message("p1", "user", "اسمي أحمد")
    again = cm.CompanionMemory(path, key=KEY)
    assert [t for _, t in again.recent("p1")] == ["اسمي أحمد"]


def test_the_text_is_not_readable_on_disk(tmp_path):
    path = str(tmp_path / "mem.db")
    mem = cm.CompanionMemory(path, key=KEY)
    mem.add_message("p1", "user", "اسمي أحمد ومن سكان دمياط")
    mem.remember("p1", "الاسم", "أحمد", source_message_id="m1", verify_source=False)
    mem.set_summary("p1", "ملخص فيه أحمد")
    mem.add_event("p1", "سفر", "رايح القاهرة", source_message_id="m2")
    with open(path, "rb") as fh:
        blob = fh.read()
    for word in ("أحمد".encode("utf-8"), "دمياط".encode("utf-8"), "القاهرة".encode("utf-8")):
        assert word not in blob
    raw = sqlite3.connect(path)
    stored = [row[0] for row in raw.execute("SELECT text FROM messages")]
    assert stored and all(text.startswith(cm.SEALED_PREFIX) for text in stored)


def test_the_memory_file_is_private(tmp_path):
    path = str(tmp_path / "mem.db")
    cm.CompanionMemory(path, key=KEY)
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600


def test_a_sealed_row_cannot_be_moved_to_another_person(tmp_path):
    path = str(tmp_path / "mem.db")
    mem = cm.CompanionMemory(path, key=KEY)
    mem.remember("p1", "الاسم", "أحمد", source_message_id="m1", verify_source=False)
    mem.remember("p2", "الاسم", "محمود", source_message_id="m2", verify_source=False)
    sealed = mem._db.execute("SELECT value FROM facts WHERE person_id='p1'").fetchone()[0]
    mem._db.execute("UPDATE facts SET value=? WHERE person_id='p2'", (sealed,))
    mem._db.commit()
    with pytest.raises(Exception):
        mem.facts("p2")


def test_an_old_plaintext_row_still_reads_and_is_counted(tmp_path):
    path = str(tmp_path / "mem.db")
    mem = cm.CompanionMemory(path, key=KEY)
    mem._db.execute(
        "INSERT INTO messages (person_id, role, text, message_id, at, rid)"
        " VALUES ('p1','user','كلام قديم','m1','2026-01-01T00:00:00+00:00','')")
    mem._db.commit()
    assert [t for _, t in mem.recent("p1")] == ["كلام قديم"]
    assert mem.plaintext_rows == 1


def test_parallel_writes_from_many_threads_do_not_crash(tmp_path):
    mem = cm.CompanionMemory(str(tmp_path / "mem.db"), key=KEY)
    errors: list[str] = []

    def write(index: int) -> None:
        try:
            mem.add_message("p1", "user", f"رسالة {index}")
            mem.remember("p1", f"k{index}", f"v{index}", source_message_id=f"m{index}", verify_source=False)
        except Exception as exc:  # noqa: BLE001
            errors.append(repr(exc))

    threads = [threading.Thread(target=write, args=(i,)) for i in range(30)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    assert len(mem.facts("p1")) == 30
    assert len(mem.recent("p1", max_tokens=10_000)) == 30


# ---- جولة ٣: النمو، الحذف الفعلي، والمصدر
def test_recent_reads_a_bounded_page(tmp_path):
    mem = cm.CompanionMemory(str(tmp_path / "mem.db"), key=KEY)
    for index in range(30):
        mem.add_message("p1", "user", f"رسالة {index}")
    page = mem.recent("p1", max_tokens=10_000, limit=5)
    assert [t for _, t in page] == [f"رسالة {i}" for i in range(25, 30)]


def test_the_messages_index_exists(tmp_path):
    mem = cm.CompanionMemory(str(tmp_path / "mem.db"), key=KEY)
    names = {row[0] for row in mem._db.execute(
        "SELECT name FROM sqlite_master WHERE type='index'")}
    assert "messages_person_idx" in names


def test_deleting_a_person_really_removes_the_bytes(tmp_path):
    path = str(tmp_path / "mem.db")
    mem = cm.CompanionMemory(path, key=KEY)
    mem.add_message("p1", "user", "كلام سرّي جدًا لازم يتمسح")
    mem.remember("p1", "الاسم", "أحمد", source_message_id="m1", verify_source=False)
    mem.delete_person("p1")
    assert mem.recent("p1") == [] and mem.facts("p1") == []
    with open(path, "rb") as fh:
        assert "سرّي".encode("utf-8") not in fh.read()


def test_a_new_table_with_a_person_column_is_cleared_too(tmp_path):
    mem = cm.CompanionMemory(str(tmp_path / "mem.db"), key=KEY)
    mem._db.execute("CREATE TABLE extra (person_id TEXT, note TEXT)")
    mem._db.execute("INSERT INTO extra VALUES ('p1', 'قديم')")
    mem._db.commit()
    mem.delete_person("p1")
    assert mem._db.execute("SELECT COUNT(*) FROM extra").fetchone()[0] == 0


def test_a_fact_from_an_unknown_source_is_refused_by_default(tmp_path):
    mem = cm.CompanionMemory(str(tmp_path / "mem.db"), key=KEY)
    with pytest.raises(cm.MemoryError, match="المصدر"):
        mem.remember("p1", "الاسم", "أحمد", source_message_id="مش-موجود")


def test_one_source_message_cannot_be_recorded_twice(tmp_path):
    mem = cm.CompanionMemory(str(tmp_path / "mem.db"), key=KEY)
    mem.add_message("p1", "user", "اسمي أحمد", message_id="m1")
    mem.remember("p1", "الاسم", "أحمد", source_message_id="m1")
    with pytest.raises(Exception):
        mem.add_message("p1", "user", "اسمي أحمد", message_id="m1")

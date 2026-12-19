"""الذاكرة الدائمة: بتفضل بعد القفل، ومشفّرة على القرص فعلًا."""
from __future__ import annotations

import pytest

from kemet_ext import durable_memory, privacy

KEY = bytes(range(32))


def _memory(path):
    return durable_memory.DurableMemory(str(path), key=KEY)


# بند المراجعة px-2-1 — الدليل على إنه مقفول
def test_records_survive_a_restart(tmp_path):
    db = tmp_path / "memory.sqlite"
    first = _memory(db)
    first.add("note", "مراجعة النحو بكرة")
    again = _memory(db)
    assert [r.text for r in again.records] == ["مراجعة النحو بكرة"]


def test_search_works_after_a_restart(tmp_path):
    db = tmp_path / "memory.sqlite"
    first = _memory(db)
    first.add("note", "مراجعة النحو بكرة")
    first.add("note", "مذاكرة الفيزياء")
    again = _memory(db)
    hits = [r.text for r in again.search("النحو")]
    assert hits and "النحو" in hits[0]


def test_the_file_does_not_contain_the_plain_text(tmp_path):
    db = tmp_path / "memory.sqlite"
    _memory(db).add("message", "رقمي السري 01000000000")
    raw = db.read_bytes()
    assert b"01000000000" not in raw
    assert "01000000000".encode() not in raw


def test_a_wrong_key_is_refused_not_silently_empty(tmp_path):
    db = tmp_path / "memory.sqlite"
    _memory(db).add("note", "سر")
    with pytest.raises(privacy.PrivacyError):
        durable_memory.DurableMemory(str(db), key=bytes(32))


def test_a_tampered_row_is_refused(tmp_path):
    db = tmp_path / "memory.sqlite"
    _memory(db).add("note", "سر")
    import sqlite3
    conn = sqlite3.connect(db)
    sealed = conn.execute("SELECT sealed FROM durable_records").fetchone()[0]
    conn.execute("UPDATE durable_records SET sealed=?", (sealed[:-1] + bytes([sealed[-1] ^ 1]),))
    conn.commit()
    conn.close()
    with pytest.raises(privacy.PrivacyError):
        _memory(db)


def test_delete_removes_it_from_the_disk(tmp_path):
    db = tmp_path / "memory.sqlite"
    memory = _memory(db)
    record = memory.add("note", "سر")
    assert memory.delete(record.id, by_user=True) is True
    assert _memory(db).records == []


def test_durability_needs_a_key(tmp_path):
    with pytest.raises(ValueError):
        durable_memory.DurableMemory(str(tmp_path / "x.sqlite"))


def test_statement_is_honest_about_memory_only_mode():
    loose = durable_memory.DurableMemory()
    assert loose.durable is False
    assert "بتضيع" in durable_memory.statement(loose)


def test_statement_is_honest_about_disk_mode(tmp_path):
    memory = _memory(tmp_path / "memory.sqlite")
    assert memory.durable is True
    assert "مشفّر" in durable_memory.statement(memory)

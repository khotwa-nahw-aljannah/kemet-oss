"""بنود بيربليكسيتي جولة ٢ — المتوسط والمنخفض: الخزنة والحالة."""
from __future__ import annotations

import base64
import json
import os
import threading

import pytest

from kemet_ext import localstore as ls
from kemet_ext import privacy
from kemet_ext import state as state_mod

PASS = "عبارة استرداد طويلة ١٢٣"


def _vault(tmp_path, name="v.db"):
    return ls.Vault.create(str(tmp_path / name), PASS)


# px2-13 — رقم الجيل مبيزيدش قبل نجاح الكتابة
def test_a_failed_save_does_not_advance_the_generation(tmp_path, monkeypatch):
    vault = _vault(tmp_path)
    before = vault.generation
    monkeypatch.setattr(ls, "MAX_VAULT_BYTES", 10)
    with pytest.raises(ls.VaultError):
        vault.put("x", "y")
    assert vault.generation == before
    monkeypatch.setattr(ls, "MAX_VAULT_BYTES", 8 * 1024 * 1024)
    vault.put("x", "y")                      # الحفظ اللي بعده بيكمل من نفس الرقم
    assert vault.generation == before + 1
    assert ls.Vault.open(vault.path, PASS).get("x") == "y"


# px2-14 — قفل بين الخيوط، نسخة احتياطية متدرجة، ومفيش مسار مؤقت ثابت
def test_parallel_saves_leave_a_valid_vault(tmp_path):
    vault = _vault(tmp_path)
    errors: list[str] = []

    def writer(tag: str) -> None:
        try:
            for index in range(5):
                vault.put(f"{tag}{index}", "قيمة")
        except Exception as exc:  # noqa: BLE001
            errors.append(repr(exc))

    threads = [threading.Thread(target=writer, args=(t,)) for t in "abc"]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    reopened = ls.Vault.open(vault.path, PASS)
    assert reopened.get("a0") == "قيمة"
    assert os.path.exists(vault.path + ".bak.1")
    assert not os.path.exists(vault.path + ".tmp")     # مفيش مسار مؤقت ثابت


def test_a_missing_vault_is_recovered_from_the_backup(tmp_path):
    vault = _vault(tmp_path)
    vault.put("a", "1")
    vault.put("b", "2")
    os.unlink(vault.path)                              # العملية وقعت بين النسخ والاستبدال
    recovered = ls.Vault.open(vault.path, PASS)
    assert recovered.recovered_from_backup is True
    assert recovered.get("a") == "1"


# px2-16 — إعدادات الاشتقاق من الهيدر، ومفيش تخفيض
# بند المراجعة px-2-15 — الدليل على إنه مقفول
def test_a_weakened_kdf_header_is_refused(tmp_path):
    vault = _vault(tmp_path)
    vault.put("a", "1")
    with open(vault.path, "rb") as fh:
        header, payload = fh.read().split(b"\n", 1)
    meta = json.loads(header.decode("utf-8"))
    meta["kdf"]["n"] = 2 ** 10
    with open(vault.path, "wb") as fh:
        fh.write(json.dumps(meta).encode("utf-8") + b"\n" + payload)
    with pytest.raises(ls.VaultError, match="أضعف"):
        ls.Vault.open(vault.path, PASS)


def test_a_header_generation_that_disagrees_with_the_body_is_refused(tmp_path):
    vault = _vault(tmp_path)
    vault.put("a", "1")
    with open(vault.path, "rb") as fh:
        header, payload = fh.read().split(b"\n", 1)
    meta = json.loads(header.decode("utf-8"))
    meta["gen"] = int(meta["gen"]) + 5
    with open(vault.path, "wb") as fh:
        fh.write(json.dumps(meta).encode("utf-8") + b"\n" + payload)
    with pytest.raises(ls.VaultError):
        ls.Vault.open(vault.path, PASS)


# px2-17 — الحجم بيتفحص قبل القراءة
def test_a_huge_file_is_refused_before_reading_it(tmp_path):
    path = tmp_path / "big.db"
    path.write_bytes(b"x" * (ls.MAX_VAULT_BYTES + 1))
    with pytest.raises(ls.VaultError, match="أكبر"):
        ls.Vault.open(str(path), PASS)


def test_a_huge_blob_is_refused_before_decoding(tmp_path):
    blob = base64.b64encode(b"x" * (ls.MAX_VAULT_BYTES + 1024 * 1024)).decode("ascii")
    with pytest.raises(ls.VaultError, match="أكبر"):
        ls.Vault.from_blob(blob, PASS, str(tmp_path / "b.db"))


# px2-18 — صيغة سجل السيرفر، والقيمة بتوصل نص
def test_a_server_record_is_moved_as_a_value_not_a_dict(tmp_path):
    vault = _vault(tmp_path)
    records = {"phone": {"v": "+2010", "at": "2020-01-01T00:00:00+00:00"}}
    out = ls.migrate(ls.plan_migration(records), vault, records, approved=False)
    assert out["moved"] == ["phone"]
    assert vault.get("phone") == "+2010"


# px2-19 — تعادل حتمي مش معتمد على ترتيب الوصول
def test_an_equal_timestamp_keeps_the_local_value(tmp_path):
    here = _vault(tmp_path, "here.db")
    there = _vault(tmp_path, "there.db")
    here.put("note", "محلي")
    there.put("note", "بعيد")
    there.records["note"]["at"] = here.records["note"]["at"]
    assert here.merge(there) == 0
    assert here.get("note") == "محلي"


# px2-10 / px2-7 — إصدار الصف وAAD بترميز طول
def test_each_write_bumps_the_row_version(tmp_path):
    store = state_mod.StateStore(str(tmp_path / "s.sqlite"), key=bytes(range(32)))
    store.set("p", "k", 1)
    store.set("p", "k", 2)
    versions = [row[0] for row in store._db.execute("SELECT ver FROM state")]
    assert versions == [2]


def test_a_sealed_row_cannot_be_swapped_into_another_name(tmp_path):
    store = state_mod.StateStore(str(tmp_path / "s.sqlite"), key=bytes(range(32)))
    store.set("a|b", "c", "سري")
    store.set("a", "b|c", "علني")
    sealed = store._db.execute(
        "SELECT sealed FROM state WHERE person='a|b'").fetchone()[0]
    store._db.execute("UPDATE state SET sealed=? WHERE person='a'", (sealed,))
    store._db.commit()
    with pytest.raises(state_mod.StateError):
        store.get("a", "b|c")


def test_an_old_row_still_reads_and_is_counted(tmp_path):
    store = state_mod.StateStore(str(tmp_path / "s.sqlite"), key=bytes(range(32)))
    sealed = privacy.seal(bytes(range(32)), json.dumps({"n": 7}).encode("utf-8"),
                          aad="p|k".encode("utf-8"))
    store._db.execute("INSERT INTO state (person,name,sealed,ver) VALUES (?,?,?,0)",
                      ("p", "k", sealed))
    store._db.commit()
    assert store.get("p", "k") == {"n": 7}
    assert store.legacy_reads == 1


# px2-11 — الصف التالف بيتعزل بدل ما يوقف القراءة
def test_a_corrupt_row_is_isolated_when_asked(tmp_path):
    store = state_mod.StateStore(str(tmp_path / "s.sqlite"), key=bytes(range(32)))
    store.set("p", "k", {"n": 1})
    store._db.execute("UPDATE state SET sealed=? WHERE person='p'", (b"\x00" * 40,))
    store._db.commit()
    assert store.get("p", "k", default={"n": 0}, on_corrupt="default") == {"n": 0}
    assert store.corrupt == 1
    with pytest.raises(state_mod.StateError, match="تالفة"):
        store.get("p", "k")


def test_a_corrupt_row_does_not_stop_the_next_update(tmp_path):
    store = state_mod.StateStore(str(tmp_path / "s.sqlite"), key=bytes(range(32)))
    store.set("p", "k", {"n": 1})
    store._db.execute("UPDATE state SET sealed=? WHERE person='p'", (b"\x00" * 40,))
    store._db.commit()
    assert store.update("p", "k", lambda old: {"n": (old or {}).get("n", 0) + 1}) == {"n": 1}
    assert store.get("p", "k") == {"n": 1}

"""الخزنة المحلية: مشفّرة على الجهاز، والسيرفر بيشيل صندوق مقفول."""
from __future__ import annotations

import base64

import pytest

from kemet_ext import localstore as ls

PASS = "عبارة استرداد طويلة"


def _soon(seconds: int) -> str:
    from datetime import datetime, timedelta, timezone
    return (datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat()


def make(tmp_path, name="vault.db"):
    return ls.Vault.create(str(tmp_path / name), PASS)


def test_a_vault_round_trips_through_disk(tmp_path):
    vault = make(tmp_path)
    vault.put("phone", "+201000000000")
    vault.save()
    again = ls.Vault.open(vault.path, PASS)
    assert again.get("phone") == "+201000000000"


def test_the_file_on_disk_has_no_readable_value(tmp_path):
    vault = make(tmp_path)
    vault.put("phone", "+201000000000")
    vault.save()
    raw = open(vault.path, "rb").read()
    assert b"201000000000" not in raw


def test_the_wrong_passphrase_is_refused(tmp_path):
    vault = make(tmp_path)
    vault.put("x", "y")
    vault.save()
    with pytest.raises(ls.VaultError):
        ls.Vault.open(vault.path, "عبارة غلط")


def test_a_tampered_file_is_refused(tmp_path):
    vault = make(tmp_path)
    vault.put("x", "y")
    vault.save()
    raw = bytearray(open(vault.path, "rb").read())
    raw[-10] ^= 0x01
    open(vault.path, "wb").write(bytes(raw))
    with pytest.raises(ls.VaultError):
        ls.Vault.open(vault.path, PASS)


def test_the_server_blob_is_opaque():
    vault = ls.Vault.create("/tmp/does-not-matter.db", PASS)
    vault.put("note", "سر خاص")
    blob = vault.blob_for_server()
    assert "سر خاص" not in blob
    assert "سر خاص".encode("utf-8") not in base64.b64decode(blob)


def test_a_new_device_opens_the_server_blob(tmp_path):
    vault = make(tmp_path, "a.db")
    vault.put("phone", "+2010")
    blob = vault.blob_for_server()
    other = ls.Vault.from_blob(blob, PASS, str(tmp_path / "b.db"))
    assert other.get("phone") == "+2010"


def test_merging_keeps_the_newer_value(tmp_path):
    a = make(tmp_path, "a.db")
    a.put("theme", "dark")
    b = make(tmp_path, "b.db")
    b.put("theme", "light")
    b.records["theme"]["at"] = _soon(60)
    assert a.merge(b) == 1
    assert a.get("theme") == "light"


def test_a_far_future_clock_does_not_win_the_merge(tmp_path):
    a = make(tmp_path, "a.db")
    a.put("theme", "dark")
    b = make(tmp_path, "b.db")
    b.put("theme", "light")
    b.records["theme"]["at"] = "2999-01-01T00:00:00+00:00"   # ساعة جهاز بايظة
    assert a.merge(b) == 0
    assert a.get("theme") == "dark"


def test_delete_removes_a_field(tmp_path):
    vault = make(tmp_path)
    vault.put("x", "1")
    assert vault.delete("x") is True
    assert vault.get("x") is None


def test_migration_moves_but_does_not_delete_without_approval(tmp_path):
    vault = make(tmp_path)
    records = {"phone": "+2010", "note": "سري"}
    plan = ls.plan_migration(records)
    assert plan.requires_approval is True
    out = ls.migrate(plan, vault, records, approved=False)
    assert out["deleted_on_server"] == []
    assert vault.get("phone") == "+2010"
    assert "موافقتك" in out["note"]


def test_migration_never_claims_a_delete_it_did_not_do(tmp_path):
    vault = make(tmp_path)
    records = {"phone": "+2010"}
    plan = ls.plan_migration(records)
    plan.approved = True
    out = ls.migrate(plan, vault, records, approved=True)
    assert out["deleted_on_server"] == []
    assert out["pending_server_delete"] == ["phone"]


def test_the_plan_summary_asks_before_deleting():
    plan = ls.plan_migration({"a": "1", "b": "2"})
    assert "موافقة" in plan.summary()
    assert plan.move == ["a", "b"]


def test_the_limits_include_the_lost_passphrase():
    limits = ls.limits()
    assert "عبارة الاسترداد" in limits["lost_passphrase"]
    assert "مش قادر" in limits["server"]


def test_an_empty_passphrase_is_refused():
    with pytest.raises(ls.VaultError):
        ls.Vault.create("/tmp/x.db", "   ")

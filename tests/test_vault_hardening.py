"""الخزنة: الحفظ تلقائي، نسخة احتياطية، وحذف مايرجعش من جهاز تاني."""
from __future__ import annotations

import os
import stat

import pytest

from kemet_ext import localstore as ls

PASS = "عبارة استرداد طويلة"


def _vault(tmp_path, name="v.db"):
    return ls.Vault.create(str(tmp_path / name), PASS)


# بند المراجعة px-2-11 — الدليل على إنه مقفول
def test_put_saves_without_an_extra_call(tmp_path):
    vault = _vault(tmp_path)
    vault.put("phone", "+2010")
    again = ls.Vault.open(vault.path, PASS)
    assert again.get("phone") == "+2010"


def test_delete_saves_too(tmp_path):
    vault = _vault(tmp_path)
    vault.put("phone", "+2010")
    assert vault.delete("phone") is True
    assert ls.Vault.open(vault.path, PASS).get("phone") is None


def test_a_backup_is_kept_and_the_file_is_private(tmp_path):
    vault = _vault(tmp_path)
    vault.put("a", "1")
    vault.put("b", "2")
    assert os.path.exists(vault.path + ".bak")
    mode = stat.S_IMODE(os.stat(vault.path).st_mode)
    assert mode == 0o600


# بند المراجعة px-2-12 — الدليل على إنه مقفول
def test_a_deleted_field_does_not_come_back_from_another_device(tmp_path):
    here = _vault(tmp_path, "here.db")
    there = _vault(tmp_path, "there.db")
    here.put("phone", "+2010")
    there.put("phone", "+2010")
    there.save()
    here.delete("phone")                      # حذفه بعد ما الجهاز التاني كان عنده
    here.merge(there)
    assert here.get("phone") is None


def test_the_newer_value_wins_on_merge(tmp_path):
    here = _vault(tmp_path, "here.db")
    there = _vault(tmp_path, "there.db")
    here.put("note", "قديم")
    there.put("note", "جديد")
    from datetime import datetime, timedelta, timezone
    there.records["note"]["at"] = (
        datetime.now(timezone.utc) + timedelta(seconds=60)).isoformat()
    here.merge(there)
    assert here.get("note") == "جديد"


def test_a_short_passphrase_is_refused(tmp_path):
    with pytest.raises(ls.VaultError):
        ls.Vault.create(str(tmp_path / "x.db"), "قصيرة")


def test_a_too_big_vault_is_refused(tmp_path, monkeypatch):
    vault = _vault(tmp_path)
    monkeypatch.setattr(ls, "MAX_VAULT_BYTES", 10)
    with pytest.raises(ls.VaultError):
        vault.put("x", "y")


def test_approval_only_controls_the_server_delete(tmp_path):
    """معنى واحد للموافقة: النقل بيحصل، والحذف من السيرفر بيتطلب بس لما approved=True."""
    vault = _vault(tmp_path)
    quiet = ls.migrate(ls.plan_migration({"phone": "+2010"}), vault,
                       {"phone": "+2010"}, approved=False)
    assert quiet["deleted_on_server"] == [] and "pending_server_delete" not in quiet
    assert vault.get("phone") == "+2010"


def test_a_newer_local_value_is_not_overwritten_by_the_server(tmp_path):
    vault = _vault(tmp_path)
    vault.put("note", "محلي جديد")
    plan = ls.plan_migration({"note": "سيرفر قديم"})
    plan.approved = True
    out = ls.migrate(plan, vault, {"note": "سيرفر قديم"}, approved=True)
    assert out["skipped_newer_local"] == ["note"]
    assert vault.get("note") == "محلي جديد"


def test_an_older_vault_copy_is_refused(tmp_path):
    path = str(tmp_path / "v.db")
    vault = ls.Vault.create(path, PASS)
    vault.put("a", "1")
    old = open(path, "rb").read()          # نسخة قديمة قبل الحفظ الجديد
    vault.put("b", "2")
    with open(path, "wb") as fh:
        fh.write(old)                       # السيرفر رجّع نسخة قديمة
    with pytest.raises(ls.VaultError):
        ls.Vault.open(path, PASS)


def test_the_current_copy_still_opens(tmp_path):
    path = str(tmp_path / "v.db")
    vault = ls.Vault.create(path, PASS)
    vault.put("a", "1")
    assert ls.Vault.open(path, PASS).get("a") == "1"

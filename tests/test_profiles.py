"""profiles: كل حساب ليه خزنته، ومفيش تسريب بينهم."""
from __future__ import annotations

import pytest

from kemet_ext import channel_keys, localstore, profiles as pf


def test_a_profile_has_its_own_vault(tmp_path):
    manager = pf.Profiles(str(tmp_path))
    manager.create("أحمد", "عبارة أحمد الطويلة")
    manager.create("سارة", "عبارة سارة الطويلة")
    assert manager.names() == ["أحمد", "سارة"]
    assert manager.vault_path_for("أحمد") != manager.vault_path_for("سارة")


def test_data_in_one_profile_is_invisible_in_the_other(tmp_path):
    manager = pf.Profiles(str(tmp_path))
    manager.create("أحمد", "عبارة أحمد الطويلة")
    manager.create("سارة", "عبارة سارة الطويلة")
    ahmed = manager.open("أحمد", "عبارة أحمد الطويلة")
    ahmed.put("phone", "+2010")
    ahmed.save()
    sara = manager.open("سارة", "عبارة سارة الطويلة")
    assert sara.get("phone") is None
    assert sara.names() == []


def test_a_profile_cannot_be_opened_with_the_other_passphrase(tmp_path):
    manager = pf.Profiles(str(tmp_path))
    manager.create("أحمد", "عبارة أحمد الطويلة")
    with pytest.raises(localstore.VaultError):
        manager.open("أحمد", "عبارة سارة الطويلة")


def test_switching_changes_the_current_profile(tmp_path):
    manager = pf.Profiles(str(tmp_path))
    manager.create("أحمد", "عبارة أحمد الطويلة")
    manager.create("سارة", "عبارة سارة الطويلة")
    manager.switch("سارة", "عبارة سارة الطويلة")
    assert manager.current == "سارة"


def test_switching_needs_the_right_passphrase(tmp_path):
    manager = pf.Profiles(str(tmp_path))
    manager.create("أحمد", "عبارة أحمد الطويلة")
    with pytest.raises(localstore.VaultError):
        manager.switch("أحمد", "عبارة تانية خالص")


def test_an_invalid_name_is_refused(tmp_path):
    with pytest.raises(pf.ProfileError):
        pf.Profiles(str(tmp_path)).create("../etc", "عبارة طويلة للاختبار")


def test_a_duplicate_name_is_refused(tmp_path):
    manager = pf.Profiles(str(tmp_path))
    manager.create("أحمد", "عبارة أحمد الطويلة")
    with pytest.raises(pf.ProfileError):
        manager.create("أحمد", "عبارة تانية خالص")


def test_removing_a_profile_removes_its_data(tmp_path):
    manager = pf.Profiles(str(tmp_path))
    manager.create("أحمد", "عبارة أحمد الطويلة")
    assert manager.remove("أحمد", passphrase="عبارة أحمد الطويلة", confirm=True) is True
    assert manager.names() == []


# بند المراجعة px-1-13 — الدليل على إنه مقفول
def test_removing_needs_a_confirmation(tmp_path):
    manager = pf.Profiles(str(tmp_path))
    manager.create("أحمد", "عبارة أحمد الطويلة")
    with pytest.raises(pf.ProfileError):
        manager.remove("أحمد", passphrase="عبارة أحمد الطويلة", confirm=False)
    assert manager.names() == ["أحمد"]


def test_removing_needs_the_right_passphrase(tmp_path):
    manager = pf.Profiles(str(tmp_path))
    manager.create("أحمد", "عبارة أحمد الطويلة")
    with pytest.raises(localstore.VaultError):
        manager.remove("أحمد", passphrase="عبارة تانية خالص", confirm=True)
    assert manager.names() == ["أحمد"]


def test_a_folder_that_is_not_a_profile_is_not_deleted(tmp_path):
    manager = pf.Profiles(str(tmp_path))
    (tmp_path / "مجلد").mkdir()
    with pytest.raises(pf.ProfileError):
        manager.remove("مجلد", passphrase="عبارة أحمد الطويلة", confirm=True)
    assert (tmp_path / "مجلد").exists()


def test_keys_are_scoped_to_the_profile():
    a = pf.scoped_key("أحمد", "wa", "+201000000000")
    b = pf.scoped_key("سارة", "wa", "+201000000000")
    assert a != b
    assert a.startswith("أحمد|wa:")


def test_channel_keys_still_separate_channels_inside_one_profile():
    assert pf.scoped_key("أحمد", "wa", "+201000000000") != pf.scoped_key("أحمد", "tg", "+201000000000")


def test_a_profile_name_with_a_separator_is_refused():
    with pytest.raises(pf.ProfileError):
        pf.scoped_key("أحمد|سارة", "wa", "+201000000000")

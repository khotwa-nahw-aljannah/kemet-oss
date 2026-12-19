"""جولة ٢ للتشفير: حلقة مفاتيح، ملح لكل تثبيت، وrotation."""
from __future__ import annotations

import os

import pytest

from kemet_ext import privacy

ENV = {"KEMET_DATA_KEY": "ab" * 32}


def test_the_envelope_carries_a_key_id():
    token = privacy.encrypt_field("x", "phone", ENV)
    kid = privacy.KeyRing.kid_for(bytes.fromhex(ENV["KEMET_DATA_KEY"]))
    assert token.startswith(privacy.ENVELOPE_V2 + kid + ":")


def test_rotation_reads_old_rows_with_the_old_key():
    old_key = "ab" * 32
    new_key = "cd" * 32
    old_token = privacy.encrypt_field("01000000000", "phone", {"KEMET_DATA_KEY": old_key})
    env = {"KEMET_DATA_KEY": new_key, "KEMET_DATA_KEY_OLD": old_key}
    assert privacy.decrypt_field(old_token, "phone", env) == "01000000000"
    fresh = privacy.encrypt_field("01000000000", "phone", env)
    assert fresh.startswith(privacy.ENVELOPE_V2 + privacy.KeyRing.kid_for(bytes.fromhex(new_key)))


def test_an_unknown_key_id_is_refused():
    token = privacy.encrypt_field("x", "phone", {"KEMET_DATA_KEY": "ab" * 32})
    with pytest.raises(privacy.PrivacyError):
        privacy.decrypt_field(token, "phone", {"KEMET_DATA_KEY": "ef" * 32})


def test_the_salt_is_per_install(tmp_path):
    a = privacy.master_key({"KEMET_DATA_KEY": "عبارة طويلة للتجربة"}, salt_path=str(tmp_path / "a.bin"))
    b = privacy.master_key({"KEMET_DATA_KEY": "عبارة طويلة للتجربة"}, salt_path=str(tmp_path / "b.bin"))
    assert a != b                     # ملح مختلف = مفتاح مختلف


def test_the_salt_file_is_private(tmp_path):
    path = tmp_path / "salt.bin"
    privacy.master_key({"KEMET_DATA_KEY": "عبارة طويلة للتجربة"}, salt_path=str(path))
    assert oct(os.stat(path).st_mode & 0o777) == "0o600"


def test_the_env_is_scrubbed_after_startup(monkeypatch):
    monkeypatch.setenv("KEMET_DATA_KEY", "ab" * 32)
    assert privacy.scrub_env() == ["KEMET_DATA_KEY"]
    assert "KEMET_DATA_KEY" not in os.environ


def test_assemble_loads_the_ring_once_and_scrubs(monkeypatch):
    from kemet_ext import assemble

    monkeypatch.setenv("KEMET_DATA_KEY", "ab" * 32)
    rt = assemble.build({}, open_bot=True)
    assert rt.state is None            # مفيش مسار حالة
    assert "KEMET_DATA_KEY" not in os.environ

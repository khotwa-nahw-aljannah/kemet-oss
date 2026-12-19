"""الخصوصية: تشفير متحقّق من المواصفة، تقليل السياق، ومنع التتبع."""
from __future__ import annotations

import pytest

from kemet_ext import privacy

# RFC 8439 §2.8.2 — المتجه الرسمي لـChaCha20-Poly1305
RFC_KEY = bytes.fromhex(
    "808182838485868788898a8b8c8d8e8f909192939495969798999a9b9c9d9e9f")
RFC_NONCE = bytes.fromhex("070000004041424344454647")
RFC_AAD = bytes.fromhex("50515253c0c1c2c3c4c5c6c7")
RFC_PLAINTEXT = (b"Ladies and Gentlemen of the class of '99: If I could offer you "
                 b"only one tip for the future, sunscreen would be it.")
RFC_CIPHERTEXT = bytes.fromhex(
    "d31a8d34648e60db7b86afbc53ef7ec2a4aded51296e08fea9e2b5a736ee62d6"
    "3dbea45e8ca9671282fafb69da92728b1a71de0a9e060b2905d6a5b67ecd3b36"
    "92ddbd7f2d778b8c9803aee328091b58fab324e4fad675945585808b4831d7bc"
    "3ff4def08e4b7a9de576d26586cec64b6116")
RFC_TAG = bytes.fromhex("1ae10b594f09e26a7e902ecbd0600691")

ENV = {"KEMET_DATA_KEY": "00" * 32}


def test_the_cipher_matches_the_official_test_vector():
    sealed = privacy.seal(RFC_KEY, RFC_PLAINTEXT, aad=RFC_AAD, nonce=RFC_NONCE)
    assert sealed[:12] == RFC_NONCE
    assert sealed[12:-16] == RFC_CIPHERTEXT
    assert sealed[-16:] == RFC_TAG


def test_opening_the_official_vector_gives_the_plaintext_back():
    sealed = RFC_NONCE + RFC_CIPHERTEXT + RFC_TAG
    assert privacy.open_sealed(RFC_KEY, sealed, aad=RFC_AAD) == RFC_PLAINTEXT


def test_a_flipped_bit_is_refused():
    sealed = bytearray(privacy.seal(RFC_KEY, b"secret", nonce=b"\x01" * 12))
    sealed[13] ^= 0x01
    with pytest.raises(privacy.PrivacyError):
        privacy.open_sealed(RFC_KEY, bytes(sealed))


def test_the_wrong_key_is_refused():
    sealed = privacy.seal(RFC_KEY, b"secret")
    with pytest.raises(privacy.PrivacyError):
        privacy.open_sealed(b"\x00" * 32, sealed)


def test_every_seal_uses_a_fresh_nonce():
    seen = {privacy.seal(RFC_KEY, b"same")[:12] for _ in range(20)}
    assert len(seen) == 20


def test_a_field_round_trips():
    token = privacy.encrypt_field("01000000000", "phone", ENV)
    assert token.startswith(privacy.ENVELOPE_CURRENT)
    assert "01000000000" not in token
    assert privacy.decrypt_field(token, "phone", ENV) == "01000000000"


def test_a_field_cannot_be_opened_under_another_field_name():
    token = privacy.encrypt_field("نص", "message_body", ENV)
    with pytest.raises(privacy.PrivacyError):
        privacy.decrypt_field(token, "memory_note", ENV)


def test_no_key_means_no_encryption():
    with pytest.raises(privacy.PrivacyError):
        privacy.master_key({})


def test_a_passphrase_is_accepted_and_derived(tmp_path):
    # العبارة (مش مفتاح سِتّ عشري) بتشتغل بملح بيتكتب مرة واحدة على القرص.
    salt = tmp_path / "salt.bin"
    key = privacy.master_key({"KEMET_DATA_KEY": "كلمة سر طويلة"}, salt_path=str(salt))
    assert len(key) == 32
    assert salt.exists()


def test_plain_text_is_never_mistaken_for_encrypted():
    assert privacy.is_encrypted("01000000000") is False
    assert privacy.is_encrypted(privacy.encrypt_field("x", "phone", ENV)) is True


def test_decrypting_plain_text_is_refused():
    with pytest.raises(privacy.PrivacyError):
        privacy.decrypt_field("01000000000", "phone", ENV)


def test_minimized_context_carries_only_what_the_reply_needs():
    out = privacy.minimize_context(
        user_message="إعراب العلم نور؟",
        retrieved=["العلم: مبتدأ مرفوع"],
        instructions="انت مساعد منهج مصري.",
        profile_fields=("phone", "email", "history"),
    )
    assert "إعراب العلم نور" in out["text"]
    assert "مبتدأ" in out["text"]
    assert out["sent_profile_fields"] == []
    assert set(out["dropped"]) == {"phone", "email", "history"}
    assert "تاريخ" in out["note"]


def test_minimized_context_is_capped():
    out = privacy.minimize_context(user_message="ا" * 5000)
    assert out["chars"] <= 2000


def test_tracking_guard_names_what_is_on():
    assert privacy.tracking_guard({}) == []
    assert privacy.tracking_guard({"SENTRY_DSN": "https://x"}) == ["SENTRY_DSN"]


def test_tracking_guard_refuses_instead_of_warning():
    with pytest.raises(privacy.PrivacyError):
        privacy.assert_no_tracking({"POSTHOG_API_KEY": "k"})


def test_the_limits_are_stated_not_hidden():
    limits = privacy.limits()
    assert set(limits) == {"at_rest", "server", "provider", "keys"}
    assert "السيرفر" in limits["server"]


def test_no_key_is_written_in_the_module_source():
    import inspect

    source = inspect.getsource(privacy)
    assert "KEMET_DATA_KEY" in source
    for line in source.splitlines():
        if "=" in line and "bytes.fromhex" not in line:
            assert not line.strip().startswith("KEY = ")

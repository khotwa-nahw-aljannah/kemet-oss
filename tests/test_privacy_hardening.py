"""بنود الخصوصية المتوسطة: AAD مربوط بالصف، أرقام مفصولة، ومقتطف محدود."""
from __future__ import annotations

import pytest

from kemet_ext import privacy, server_privacy

ENV = {"KEMET_DATA_KEY": "ab" * 32}


# ------------------------------------------------------------ px-1-14
def test_a_broken_token_raises_privacy_error_not_binascii():
    with pytest.raises(privacy.PrivacyError):
        privacy.decrypt_field("enc:v1:!!!!not-base64!!!!", "phone", ENV)


def test_a_hex_key_with_the_wrong_length_is_refused():
    with pytest.raises(privacy.PrivacyError):
        privacy.master_key({"KEMET_DATA_KEY": "ab" * 16})


def test_two_rows_of_the_same_field_cannot_be_swapped():
    a = privacy.encrypt_field("111", "phone", ENV, record_id="row-1")
    with pytest.raises(privacy.PrivacyError):
        privacy.decrypt_field(a, "phone", ENV, record_id="row-2")


def test_a_row_keyed_ciphertext_reads_back():
    token = privacy.encrypt_field("01000000000", "phone", ENV, record_id="row-1")
    assert privacy.decrypt_field(token, "phone", ENV, record_id="row-1") == "01000000000"


def test_the_derived_key_is_cached(tmp_path):
    # العبارة بتحتاج ملح على القرص؛ بنمرّره صريح بدل ما نعتمد على البيئة.
    env = {"KEMET_DATA_KEY": "عبارة طويلة للاختبار"}
    salt = str(tmp_path / "salt.bin")
    privacy._derived_key.cache_clear()
    privacy.master_key(env, salt_path=salt)
    privacy.master_key(env, salt_path=salt)
    assert privacy._derived_key.cache_info().hits >= 1


# ------------------------------------------------------------ px-1-15
@pytest.mark.parametrize("text", [
    "كلمني على +20 100 123 4567",
    "رقمي 0100-123-4567",
    "الرقم ٠١٠١٠٨٨٩٢٩١",
    "01000000000",
])
def test_phone_numbers_in_any_shape_are_redacted(text):
    out = server_privacy.redact(text)
    assert "[رقم]" in out
    assert not any(ch.isdigit() for ch in out)


@pytest.mark.parametrize("text", [
    "ابعتلي ايميلاتي",
    "دور في رسايلي",
    "هات صوري من الموبايل",
    "لخّص my contacts",
])
def test_personal_sources_count_as_device_tasks(text):
    assert server_privacy.needs_device(text)


# -------------------------------------------------------------- px-1-6
def test_a_missing_query_returns_nothing_not_the_start_of_the_file():
    assert server_privacy.snippet_for_server("ملف فيه كلام خاص", query="مش موجود") == ""


def test_the_snippet_is_redacted():
    text = "قبل " + "رقمي 01000000000 " + "بعد"
    snippet = server_privacy.snippet_for_server(text, query="رقمي")
    assert "01000000000" not in snippet


def test_arabic_hamza_and_tashkeel_do_not_break_the_match():
    text = "سطر أول\nالإِعْرَابُ مهم\nسطر تالت"
    snippet = server_privacy.snippet_for_server(text, query="اعراب")
    assert snippet


# -------------------------------------------------------------- px-1-5
def test_the_user_never_sees_internal_error_details():
    from kemet_ext import entry

    def broken(_prompt):
        raise ConnectionResetError("api.internal.example:443 reset")

    answer = entry.respond("إيه رأيك في القاهرة", model=broken)
    assert "api.internal" not in answer.text
    assert answer.text == entry.MODEL_FAILED

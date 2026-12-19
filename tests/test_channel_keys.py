"""الهوية: قناتين متصادفتين في الرقم مبيشوفوش ذاكرة بعض."""
from __future__ import annotations

import pytest

from kemet_ext import channel_keys as ck

PHONE = "+201000000000"


# بند المراجعة px-1-12 — الدليل على إنه مقفول
def test_the_same_number_on_two_channels_does_not_collide():
    assert ck.handles_that_collide("wa", "tg", PHONE) is False
    assert ck.key_for("wa", PHONE) != ck.key_for("tg", PHONE)


def test_keys_are_prefixed_by_channel():
    assert ck.key_for("wa", PHONE).startswith("wa:")
    assert ck.key_for("tg", PHONE).startswith("tg:")


def test_handles_are_normalised_before_hashing():
    assert ck.key_for("wa", " +20 101-088-9291 ") == ck.key_for("wa", PHONE)


def test_an_unknown_channel_is_refused():
    with pytest.raises(ck.ChannelKeyError):
        ck.key_for("fax", PHONE)


def test_an_empty_handle_is_refused():
    with pytest.raises(ck.ChannelKeyError):
        ck.key_for("wa", "  ")


def test_a_group_is_keyed_by_the_chat_not_the_sender():
    assert ck.group_key("tg", "-100123").startswith("tg:group:")
    assert ck.group_key("tg", "-100123") != ck.key_for("tg", "-100123")


def test_same_person_requires_the_same_channel():
    assert ck.same_person(ck.key_for("wa", PHONE), ck.key_for("wa", PHONE)) is True
    assert ck.same_person(ck.key_for("wa", PHONE), ck.key_for("tg", PHONE)) is False


def test_a_broken_key_is_not_treated_as_the_same_person():
    assert ck.same_person("wa:" + PHONE, ck.key_for("wa", PHONE)) is False

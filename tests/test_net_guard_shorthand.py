"""عناوين IPv4 المختصرة: «127.1» هو 127.0.0.1 بالظبط.

المتصفح وcurl بيفهموا الصيغة المختصرة، والحارس كان بيعدّها اسم نطاق عادي
لمجرد إن فيها نقطة، فبتعدّي كأنها لينك عام. الاختبارات دي مكتوبة قبل الإصلاح.
وفيها الاتجاه التاني: «127.0.0.1@example.com» مضيفها example.com فعلاً،
فالاعتراض عليها غلط — اللي بيتحجب هو «example.com@127.0.0.1».
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import net_guard


def blocked(url):
    return not net_guard.is_public_http(url)


def test_a_two_part_loopback_is_blocked():
    assert blocked("http://127.1/")


def test_a_two_part_private_address_is_blocked():
    assert blocked("http://10.1/")
    assert blocked("http://192.168.1/")


def test_a_three_part_private_address_is_blocked():
    assert blocked("http://10.1.2/")


def test_a_private_host_after_userinfo_is_blocked():
    assert blocked("http://example.com@127.0.0.1/")


def test_a_public_host_with_userinfo_is_still_a_public_link():
    assert net_guard.is_public_http("http://127.0.0.1@example.com/")


def test_an_ordinary_public_address_is_allowed():
    assert net_guard.is_public_http("http://93.184.216.34/")


def test_a_number_too_big_for_an_octet_is_not_an_address():
    assert net_guard.is_public_http("http://300.1.2.3/")


def test_the_metadata_address_is_still_blocked():
    assert blocked("http://169.254.169.254/latest/meta-data/")


def test_hex_and_octal_shorthand_are_addresses_too():
    """`0x7f.1` و`0177.1` عناوين عند المتصفح، زي `127.1` بالظبط."""
    assert blocked("http://0x7f.1/")
    assert blocked("http://0177.1/")
    assert blocked("http://0x0a.1.2/")


def test_a_single_thirty_two_bit_number_is_an_address():
    assert blocked("http://2130706433/")
    assert blocked("http://0x7f000001/")

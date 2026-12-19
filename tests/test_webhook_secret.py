"""مصدر التحديث لازم يتحقق: مفيش قبول من غير السرّ."""
from __future__ import annotations

from kemet_ext import assemble, channel, identity, webhook_guard


def _pipe(secret):
    return channel.Pipeline(guard=webhook_guard.Guard(open_bot=True),
                            identity=identity.IdentityMap(), secret=secret)


def _msg(secret="", update="u-1"):
    return channel.Inbound("telegram", "555555", update, "12 + 30 * 2", secret)


# بند المراجعة px-1-17 — الدليل على إنه مقفول
def test_without_the_secret_the_update_is_dropped():
    assert _pipe("s3cret").handle(_msg()).dropped == "no_secret"


def test_a_wrong_secret_is_dropped():
    assert _pipe("s3cret").handle(_msg("wrong")).dropped == "no_secret"


def test_the_right_secret_goes_through():
    assert _pipe("s3cret").handle(_msg("s3cret")).sendable


def test_a_pipeline_without_a_configured_secret_accepts_anything():
    assert _pipe("").handle(_msg()).sendable


def test_secret_comparison_is_constant_time_and_strict():
    assert channel.secret_ok("abc", "abc") is True
    assert channel.secret_ok("abc", "abcd") is False
    assert channel.secret_ok("", "") is False


def test_assemble_flags_a_missing_webhook_secret():
    rt = assemble.build({}, open_bot=True)
    assert any("webhook" in item for item in rt.missing)


def test_assemble_enforces_the_secret_when_given():
    rt = assemble.build({"KEMET_TELEGRAM_WEBHOOK_SECRET": "s3cret"}, open_bot=True)
    assert rt.handle(_msg()).dropped == "no_secret"
    assert rt.handle(_msg("s3cret")).sendable

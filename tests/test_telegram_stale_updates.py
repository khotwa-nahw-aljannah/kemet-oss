"""An old update from Telegram's queue is dropped, not answered.

When the channel came back, Telegram replayed the backlog and the bot
answered eight hours-old messages in one burst: the person had moved on, and
the burst ate the turns the fresh questions needed.
"""

from app.telegram_webhook import (
    STALE_UPDATE_SECONDS,
    is_stale_update,
    update_age_seconds,
)

NOW = 1_800_000_000.0


def _update(age_seconds):
    return {"update_id": 1, "message": {"date": int(NOW - age_seconds)}}


def test_a_message_from_hours_ago_is_stale():
    assert is_stale_update(_update(3 * 3600), now=NOW) is True


def test_a_fresh_message_is_not_stale():
    assert is_stale_update(_update(5), now=NOW) is False


def test_the_age_is_measured_from_the_message_time():
    assert update_age_seconds(_update(120), now=NOW) == 120
    assert STALE_UPDATE_SECONDS <= 900, "الفترة لازم تكون قصيرة عشان الرد يبقى مفيد"

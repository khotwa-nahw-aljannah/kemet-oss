"""التسميع: موضع السقوط، تسميع عشوائي، تكرار متباعد، وأوفلاين."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from kemet_ext import memorize as mz

TARGET = "العلم نور والجهل ظلام في حياة الناس جميعا"
NOW = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)


def test_a_full_recitation_passes():
    out = mz.compare(TARGET, TARGET)
    assert out["ok"] is True and out["accuracy"] == 100.0


def test_a_missing_word_is_located_exactly():
    out = mz.compare(TARGET, "العلم نور والجهل")
    assert out["ok"] is False
    assert out["drop_at"] == 4
    assert "ظلام" in out["missing"][0]


def test_diacritics_do_not_break_the_comparison():
    out = mz.compare("العلمُ نورٌ", "العلم نور")
    assert out["ok"] is True


def test_reciting_without_the_text_shows_only_a_cue():
    text = mz.cue(TARGET, keep=2)
    assert text.startswith("العلم نور")
    assert "ظلام" not in text


def test_random_recitation_picks_a_different_place():
    parts = mz.segments(TARGET, size=3)
    picked = {mz.pick_segment(parts, seed=i) for i in range(6)}
    assert len(picked) > 1


def test_the_memorized_log_records_progress():
    book = mz.Memorized()
    segment = book.add("العلم نور")
    book.record(segment.id, accuracy=95, now=NOW)
    assert book.segments[0].attempts == 1
    assert book.segments[0].strength > 0.3


def test_a_strong_segment_counts_as_done():
    book = mz.Memorized()
    segment = book.add("نص")
    for _ in range(3):
        book.record(segment.id, accuracy=100, now=NOW)
    assert book.done()


def test_the_interval_grows_with_strength():
    assert mz.interval_days(0.9) > mz.interval_days(0.3)


def test_the_next_review_is_after_the_interval():
    segment = mz.Segment("نص", strength=0.5, last_at=NOW.isoformat())
    assert mz.next_review(segment, NOW) > NOW


def test_retention_falls_with_time():
    segment = mz.Segment("نص", strength=0.9, last_at=NOW.isoformat())
    assert mz.retention(segment, NOW) > mz.retention(segment, NOW + timedelta(days=10))


def test_review_before_forgetting_lists_weak_segments():
    book = mz.Memorized()
    weak = book.add("نص ضعيف")
    book.record(weak.id, accuracy=20, now=NOW - timedelta(days=20))
    assert book.segments[0] in mz.due_for_review(book, now=NOW)


def test_an_empty_target_is_refused():
    assert mz.compare("", "أي حاجة")["ok"] is False


def test_offline_is_declared():
    assert mz.offline_ready()["works_offline"] is True


def test_the_limits_are_written():
    assert "تقدير" in mz.limits()["estimate"]

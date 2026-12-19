"""علامة داخلية ممنوعة توصل للطالب — حتى لو اتقسمت على إطارين.

١٧ ديسمبر ٢٠٢٦: «[[تصعيد]]» طلعت في رد طالب. التنضيف كان على النص
الكامل بس، والستريم بيبعت أجزاء.
"""
from app.brain.reply_hygiene import DeltaScrubber, strip_marker_token, strip_wiki_links


def test_a_marker_split_across_two_frames_never_ships():
    scrubber = DeltaScrubber()
    first = scrubber.feed("المحيط الهادي أكبر محيط. [[تصع")
    second = scrubber.feed("يد]] وبعده كلام.")
    assert "[[" not in first and "تصعيد" not in first
    assert "[[" not in second and "تصعيد" not in second
    assert "المحيط الهادي أكبر محيط." in first
    assert "وبعده كلام." in second


def test_a_marker_inside_one_frame_is_removed():
    scrubber = DeltaScrubber()
    out = scrubber.feed("نص عادي [[تصعيد]] هنا")
    assert "[[ ]]" not in out
    assert "تصعيد" not in out
    assert "نص عادي" in out and "هنا" in out


def test_ordinary_text_passes_unchanged():
    scrubber = DeltaScrubber()
    assert scrubber.feed("بدون علامة") == "بدون علامة"
    assert scrubber.feed(" خالص") == " خالص"


def test_a_truncated_marker_is_dropped_not_shown():
    scrubber = DeltaScrubber()
    assert scrubber.feed("جواب كامل [[تصع") == "جواب كامل "
    assert scrubber.flush() == ""


def test_the_marker_helpers_still_work_on_whole_text():
    assert "تصعيد" not in strip_marker_token("أوتاوا [[تصعيد]] عاصمة كندا.")
    assert "الماء" in strip_wiki_links("[[ماء|الماء]] سائل")

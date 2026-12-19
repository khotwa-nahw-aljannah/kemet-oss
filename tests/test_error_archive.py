"""أرشيف الأخطاء بسببها — G-2000 · G-220 · G-1764."""
from __future__ import annotations

from app.brain import error_archive


def test_an_entry_takes_its_cause_from_the_classifier():
    entry = error_archive.add(lesson="الاقتران", question="نوعان من الاقتران",
                              correct="السلمي والجانبي", student_answer="المباشر وغير المباشر")
    assert entry["cause"] == "حفظ"
    assert entry["reviewed"] is False


def test_an_explicit_cause_is_kept_as_given():
    entry = error_archive.add(lesson="الاقتران", cause="فهم")
    assert entry["cause"] == "فهم"


def test_the_review_lists_the_lesson_with_most_errors_first():
    records = [error_archive.add(lesson="النحو", cause="حفظ"),
               error_archive.add(lesson="الاقتران", cause="فهم"),
               error_archive.add(lesson="الاقتران", cause="حفظ")]
    review = error_archive.review(records)
    assert review[0]["lesson"] == "الاقتران"
    assert review[0]["count"] == 2
    assert review[0]["causes"] == {"فهم": 1, "حفظ": 1}


def test_understanding_errors_come_before_memorisation_errors():
    records = [error_archive.add(lesson="النحو", cause="حفظ"),
               error_archive.add(lesson="الاقتران", cause="فهم")]
    order = error_archive.priority(records)
    assert order[0]["lesson"] == "الاقتران"
    assert order[0]["weight"] == 3.0


def test_a_reviewed_lesson_is_marked_and_not_reordered_silently():
    records = [error_archive.add(lesson="النحو", cause="فهم")]
    marked = error_archive.mark_reviewed(records, "النحو")
    assert marked[0]["reviewed"] is True
    assert records[0]["reviewed"] is False


def test_empty_records_give_empty_output_not_an_error():
    assert error_archive.review([]) == []
    assert error_archive.priority([]) == []

"""سطر الحصة يقول امتى ترجع، مش بس إنها خلصت."""
from app.brain import provider_quota


def test_the_quota_line_says_when_it_comes_back():
    line = provider_quota.STUDENT_LINE
    assert "٢ الفجر" in line
    assert "خلصت" in line or "مستهلكة" in line


def test_the_quota_line_offers_something_to_do_now():
    assert "كتابك" in provider_quota.STUDENT_LINE or "مدرّس" in provider_quota.STUDENT_LINE

"""خط أساس تراكم الملاحظات: البوابة لازم تعدّي على الشجرة الحالية."""
from scripts import check_note_budget


def test_the_note_budget_baseline_holds():
    report = check_note_budget.run()

    assert report["questions"] == 20
    assert report["correct"]["avg_notes"] == 0        # صفر إيجاب كاذب
    assert report["with_error"]["avg_notes"] <= 2.0
    assert report["with_error"]["added_pct"] <= 20.0
    assert report["detection"] >= 0.5
    assert report["problems"] == []

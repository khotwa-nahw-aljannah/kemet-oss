"""تكافؤ الوحدة الفرعية لازم يكون في المصدر، مش الكلمة بس.

١٧ ديسمبر ٢٠٢٦: «الين الياباني … مقسومة إلى ١٠٠ سنت» — والين مالهاش وحدة
فرعية، والمصدر ذكر «سنت» في سياق تاريخي فعدّى.
"""
from app.brain.reply_hygiene import drop_unverified_subunits

SRC = "الين الياباني هو العملة الرسمية في اليابان، ويصدره بنك اليابان."


def test_a_historical_mention_in_the_source_does_not_allow_the_equivalence():
    text = "العملة الرسمية في اليابان هي الين الياباني، ومقسومة إلى ١٠٠ سنت حسب التعريف القديم قبل الإصلاح."
    assert "سنت" not in drop_unverified_subunits(text, SRC)


def test_a_real_equivalence_in_the_source_is_kept():
    text = "الجنيه المصري مقسوم إلى ١٠٠ قرش."
    src = "الجنيه المصري يساوي 100 قرش ويصدره البنك المركزي."
    assert "قرش" in drop_unverified_subunits(text, src)

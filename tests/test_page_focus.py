"""ملخص صفحة ويب: الجزء اللي يخص السؤال بس، ومفيش اختلاق لو مفيش مطابقة."""

from app import tool_executor


PAGE = (
    "الماء سائل شفاف. "
    "الماء مهم لجسم الإنسان وبيشكل أغلب وزنه. "
    "الرياضيات علم يدرس الأعداد والأشكال. "
    "الماء بيغلي عند مية درجة على سطح البحر."
)


def test_only_the_paragraphs_about_the_topic_come_back():
    body = tool_executor._focus_paragraphs(PAGE, "الماء")

    assert "الماء سائل شفاف." in body
    assert "الماء بيغلي" in body
    assert "الرياضيات" not in body


def test_a_topic_with_no_match_says_so_instead_of_inventing():
    body = tool_executor._focus_paragraphs(PAGE, "الكيمياء العضوية")

    assert "مفيش جزء" in body
    assert "الماء سائل شفاف." in body


def test_an_empty_focus_returns_the_opening_only():
    body = tool_executor._focus_paragraphs(PAGE, "")

    assert body.startswith("الماء سائل شفاف.")
    assert len(body) <= tool_executor.PAGE_SUMMARY_CHARS


def test_the_summary_is_capped():
    long_page = " ".join(["الماء مهم جدًا."] * 500)

    body = tool_executor._focus_paragraphs(long_page, "الماء")

    assert len(body) <= tool_executor.PAGE_SUMMARY_CHARS
    assert body.count("الماء مهم جدًا.") <= tool_executor.PAGE_FOCUS_PARAGRAPHS

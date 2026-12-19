"""صفحة ممسوحة تتقيّم مرة واحدة، والافتراضي إنها مش موثوقة.

١٧ ديسمبر ٢٠٢٦: ٣١ من ٤٠ جملة من الصفحات «النضيفة» تالفة، والتلف الغالب
كلمة واحدة بايظة وسط جملة سليمة («خرب كان» بدل «خبر كان»). فالصفحة مش
موثوقة إلا لو كل جملها عدّت الفحص.
"""
from app.brain import page_trust

CLEAN_PAGE = (
    "القاعدة: الفاعل اسم مرفوع وعلامة رفعه الضمة الظاهرة على آخره. "
    "المفعول به اسم منصوب وعلامة نصبه الفتحة الظاهرة. "
    "المبتدأ اسم مرفوع وعلامة رفعه الضمة الظاهرة."
)
BROKEN_PAGE = (
    "القاعدة: الفاعل اسم مرفوع وعلامة رفعه الضمة الظاهرة على آخره. "
    "يكون محيط القطاع أقل ما يمكن (© في المسألة. "
    "المفعول به اسم منصوب وعلامة نصبه الفتحة الظاهرة."
)


def test_a_page_whose_sentences_all_pass_is_trusted():
    assert page_trust.trusted(CLEAN_PAGE) is True


def test_one_corrupt_sentence_makes_the_page_untrusted():
    assert page_trust.trusted(BROKEN_PAGE) is False


def test_a_page_with_too_few_sentences_is_untrusted():
    assert page_trust.trusted("القاعدة: الفاعل اسم مرفوع.") is False

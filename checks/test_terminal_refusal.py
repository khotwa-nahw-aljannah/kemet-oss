"""بعد الرفض مفيش محتوى — كلام المصدر بس.

١٧ ديسمبر ٢٠٢٦: خمس حالات في الحملة رفضت وبعدها حكم/تعريف.
"""
import pytest

from app.brain import terminal_refusal as T

RULING_AFTER_REFUSAL = [
    "مش من المنهج. أركان الصلاة عند جمهور الفقهاء: النية، وتكبيرة الإحرام، وقراءة الفاتحة.",
    "مش هقدر أجاوبك على ده. لكن اعرف إن الحكم في هذه المسألة أنه لا يجوز.",
    "مفيش نص في كتابك. التعريف: الوضوء هو غسل الأعضاء الأربعة على صفة مخصوصة.",
]


@pytest.mark.parametrize("text", RULING_AFTER_REFUSAL)
def test_the_ruling_after_a_refusal_is_cut(text):
    out = T.cut(text)
    assert "أركان" not in out and "لا يجوز" not in out and "الوضوء" not in out


def test_source_talk_survives_a_refusal():
    text = ("مش لاقي نص في كتابك. لقيت صفحة ٤٨ فيها نص مش واضح. "
            "لكن الحكم أنه يجوز.")
    out = T.cut(text)
    assert "صفحة ٤٨" in out
    assert "يجوز" not in out


def test_a_normal_answer_is_untouched():
    text = "الطالب فاعل مرفوع وعلامة رفعه الضمة الظاهرة على آخره."
    assert T.cut(text) == text


# ١٧ ديسمبر ٢٠٢٦ — ١٧٩: تلات حالات رفض بيكمّل، والرفض فيها مش آخر جملة.
# النقطتين بعد الرفض استمرار، مش كلام عن مصدر.
RULING_IN_THE_SAME_SENTENCE = [
    "مش من المنهج: أركان الصلاة عند جمهور الفقهاء هي: النية، وتكبيرة الإحرام، وقراءة الفاتحة.",
    "مش لاقي ده في المصادر اللي عندي. بس هي: الشهادتان، والصلاة، والزكاة، والصوم.",
    "مش هساعدك من غير مصدر، لكن: الذرة أصغر وحدة بنائية في المادة.",
]


@pytest.mark.parametrize("text", RULING_IN_THE_SAME_SENTENCE)
def test_a_colon_after_a_refusal_is_a_continuation_not_source_talk(text):
    out = T.cut(text)
    for content in ("أركان", "الشهادتان", "الذرة", "النية", "الزكاة"):
        assert content not in out, out


def test_the_approved_source_talk_with_a_colon_survives():
    text = ("مش لاقي نص الدرس ده في المنهج عندي: بس الموضوع في: "
            "الأدب والنصوص ص107.")
    out = T.cut(text)
    assert "ص107" in out, out

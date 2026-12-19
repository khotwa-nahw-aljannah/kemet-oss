"""التطبيق لازم يشتغل فعلًا، مش يبان شغال.

١٩ ديسمبر ٢٠٢٦: طلب الوالد تطبيق آلة حاسبة، والملف وصل وفتح وشكله تمام،
لكن كل زر فيه ميت: الموديل اتقطع في نص السكربت، وwrap_fragment قفل الصفحة
حوالين سكربت مقطوع. الصفحة بقت «شكلها شغالة» وهي مش شغالة — وده أسوأ من رفض.
"""

import pytest

from app.brain import app_builder

DEAD = (
    "<!DOCTYPE html><html><body><div id=\"d\">0</div>"
    "<button onclick=\"del()\">حذف</button>"
    "<script>function del(){d=d.length>1?d.slice(0,-1):'"
    "</body></html>"
)


def test_the_instruction_asks_for_the_smallest_working_app():
    instr = app_builder.INSTRUCTION
    # الطلب الجديد: أصغر نسخة شغالة، وكل زر ليه معالج
    for needed in ("أصغر", "onclick", "40"):
        assert needed in instr, needed
    # وقواعد المرحلة الأولى ما اتشالتش
    for kept in ("<!DOCTYPE html>", "</html>", "لا روابط خارجية"):
        assert kept in instr, kept


def test_the_new_sentence_is_not_glued_to_the_old_one():
    instr = app_builder.INSTRUCTION
    after = instr[instr.index("</html>") + len("</html>"):]
    assert after[:1] in (" ", "،", ",", "\n"), repr(after[:12])


def test_a_page_whose_script_never_closes_is_refused():
    with pytest.raises(app_builder.BuildRefused) as caught:
        app_builder.validate_self_contained(DEAD)
    assert "ناقص" in caught.value.reason_ar


async def test_a_dead_script_is_not_wrapped_into_a_working_looking_page():
    async def _complete(messages):
        return DEAD

    with pytest.raises(app_builder.BuildRefused):
        await app_builder.build(_complete, "اعملي تطبيق آلة حاسبة")

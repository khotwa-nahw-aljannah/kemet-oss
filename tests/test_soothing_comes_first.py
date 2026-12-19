"""When he says he is worn down, he gets comfort first, in Egyptian.

١٩ ديسمبر ٢٠٢٦: «هون عليا شوية» ردّ «إيه اللي صار؟ قولي بالعربي وأنا سامعك» —
سؤال بدل طمأنة، وكلام شامي، وتعليق على لغته وهو بيكتب عربي أصلًا.
"""

from app.brain import prompts


def test_comfort_comes_before_the_question():
    content = prompts.build_system_content()
    assert "طمّنه الأول" in content
    assert "متبدأش بسؤال" in content


def test_the_levantine_slip_is_refused_without_quoting_it():
    """الاقتباس الحرفي للرد الوحش في البرومبت بيخلّي الموديل يعيده."""
    content = prompts.build_system_content()
    assert "متستخدمش كلام شامي" in content
    assert "إيه اللي صار" not in content
    assert "قولي بالعربي" not in content


def test_it_never_comments_on_his_language():
    assert "متعلّقش على لغته" in prompts.SYSTEM_PROMPT


def test_a_request_for_comfort_is_not_read_as_a_name():
    """«هون عليا شوية» اترد عليه «يا هون عليا شوية» — الجملة اتعاملت كاسم."""
    content = prompts.build_system_content()
    assert "ده طلب مش اسم حد" in content

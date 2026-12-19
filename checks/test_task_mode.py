"""الطلب مش السؤال: الترجمة تتنفّذ، والسؤال عن اللغة يفضل في المنهج."""
from app.brain.task_mode import is_translation_task


def test_a_translation_request_is_a_task():
    assert is_translation_task("ترجملي الجملة دي: I go to school every day")
    assert is_translation_task("translate: the book is on the table")


def test_a_question_about_english_is_not_a_task():
    assert not is_translation_task("إيه الفرق بين present perfect و past simple؟")
    assert not is_translation_task("اشرح قاعدة if الشرطية في الإنجليزي")


def test_a_plain_fact_question_is_not_a_task():
    assert not is_translation_task("إيه عاصمة فرنسا؟")

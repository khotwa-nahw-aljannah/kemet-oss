"""ملف التطبيق اللي وصل فيه <!DOCTYPE html> مرتين ورا بعض.

١٩ ديسمبر ٢٠٢٦ — الموديل كتبه مرتين، والمتصفح بيفتحه، بس الملف اللي بيتبعت
لأحمد المفروض يبقى نضيف. التنضيف بيتعمل في نفس المكان اللي بيشيل أسوار الكود.
"""

from app.brain import app_builder

TWO = '<!DOCTYPE html>\n<!DOCTYPE html>\n<html><body><p>مؤقت</p></body></html>'
ONE = '<!DOCTYPE html>\n<html><body><p>مؤقت</p></body></html>'


def test_a_doubled_doctype_is_collapsed():
    assert app_builder.one_doctype(TWO) == ONE


def test_a_single_doctype_is_left_alone():
    assert app_builder.one_doctype(ONE) == ONE


def test_an_empty_document_is_left_alone():
    assert app_builder.one_doctype("") == ""


def test_the_cleaner_runs_on_the_model_reply():
    fenced = "```html\n" + TWO + "\n```"
    assert app_builder.strip_fences(fenced) == ONE

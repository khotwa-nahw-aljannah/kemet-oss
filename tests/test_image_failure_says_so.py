"""«ارسملي» لما الرسم يفشل: سطر عربي صريح، مش وصف صورة مش موجودة (١٩ ديسمبر ٢٠٢٦)."""

import inspect

from app.brain import drafting


def test_the_app_image_path_returns_an_honest_line_on_failure():
    source = inspect.getsource(drafting.BrainService._image_answer_in_app)
    assert "مش قادر أرسم دلوقتي" in source
    # ممنوع يسيب الطالب يكمل برد عادي بيوصف صورة مش موجودة.
    assert "app image reply falls back to text" not in source


def test_the_honest_line_is_arabic_and_offers_a_retry():
    source = inspect.getsource(drafting.BrainService._image_answer_in_app)
    assert "جرّب تاني بعد شوية" in source

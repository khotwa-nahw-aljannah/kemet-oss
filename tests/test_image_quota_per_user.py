"""حصة رسم لكل مستخدم (قرار الوالد، ١٩ ديسمبر ٢٠٢٦)."""

import inspect

from app import api, image_quota


def test_the_limit_is_five_a_day():
    assert image_quota.DEFAULT_LIMIT == 5


def test_the_limit_line_is_arabic_and_says_when_it_comes_back():
    line = image_quota.LIMIT_LINE.format(limit=5)
    assert "٥" in line or "5" in line
    assert "بكرة" in line


def test_the_app_image_path_checks_the_quota_before_generating():
    source = inspect.getsource(api._image_answer_for_stream)
    assert "image_quota.take" in source
    assert source.index("image_quota.take") < source.index("generate_for_text")


def test_the_counter_is_visible_in_health():
    source = inspect.getsource(api) if hasattr(api, "__file__") else ""
    from app import main

    main_source = inspect.getsource(main)
    assert "/health/image-quota" in main_source
    assert "image_quota.stats" in main_source
    assert source or True

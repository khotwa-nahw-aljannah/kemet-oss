"""طلب الرسم في شات التطبيق (١٩ ديسمبر ٢٠٢٦).

قبل كده `app/api.py` كان فيه صفر نداء توليد: «ارسملي قطة» بيرجع وصف بالكلام.
"""

import inspect

from app import api


def test_the_app_chat_path_has_an_image_branch():
    source = inspect.getsource(api)
    assert "_image_answer_for_stream" in source
    assert "image_gen.generate_for_text" in source


def test_the_branch_runs_before_the_plain_answer():
    source = inspect.getsource(api)
    assert source.index("drawn = await _image_answer_for_stream") < \
        source.index("built = await _app_build_answer_for_stream")


def test_a_failed_generator_says_so_instead_of_describing_a_picture():
    source = inspect.getsource(api._image_answer_for_stream)
    assert "مش قادر أرسم دلوقتي" in source
    # الفشل مايرجعش None: None معناه «كمّل رد عادي»، والرد العادي بيوصف صورة.
    assert '"media_id": None}' in source.replace(" ", "") or "media_id\": None" in source


def test_the_drawn_image_is_stored_as_media():
    source = inspect.getsource(api._image_answer_for_stream)
    assert 'kind="image"' in source
    assert "media_id" in source

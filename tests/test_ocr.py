"""قراءة الصور: على الجهاز، ومفيش رفع."""
from __future__ import annotations

import pytest

from kemet_ext import ocr


def test_without_a_local_engine_it_refuses_instead_of_uploading():
    if ocr.engine_available() is None:
        with pytest.raises(ocr.OcrUnavailable):
            ocr.read_page(b"image-bytes")
    else:
        pytest.skip("فيه محرك محلي في البيئة دي")


def test_a_reader_on_the_device_produces_a_page():
    page = ocr.read_page(b"x", reader=lambda data: "إعراب العلم نور؟\nمبتدأ مرفوع")
    assert page.engine == "local"
    assert "العلم" in page.text


def test_clean_text_fixes_spacing_and_newlines():
    assert ocr.clean_text("أهلا   بيك\n\n\n\nمرحبا") == "أهلا بيك\n\nمرحبا"


def test_the_question_is_picked_from_the_page():
    text = "شرح عام\nما هو إعراب العلم نور؟\nجواب"
    assert ocr.question_from(text) == "ما هو إعراب العلم نور؟"


def test_an_empty_page_gives_an_empty_question():
    assert ocr.question_from("   ") == ""


def test_the_limits_say_the_image_stays_local():
    limits = ocr.limits()
    assert "جهازك" in limits["device_only"]
    assert "عمرها ما بتطلع" in limits["device_only"]

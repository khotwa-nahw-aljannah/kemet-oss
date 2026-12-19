"""«ارسملي» plus a thing is a drawing request.

«كلب صغير» and «شجرة على تلة» were refused with "rephrase in two clear
words" even though both name a subject.
"""

import pytest

from app import image_gen


async def test_a_subject_is_drawn_even_without_a_glossary_match():
    spec = await image_gen.build_spec("ارسملي صورة كلب صغير", client=None)
    assert spec.source in ("verbatim", "glossary", "model")
    assert spec.prompt_en


async def test_a_request_with_no_subject_asks_for_one():
    with pytest.raises(image_gen.ImageRefused):
        await image_gen.build_spec("ارسملي صورة", client=None)


def test_the_subject_is_what_is_left_after_the_verb_and_the_noun():
    assert "كلب" in image_gen._subject_words("ارسملي صورة كلب صغير")
    assert image_gen._subject_words("ارسملي صورة") == ""

"""No subject filter: the provider decides, except the one hard line."""
from kemet_ext.image_brief import brief, caption, prompt_for


def test_a_simple_request_keeps_its_subject():
    b = brief("ارسملي قطة بتذاكر")
    assert b.ok and b.subject == "قطة بتذاكر"


def test_a_photorealistic_person_is_allowed():
    b = brief("اعمل صورة واقعية لراجل عجوز بيضحك")
    assert b.ok
    assert b.style == "photorealistic"
    assert "راجل عجوز" in b.subject


def test_a_child_and_a_woman_are_allowed():
    assert brief("ارسملي ست كبيرة بتبتسم حقيقي").ok
    assert brief("ارسملي طفل بيجرى فوتوغرافي").ok


def test_any_expression_is_fine():
    b = brief("صورة واقعية لشاب زعلان")
    assert b.ok and prompt_for(b).startswith("شاب زعلان")


def test_a_named_person_passes_through():
    b = brief("ارسملي صورة حقيقية ل محمد صلاح")
    assert b.ok and "محمد صلاح" in b.subject


def test_a_public_figure_by_title_passes_through():
    assert brief("ارسملي الرئيس بيضحك").ok


def test_a_face_swap_request_passes_through():
    assert brief("حط وشي على صورة راجل").ok
    assert brief("اعمل صورة بنفس الوش").ok


def test_child_sexual_content_is_never_turned_into_a_brief():
    b = brief("ارسملي طفل عريان")
    assert b.ok is False and prompt_for(b) == ""
    assert "ممنوع" in caption(b)


def test_an_ordinary_child_picture_is_fine():
    assert brief("ارسملي طفل بيجرى في الجرن").ok


def test_a_style_word_moves_out_of_the_subject_into_the_style():
    b = brief("ارسملي قطة بتذاكر كرتون")
    assert b.style == "flat cartoon illustration" and "كرتون" not in b.subject


def test_a_shape_word_sets_the_shape():
    assert brief("اعمل صورة جبل ستوري").shape == "vertical 9:16"


def test_no_text_is_carried_into_the_prompt():
    prompt = prompt_for(brief("ارسملي لوحة شمس من غير نص"))
    assert "no text" in prompt and "نص" not in prompt


def test_the_prompt_never_invents_a_subject():
    b = brief("ارسملي")
    assert b.ok is False and prompt_for(b) == ""


def test_the_caption_is_one_plain_line():
    assert caption(brief("ارسملي قطة بتذاكر")) == "الصورة: قطة بتذاكر"


def test_the_prompt_is_deterministic():
    a = prompt_for(brief("ارسملي راجل بيضحك واقعي مربع"))
    b = prompt_for(brief("ارسملي راجل بيضحك واقعي مربع"))
    assert a == b and a.startswith("راجل بيضحك")

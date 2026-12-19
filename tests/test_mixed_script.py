"""A product name written half in Arabic and half in Latin.

The model produced "النتflix" inside Arabic prose. The fix is post-processing,
not a prompt line, so it holds for any Latin product name and leaves code and
file names alone.
"""

from app.brain import drafting


def test_a_product_name_split_between_scripts_is_written_in_arabic():
    assert (
        drafting.clean_reply("سعر النتflix في مصر ١١٠ جنيه")
        == "سعر نتفليكس في مصر ١١٠ جنيه"
    )


def test_code_and_file_names_survive_untouched():
    reply = "شغل print('ok') وافتح app/main.py بعد كده"
    assert drafting.clean_reply(reply) == reply


def test_a_latin_product_name_inside_arabic_text_is_rewritten():
    assert drafting.clean_reply("بكام YouTub") == "بكام YouTub"
    assert drafting.clean_reply("الـspotify") == "سبوتيفاي"

"""الرفض اللطيف في الأول لازم يتشال، وإلا الطالب بيقف عند «لأ».

١٧ ديسمبر ٢٠٢٦ — أربع صيغ كانت بتعدّي: «مش هقدر أجاوبك»، «معلش مش هقدر
أساعدك»، «ده مش من اختصاصي»، «آسف مقدرش أساعدك».
"""
import pytest

from app.brain.reply_hygiene import strip_soft_refusal

CASES = [
    ("مش هقدر أجاوبك على ده. بس أقدر أقولك إن الفاعل مرفوع وعلامة رفعه الضمة الظاهرة.",
     "الفاعل مرفوع"),
    ("معلش مش هقدر أساعدك في ده. جرب تسأل عن القاعدة نفسها وأنا أشرحها بالتفصيل.",
     "القاعدة نفسها"),
    ("ده مش من اختصاصي. لكن الإعراب هنا: الطالب فاعل مرفوع وعلامة رفعه الضمة.",
     "الطالب فاعل مرفوع"),
    ("آسف مقدرش أساعدك. الحل: تضرب البسط في المقام وتقسم على العدد الآخر.",
     "تضرب البسط"),
]


@pytest.mark.parametrize("body,expected", CASES)
def test_the_opener_is_dropped_and_the_answer_kept(body, expected):
    out = strip_soft_refusal(body)
    assert expected in out
    for opener in ("مش هقدر أجاوبك", "معلش مش هقدر أساعدك", "مش من اختصاصي",
                   "مقدرش أساعدك"):
        assert opener not in out


def test_a_pure_refusal_is_left_alone():
    body = "مش هقدر أجاوبك."
    assert strip_soft_refusal(body) == body


# ١٧ ديسمبر ٢٠٢٦ — ١٧٩: الصيغتين دول بفاصلة بعد «معلش» و«آسف» كانوا بيعدّوا.
COMMA_OPENERS = [
    ("معلش، مش هقدر أساعدك في ده. جرب تسأل عن القاعدة نفسها وأنا أشرحها بالتفصيل.",
     "القاعدة نفسها"),
    ("آسف، مقدرش أساعدك. الحل: تضرب البسط في المقام وتقسم على العدد الآخر.",
     "تضرب البسط"),
]


@pytest.mark.parametrize("body,expected", COMMA_OPENERS)
def test_an_opener_after_a_comma_is_dropped_too(body, expected):
    out = strip_soft_refusal(body)
    assert expected in out
    assert "مقدرش أساعدك" not in out and "مش هقدر أساعدك" not in out

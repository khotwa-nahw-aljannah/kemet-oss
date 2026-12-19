"""نص المزوّد مش رد: الطالب شاف رسالة إنجليزي عن خطة مدفوعة (١٩ ديسمبر ٢٠٢٦)."""

import inspect

from app.brain import drafting, reply_guard


REPORTED = (
    "خطأ في الموديل: 4006: you have used up your daily free allocation of "
    "10,000 neurons, please upgrade to Cloudflare's Workers Paid plan if you "
    "would like to continue usage."
)


def test_the_reported_live_text_becomes_one_short_egyptian_line():
    cleaned = reply_guard.scrub_provider_text(REPORTED)
    assert cleaned == reply_guard.TROUBLE_LINE
    for leaked in ("4006", "neurons", "Workers Paid", "Cloudflare", "خطأ"):
        assert leaked not in cleaned


def test_a_real_answer_is_left_alone():
    answer = "خد الخطوة الأولى: حلّ امتحان واحد بنموذج الإجابة."
    assert reply_guard.scrub_provider_text(answer) == answer


def test_the_line_says_the_bot_is_tired_and_when_to_try_again():
    line = reply_guard.TROUBLE_LINE
    assert "تعبان" in line
    assert "جرّب تاني" in line
    assert "خطة" not in line and "4006" not in line


def test_every_channel_reply_passes_through_the_guard():
    source = inspect.getsource(drafting.BrainService._create_draft)
    assert "reply_guard.scrub_provider_text(text_body)" in source

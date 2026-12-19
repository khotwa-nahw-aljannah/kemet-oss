"""The prompt names the channel he is actually writing on.

١٩ ديسمبر ٢٠٢٦: «انت مين بالنسبالي» في شات التطبيق رد «صاحبك على تيليجرام».
"""

from app.brain import prompts


def test_the_app_channel_does_not_claim_telegram():
    content = prompts.build_system_content(channel="app")
    assert "تيليجرام" not in content
    assert "تطبيق كيميت" in content


def test_telegram_still_says_telegram():
    content = prompts.build_system_content(channel="telegram")
    assert "على تيليجرام" in content


def test_an_unknown_channel_stays_neutral():
    content = prompts.build_system_content(channel="")
    assert "تيليجرام" in content


def test_the_messages_builder_passes_the_channel_through():
    messages = prompts.build_messages(inbound_text="انت مين", channel="app")
    assert "تيليجرام" not in messages[0].content

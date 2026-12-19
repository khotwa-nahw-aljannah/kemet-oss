"""كيميت بيرد بلغة اللي بيكلمه: كشف من الرسالة، مش اختيار من إعدادات."""
from __future__ import annotations

import pytest

from kemet_ext import entry, i18n, langdetect, settings


@pytest.fixture(autouse=True)
def fresh_cache():
    i18n.use_cache(i18n.TranslationCache())
    yield


SIX = {
    "ازيك يا كيميت، عايز أذاكر النحو النهاردة": "ar",
    "Hey, can you help me study grammar today?": "en",
    "こんにちは、文法を勉強したいです": "ja",
    "Привет, помоги мне с грамматикой сегодня": "ru",
    "Merhaba, bugün dil bilgisi çalışmak istiyorum": "tr",
    "Hola, quiero estudiar gramática hoy": "es",
}


@pytest.mark.parametrize("text,code", list(SIX.items()))
def test_the_language_is_detected_from_the_message(text, code):
    assert langdetect.detect_code(text) == code


def test_a_short_message_keeps_the_previous_language():
    assert langdetect.detect_code("ok", previous="tr") == "tr"
    assert langdetect.detect_code("٣٥ + ١٢", previous="ru") == "ru"
    assert langdetect.detect_code("١٢٣", previous="ja") == "ja"


def test_two_languages_in_one_message_follow_the_main_sentence():
    mixed = "إيه معنى how are you في العربي؟"
    assert langdetect.detect_code(mixed) == "ar"
    mixed_en = "What does يعني mean in Arabic?"
    assert langdetect.detect_code(mixed_en) == "en"


def test_rtl_and_ltr_are_right_for_detected_languages():
    assert langdetect.is_rtl("ar") is True
    assert langdetect.is_rtl("ja") is False


def test_the_reply_comes_in_the_senders_language_without_any_setting():
    """اللغات اللي عندها نصوص جاهزة: الرد بيطلع بلغتها على طول."""
    store = settings.SettingsStore()
    for text, code in (("ازيك يا كيميت، عايز أذاكر النحو", "ar"),
                       ("Hey, can you help me study grammar?", "en"),
                       ("Hola, quiero estudiar gramática hoy", "es")):
        answer = entry.respond(text, settings=store, person_id="p1")
        assert answer.text == i18n.STRINGS["no_model"][code], (text, code)


def test_a_language_without_builtin_text_falls_back_to_arabic_without_a_model():
    store = settings.SettingsStore()
    answer = entry.respond("こんにちは、文法を勉強したいです", settings=store, person_id="p1")
    assert answer.text == i18n.STRINGS["no_model"]["ar"]
    assert store.get("p1").last_language == "ja"


def test_with_a_model_the_unusual_language_is_translated_and_cached():
    import json

    calls = []

    def model(prompt):
        calls.append(prompt)
        if prompt.startswith("ترجم"):
            wanted = json.loads(prompt.split("\n", 1)[1])
            return json.dumps({k: f"JA:{v}" for k, v in wanted.items()},
                              ensure_ascii=False)
        raise RuntimeError("مفيش موديل للرد")

    store = settings.SettingsStore()
    first = entry.respond("こんにちは、文法を勉強したいです", settings=store,
                          person_id="p1", model=model)
    assert first.text.startswith("JA:")
    second = entry.respond("文法をもう一度お願いします", settings=store,
                           person_id="p1", model=model)
    assert second.text.startswith("JA:")
    assert len([c for c in calls if c.startswith("ترجم")]) == 1     # الكاش كفى


def test_the_last_language_is_remembered_for_short_messages():
    store = settings.SettingsStore()
    entry.respond("Merhaba, nasılsın?", settings=store, person_id="p1")
    assert store.get("p1").last_language == "tr"
    assert store.get("p1").pinned is False
    answer = entry.respond("ok", settings=store, person_id="p1")
    assert answer.text == i18n.STRINGS["no_model"]["ar"]     # tr مش مبنية، فالعربي


def test_a_pinned_language_wins_over_detection():
    store = settings.SettingsStore()
    store.set_language("p1", "en")
    assert store.get("p1").pinned is True
    answer = entry.respond("ازيك يا كيميت", settings=store, person_id="p1")
    assert answer.text == i18n.STRINGS["no_model"]["en"]


def test_without_settings_the_message_still_decides():
    assert entry.respond("Hey there, how are you?").text == i18n.STRINGS["no_model"]["en"]
    assert entry.respond("إزيك يا صاحبي").text == i18n.STRINGS["no_model"]["ar"]


def test_an_explicit_language_argument_still_wins():
    answer = entry.respond("hello", language="fr")
    assert answer.text == i18n.STRINGS["no_model"]["fr"]

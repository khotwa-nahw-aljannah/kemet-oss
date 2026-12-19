"""أوامر الإعداد من الشات: «خليها إنجليزي» و«المظهر غامق»."""
from __future__ import annotations

import pytest

from kemet_ext import dispatch, entry, i18n, settings, settings_intent as si


@pytest.fixture()
def store():
    return settings.SettingsStore()


def test_switching_the_language_from_chat(store):
    assert si.parse("خليها إنجليزي") == si.Change("language", "en")
    reply = si.handle("خليها إنجليزي", store, "p1")
    assert store.get("p1").language == "en"
    assert "English" in reply


def test_switching_the_language_in_english(store):
    si.handle("switch to french", store, "p1")
    assert store.get("p1").language == "fr"


def test_switching_the_appearance_from_chat(store):
    si.handle("المظهر غامق", store, "p1")
    assert store.get("p1").mode == "dark"
    si.handle("عايز لون النيل", store, "p1")
    assert store.get("p1").palette == "nile"


def test_a_question_about_the_theme_is_not_a_change(store):
    assert si.parse("إيه معنى المظهر") is None
    assert si.handle("كلمني عن اللغة", store, "p1") == ""


def test_a_taste_statement_is_not_a_change(store):
    from kemet_ext import appearance

    assert si.parse("بحب اللون الأزرق") is None
    # الافتراضي بيتقرا من appearance (صاحب الحساب اختار كليوباترا الملكي).
    assert store.get("p1").palette == appearance.DEFAULT_PALETTE


def test_learning_english_is_not_a_language_change(store):
    assert si.parse("عايز أتعلم إنجليزي") is None


def test_without_settings_the_command_is_not_claimed(store):
    assert si.handle("خليها إنجليزي", None, "p1") == ""


def test_the_fast_path_answers_the_change(store):
    reply = dispatch.handle("خليها إنجليزي", settings=store, person_id="p1")
    assert reply.handled and reply.capability == "settings"
    assert store.get("p1").language == "en"


def test_the_whole_reply_follows_the_new_language(store):
    answer = entry.respond("خليها إنجليزي", settings=store, person_id="p1")
    assert answer.capability == "settings"
    assert "English" in answer.text
    after = entry.respond("hello", settings=store, person_id="p1", language="en")
    assert after.text == i18n.STRINGS["no_model"]["en"]

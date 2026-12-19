"""أي لغة: كود BCP-47 مقبول، ترجمة عند أول استخدام، كاش، واتجاه صح."""
from __future__ import annotations

import datetime

import pytest

from kemet_ext import entry, i18n, settings


@pytest.fixture(autouse=True)
def fresh_cache():
    i18n.use_cache(i18n.TranslationCache())
    yield
    i18n.use_cache(i18n.TranslationCache())


# ---- الكود والاتجاه
def test_any_bcp47_code_is_accepted():
    assert i18n.is_known("ja") and i18n.is_known("ja-JP") and i18n.is_known("pt-BR")
    assert i18n.is_known("zh-Hant-TW") and i18n.is_known("sw")


def test_a_malformed_code_is_not_a_language():
    assert i18n.is_known("") is False
    assert i18n.is_known("!!") is False
    assert i18n.is_known("a") is False


def test_codes_are_normalised():
    assert i18n.normalise_code("JA_jp") == "ja-JP"
    assert i18n.normalise_code("PT-br") == "pt-BR"


def test_direction_follows_the_language():
    for code in ("ar", "he", "fa", "ur", "ps", "ckb"):
        assert i18n.is_rtl(code) is True, code
    for code in ("ja", "en", "th", "ru", "hi", "zh"):
        assert i18n.is_rtl(code) is False, code


def test_a_language_nobody_listed_still_describes_itself():
    info = i18n.describe("sw")
    assert info["code"] == "sw" and info["builtin"] is False
    assert i18n.describe("ja")["builtin"] is False
    assert i18n.describe("ar")["builtin"] is True


# ---- الترجمة والكاش
def test_the_translation_happens_once_then_comes_from_the_cache():
    calls = []

    def model(prompt):
        calls.append(prompt)
        import json as _json
        wanted = _json.loads(prompt.split("\n", 1)[1])
        return _json.dumps({key: f"JA:{value}" for key, value in wanted.items()},
                           ensure_ascii=False)

    first = i18n.translator("ja", model=model)
    text = first("no_model")
    assert text.startswith("JA:")
    assert len(calls) == 1                       # مرة واحدة لكل اللغات
    again = i18n.translator("ja", model=model)
    assert again("no_model") == text
    assert len(calls) == 1                       # الكاش كفى، مفيش نداء تاني


def test_a_failed_translation_falls_back_to_arabic():
    def broken(_prompt):
        raise RuntimeError("الموديل واقع")

    text = i18n.translator("ja", model=broken)("no_model")
    assert text == i18n.STRINGS["no_model"]["ar"]


def test_a_model_that_returns_junk_falls_back_to_arabic():
    text = i18n.translator("ja", model=lambda _p: "مش JSON")("no_model")
    assert text == i18n.STRINGS["no_model"]["ar"]


def test_the_cache_can_live_on_disk(tmp_path):
    path = str(tmp_path / "t.sqlite")
    cache = i18n.TranslationCache(path)
    cache.put("ja", "no_model", "モデルが必要です")
    again = i18n.TranslationCache(path)
    assert again.get("ja", "no_model") == "モデルが必要です"


def test_the_four_builtin_languages_still_work_without_a_model():
    for code in ("ar", "en", "fr", "es"):
        assert i18n.translator(code)("no_model") == i18n.STRINGS["no_model"][code]


# ---- الأرقام والتواريخ
def test_numbers_follow_the_language():
    assert i18n.format_number(12345, "ar") == "١٢٬٣٤٥"
    assert i18n.format_number(12345, "en") == "12,345"
    assert i18n.format_number(12345, "fr") == "12 345"
    assert i18n.format_number(12345, "th") == "١٢,٣٤٥"      # تايلاندي بأرقامه الشرقية


def test_dates_follow_the_language():
    day = datetime.date(2026, 12, 13)
    assert i18n.format_date(day, "ar") == "١٣ ديسمبر ٢٠٢٦"
    assert i18n.format_date(day, "en") == "13 December 2026"
    assert i18n.format_date(day, "ja") == "2026年12月13日"
    assert i18n.format_date(day, "sw").startswith("2026-12")


# ---- الحفظ لكل شخص
def test_any_language_is_saved_per_person():
    store = settings.SettingsStore()
    store.set_language("p1", "ja-JP")
    assert store.get("p1").language == "ja-JP"
    assert store.get("p2").language == "ar"
    assert store.get("p1").rtl is False


def test_the_settings_reply_comes_in_the_new_language():
    store = settings.SettingsStore()
    from kemet_ext import settings_intent

    reply = settings_intent.handle("خليها ياباني", store, "p1")
    assert store.get("p1").language == "ja"
    assert reply and reply != ""


# ---- الرد نفسه
def test_the_reply_language_reaches_the_canned_text():
    answer = entry.respond("hello", language="ja")
    assert answer.text == i18n.STRINGS["no_model"]["ar"]   # مفيش موديل: عربي


def test_with_a_model_the_canned_text_is_translated():
    def model(prompt):
        import json as _json
        if prompt.startswith("ترجم"):
            wanted = _json.loads(prompt.split("\n", 1)[1])
            return _json.dumps({k: f"JA:{v}" for k, v in wanted.items()},
                               ensure_ascii=False)
        raise RuntimeError("مفيش موديل للرد")

    answer = entry.respond("hello", language="ja", model=model)
    assert answer.text.startswith("JA:")

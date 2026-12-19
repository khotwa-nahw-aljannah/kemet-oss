"""لغات تانية وألوان ومظاهر: الترجمة، الحفظ لكل شخص، والثيمات."""
from __future__ import annotations

import threading

import pytest

from kemet_ext import appearance, design, entry, i18n, settings


# ---- اللغات
def test_every_string_exists_in_every_language():
    for key, entry_strings in i18n.STRINGS.items():
        for code in i18n.LANGUAGES:
            assert entry_strings.get(code), f"{key} ناقص في {code}"


def test_arabic_is_the_default_and_right_to_left():
    assert i18n.DEFAULT_LANGUAGE == "ar"
    assert i18n.translator("ar").rtl is True
    assert i18n.translator("en").rtl is False


def test_a_malformed_code_falls_back_to_arabic():
    t = i18n.translator("xx!!")
    assert t.language == "ar" and t("no_model") == i18n.STRINGS["no_model"]["ar"]


def test_any_real_language_code_is_accepted():
    for code in ("ja", "ja-JP", "pt-BR", "he", "ur-PK", "sw", "th", "ru"):
        assert i18n.is_known(code) is True
        assert i18n.translator(code).language == i18n.normalise_code(code)


def test_an_unknown_key_returns_the_key_not_an_exception():
    assert i18n.translator("en")("مفتاح_مش_موجود") == "مفتاح_مش_موجود"


def test_placeholders_are_filled():
    assert "English" in i18n.translator("en")("language_set", label="English")


def test_the_catalogue_lists_every_language():
    codes = {item["code"] for item in i18n.available()}
    assert codes == set(i18n.LANGUAGES)


# ---- الإعدادات لكل شخص
def test_defaults_are_arabic_and_the_chosen_default_theme():
    """الافتراضي بيتقرا من appearance — صاحب الحساب اختار «كليوباترا الملكي»."""
    store = settings.SettingsStore()
    current = store.get("p1")
    assert (current.language, current.palette, current.mode) == (
        "ar", appearance.DEFAULT_PALETTE, "dark"
    )
    assert appearance.DEFAULT_PALETTE == "cleopatra_royal"


def test_the_choice_is_saved_per_person(tmp_path):
    store = settings.SettingsStore(str(tmp_path / "s.sqlite"))
    store.set_language("p1", "en")
    store.set_appearance("p1", palette="nile", mode="light")
    again = settings.SettingsStore(str(tmp_path / "s.sqlite"))
    assert again.get("p1").language == "en"
    assert again.get("p1").theme == "nile-light"
    assert again.get("p2").language == "ar"      # حد تاني مالوش علاقة


def test_an_unknown_language_is_refused():
    store = settings.SettingsStore()
    with pytest.raises(settings.SettingsError):
        store.set_language("p1", "klingon")


def test_an_unknown_theme_is_refused():
    store = settings.SettingsStore()
    with pytest.raises(settings.SettingsError):
        store.set_appearance("p1", palette="rainbow")


def test_a_bad_saved_value_falls_back_instead_of_crashing(tmp_path):
    path = str(tmp_path / "s.sqlite")
    store = settings.SettingsStore(path)
    store._db.execute(
        "INSERT INTO person_settings (person_id, language, palette, mode)"
        " VALUES ('p1','xx!!','rainbow','neon')")
    store._db.commit()
    current = store.get("p1")
    assert current.language == "ar" and current.palette == appearance.DEFAULT_PALETTE


def test_settings_survive_parallel_writes(tmp_path):
    store = settings.SettingsStore(str(tmp_path / "s.sqlite"))
    errors: list[str] = []

    def write(index: int) -> None:
        try:
            store.set_language(f"p{index}", "en")
            store.set_appearance(f"p{index}", mode="light")
        except Exception as exc:  # noqa: BLE001
            errors.append(repr(exc))

    threads = [threading.Thread(target=write, args=(i,)) for i in range(20)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    assert store.get("p7").theme.endswith("-light")


# ---- المظاهر
def test_every_palette_has_a_light_and_a_dark_version():
    for key in appearance.PALETTES:
        for mode in appearance.MODES:
            colors = appearance.colors(key, mode)
            assert len(colors) == 4
            assert all(value.startswith("#") and len(value) == 7 for value in colors)


def test_light_and_dark_differ_in_the_background():
    light = appearance.colors("nile", "light")[0]
    dark = appearance.colors("nile", "dark")[0]
    assert light != dark


def test_the_old_themes_are_untouched():
    before = dict(design.THEMES)
    appearance.install()
    for key, value in before.items():
        assert design.THEMES[key] == value
    assert len(design.THEMES) > len(before)


def test_a_new_theme_can_be_used_by_the_designer():
    appearance.install()
    spec = design.DesignSpec(title="كيميت", theme="nile-dark")
    assert spec.colors == appearance.colors("nile", "dark")


def test_an_unknown_mode_is_refused():
    with pytest.raises(ValueError):
        appearance.theme_key("nile", "sepia")


# ---- الوصل بالرد
def test_the_refusal_text_follows_the_persons_language():
    english = entry.respond("hello", language="en")
    arabic = entry.respond("أهلاً", language="ar")
    assert english.text == i18n.STRINGS["no_model"]["en"]
    assert arabic.text == i18n.STRINGS["no_model"]["ar"]


def test_an_empty_message_is_answered_in_the_persons_language():
    assert entry.respond("   ", language="fr").text == i18n.STRINGS["empty_message"]["fr"]


def test_the_pipeline_answers_in_the_saved_language():
    from kemet_ext import channel
    from kemet_ext.identity import IdentityMap
    from kemet_ext.webhook_guard import Guard

    store = settings.SettingsStore()
    store.set_language("p-en", "en")
    pipe = channel.Pipeline(guard=Guard(allowed_ids=(), open_bot=True),
                            identity=IdentityMap(), settings=store)
    from kemet_ext import identity as identity_mod

    person = identity_mod.person_id_for("telegram", "555555")
    store.set_language(person, "en")
    out = pipe.handle(channel.Inbound(channel="telegram", channel_id="555555",
                                      update_id="u-1", text="hello"))
    assert out.sendable and out.text == i18n.STRINGS["no_model"]["en"]


def test_every_theme_name_is_unique_and_from_one_source():
    """١٤ ثيم بأسماء متمايزة: «كليوباترا» لوحدها كانت هتتلخبط مع الملكي والشمسي."""
    labels = appearance.labels()
    assert len(labels) == len(appearance.PALETTES) * len(appearance.MODES) == 14
    assert len(set(labels.values())) == len(labels)
    palette_names = [p.label_ar for p in appearance.PALETTES.values()]
    assert len(set(palette_names)) == len(palette_names)
    assert "الفرعوني" in palette_names
    assert "كليوباترا الملكي" in palette_names and "كليوباترا الشمسي" in palette_names

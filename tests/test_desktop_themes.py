"""ثيمات كيميت التلاتة: موجودة، بتتطبق، وبتتحفظ."""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "kemet_desktop"))

import themes  # noqa: E402


def test_three_themes_exist():
    names = themes.theme_names()
    assert names == ["كليوباترا", "منصتي", "شات"]


def test_stylesheet_uses_theme_colors():
    for name in themes.theme_names():
        p = themes.palette(name)
        css = themes.stylesheet(name)
        assert p["bg"] in css and p["accent"] in css and p["text"] in css


def test_unknown_theme_refused():
    assert themes.apply(None, "ثيم غريب")["ok"] is False


def test_save_and_load_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert themes.load_choice() == "كليوباترا"          # الافتراضي
    assert themes.save_choice("شات")["ok"] is True
    assert themes.load_choice() == "شات"


def test_save_refuses_unknown(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert themes.save_choice("مش موجود")["ok"] is False


def test_apply_sets_stylesheet():
    class Fake:
        def __init__(self):
            self.css = ""

        def setStyleSheet(self, css):
            self.css = css

    fake = Fake()
    out = themes.apply(fake, "منصتي")
    assert out["ok"] is True and themes.palette("منصتي")["bg"] in fake.css

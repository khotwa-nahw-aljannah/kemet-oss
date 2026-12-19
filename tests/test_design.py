"""اختبارات التصميم المحلي: قوالب، مقاسات، ألوان، خط عربي، ومن غير حساب."""
from __future__ import annotations

import re

import pytest

from kemet_ext import design


# ------------------------------------------------------------------ كانفا

def test_canva_is_not_integrated():
    """قرار صاحب الحساب: كانفا في الكتالوج بس."""
    assert design.CANVA_STATUS["integrated"] is False
    assert "محلي" in design.CANVA_STATUS["reason"]


def test_no_oauth_or_secret_helpers_exist():
    """مفيش أي دالة بتطلب client id أو secret."""
    for name in ("connect_url", "status", "export_plan", "CANVA_TOKEN_URL"):
        assert getattr(design, name, None) is None


def test_only_the_local_provider_is_active():
    local = [p for p in design.PROVIDERS if p.name == "local"][0]
    canva = [p for p in design.PROVIDERS if p.name == "canva"][0]
    assert local.needs_account is False and local.free is True
    assert canva.needs_account is True and canva.free is None
    assert "مش متكاملة" in canva.note


# ------------------------------------------------------------------ مقاسات

def test_sizes_cover_the_usual_places():
    for kind in ("post", "story", "status", "thumbnail", "wide", "cover",
                 "banner", "slide", "poster", "a4", "square_small"):
        assert kind in design.SIZES


def test_size_words_pick_the_right_canvas():
    assert design.parse_brief("اعمل لي ستوري").kind == "story"
    assert design.parse_brief("ستاتس واتساب").kind == "status"
    assert design.parse_brief("ثمبنيل ليوتيوب").kind == "thumbnail"
    assert design.parse_brief("غلاف فيسبوك").kind == "cover"
    assert design.parse_brief("بوستر لمطعمي").kind == "poster"
    assert design.parse_brief("اعمل لي سلايد").kind == "slide"
    assert design.parse_brief("اعمل لي تصميم").kind == "post"


def test_size_matches_the_kind():
    spec = design.parse_brief("اعمل لي ستوري")
    assert spec.size == design.SIZES["story"]


def test_every_size_has_a_label():
    for kind in design.SIZES:
        assert design.SIZE_LABELS[kind]


# ------------------------------------------------------------------ ثيمات

def test_all_themes_have_four_colors():
    for name, colors in design.THEMES.items():
        assert len(colors) == 4, name
        for color in colors:
            assert re.fullmatch(r"#[0-9a-fA-F]{6}", color), (name, color)


def test_theme_can_be_named_in_the_request():
    assert design.parse_brief("اعمل لي بوست نهاري").theme == "daylight"
    assert design.parse_brief("اعمل لي بوست جرافيت").theme == "graphite"
    assert design.parse_brief("اعمل لي بوست").theme == design.DEFAULT_THEME


def test_hex_colors_in_the_request_become_the_palette():
    spec = design.parse_brief("اعمل لي بوستر #112233 #ffffff #ff0000 #00ff00")
    assert spec.palette == ("#112233", "#ffffff", "#ff0000", "#00ff00")


def test_three_colors_fill_the_fourth():
    spec = design.parse_brief("اعمل لي بوستر #112233 #ffffff #ff0000")
    assert spec.palette == ("#112233", "#ffffff", "#ff0000", "#112233")


def test_text_stays_readable_on_the_background():
    """أبيض على أبيض ممنوع: التباين بيتصلّح لوحده."""
    spec = design.parse_brief("اعمل لي بوست #FFFFFF #F8F8F8 #EEEEEE #FAFAFA")
    bg, fg, accent, soft = spec.colors
    assert design._contrast_ok(bg, design.readable_fg(bg, fg))


def test_readable_fg_leaves_good_contrast_alone():
    assert design.readable_fg("#0B1020", "#F5F7FF") == "#F5F7FF"


# ------------------------------------------------------------------ قوالب

def test_templates_are_all_reachable_by_words():
    assert design.parse_brief("خصم 50% على كل حاجة").template == "sale_badge"
    assert design.parse_brief("اعمل لي درس: النحو").template == "lesson_card"
    assert design.parse_brief("ورشة تصميم").template == "event_poster"
    assert design.parse_brief("اقتباس: العلم نور").template == "quote_card"


def test_kind_decides_the_default_template():
    assert design.parse_brief("اعمل لي بوستر لمطعمي").template == "corner_arc"
    assert design.parse_brief("اعمل لي ستوري").template == "split_band"
    assert design.parse_brief("اعمل لي تصميم").template == "center_bold"


def test_templates_list_is_complete():
    assert set(design.templates()) == {
        "center_bold", "split_band", "corner_arc", "sale_badge",
        "quote_card", "event_poster", "lesson_card",
    }


def test_every_template_draws_something_in_every_size():
    for template in design.templates():
        for kind in ("post", "story", "thumbnail", "poster"):
            spec = design.DesignSpec(title="كيميت", subtitle="مساعدك",
                                     meta=("سطر", "سطر تاني"), kicker="عرض",
                                     footer="كيميت", kind=kind, template=template)
            width, height = spec.size
            elements = design.layout(spec, width, height)
            assert len(elements) >= 3, (template, kind)
            texts = [e for e in elements if e["kind"] == "text"]
            assert any(e["text"] == "كيميت" for e in texts), (template, kind)


def test_every_template_keeps_text_inside_the_canvas():
    for template in design.templates():
        spec = design.DesignSpec(title="عنوان طويل شوية للاختبار", subtitle="وصف",
                                 meta=("ميتا",), kicker="شارة", footer="كيميت",
                                 kind="story", template=template)
        width, height = spec.size
        for el in design.layout(spec, width, height):
            if el["kind"] == "text":
                assert -1 <= el["x"] <= width + 1, template
                assert -1 <= el["y"] <= height + 1, template
                assert el["size"] < height * 0.2, template


# ------------------------------------------------------------------ قراءة الطلب

def test_title_and_subtitle_split_on_a_bar():
    spec = design.parse_brief("كيميت | مساعدك في المذاكرة")
    assert spec.title == "كيميت"
    assert spec.subtitle == "مساعدك في المذاكرة"


def test_fillers_are_dropped_from_the_title():
    spec = design.parse_brief("اعمل لي تصميم: خصم رمضان")
    assert "اعمل" not in spec.title
    assert "خصم" in spec.title


def test_extra_parts_become_meta_lines():
    spec = design.parse_brief("ورشة | قاعة كيميت | الأحد ٧م | الدور التاني")
    assert spec.meta == ("الأحد ٧م", "الدور التاني")


def test_size_word_alone_still_gives_a_title():
    assert design.parse_brief("اعمل لي ستوري").title == "ستوري"


def test_size_word_is_not_used_as_a_kicker():
    assert design.parse_brief("اعمل لي بوستر لمطعمي | افتتاح").kicker == ""


def test_discount_becomes_the_kicker():
    assert design.parse_brief("اعمل لي ستوري خصم 50% | آخر يوم").kicker == "خصم ٥٠٪"


def test_footer_is_carried_into_the_design():
    spec = design.parse_brief("اعمل لي بوست", footer="كيميت")
    texts = [e["text"] for e in design.layout(spec, *spec.size) if e["kind"] == "text"]
    assert "كيميت" in texts


# ------------------------------------------------------------------ نص ولفّ

def test_wrap_respects_the_width():
    lines = design.wrap("كلمة " * 40, 60, 400)
    assert len(lines) > 1
    assert all(design.measure(line, 60) <= 400 for line in lines[:-1])


def test_long_titles_shrink_to_fit():
    short = design.DesignSpec(title="كيميت", kind="post")
    long = design.DesignSpec(title="عنوان طويل جدا " * 6, kind="post")
    size_short = [e["size"] for e in design.layout(short, *short.size)
                  if e["kind"] == "text" and e["font"] == "display"][0]
    long_sizes = [e["size"] for e in design.layout(long, *long.size)
                  if e["kind"] == "text" and e["font"] == "display"]
    assert min(long_sizes) < size_short


def test_arabic_detection():
    assert design.has_arabic("بوستر") is True
    assert design.has_arabic("poster") is False


# ------------------------------------------------------------------ إخراج

def test_svg_is_valid_and_marks_arabic_rtl():
    svg = design.render_svg(design.parse_brief("اعمل لي بوستر"))
    assert svg.startswith("<svg") and svg.endswith("</svg>")
    assert 'direction="rtl"' in svg


def test_svg_escapes_markup():
    spec = design.DesignSpec(title="<script>alert(1)</script>", kind="post")
    svg = design.render_svg(spec)
    assert "<script>" not in svg
    assert "&lt;script&gt;" in svg


def test_svg_has_no_external_references():
    svg = design.render_svg(design.parse_brief("اعمل لي بوستر"))
    assert "http://" not in svg.replace('xmlns="http://www.w3.org/2000/svg"', "")
    assert "<image" not in svg and "@import" not in svg


def test_render_is_deterministic():
    spec = design.parse_brief("اعمل لي بوستر لمطعمي | افتتاح")
    assert design.render_svg(spec) == design.render_svg(spec)


def test_png_renderer_returns_none_without_fonts(monkeypatch):
    monkeypatch.setattr(design, "fonts_available", lambda: False)
    assert design.render_png(design.parse_brief("اعمل لي بوستر")) is None


def test_png_is_a_real_png_with_the_right_size():
    if not design.fonts_available():
        pytest.skip("مفيش خط عربي في البيئة دي")
    spec = design.parse_brief("اعمل لي ستوري | اختبار")
    png = design.render_png(spec, max_width=400)
    assert png is not None and png[:8] == b"\x89PNG\r\n\x1a\n"
    from io import BytesIO

    from PIL import Image

    with Image.open(BytesIO(png)) as img:
        assert img.width == 400
        assert img.height == pytest.approx(400 * 1920 / 1080, abs=2)


def test_render_falls_back_to_svg(monkeypatch):
    monkeypatch.setattr(design, "render_png", lambda spec, max_width=1080: None)
    data, mime = design.render(design.parse_brief("اعمل لي بوستر"))
    assert mime == "image/svg+xml" and data.startswith(b"<svg")


def test_render_prefers_png_when_available():
    if not design.fonts_available():
        pytest.skip("مفيش خط عربي في البيئة دي")
    data, mime = design.render(design.parse_brief("اعمل لي بوستر"), max_width=300)
    assert mime == "image/png" and data[:4] == b"\x89PNG"


def test_describe_reports_what_will_be_drawn():
    info = design.describe(design.parse_brief("اعمل لي ثمبنيل | مراجعة"))
    assert info["provider"] == "local"
    assert info["size"] == [1280, 720]
    assert info["template"] == "lesson_card"
    assert info["size_label"]


def test_preview_reports_the_format():
    info = design.request_preview("اعمل لي بوستر لمطعمي | افتتاح", footer="كيميت")
    assert info["format"] in ("png", "svg")
    assert info["title"] == "مطعمي"


# ------------------------------------------------------------------ أرقام عربية

def test_arabic_digits_convert_both_ways():
    assert design.arabic_digits("50") == "٥٠"
    assert design.latin_digits("٥٠") == "50"


def test_localize_only_touches_arabic_text():
    assert design.localize("خصم 50%") == "خصم ٥٠٪"
    assert design.localize("Sale 50%") == "Sale 50%"


def test_kicker_uses_arabic_digits():
    spec = design.parse_brief("اعمل لي ستوري خصم 50% | آخر يوم")
    assert spec.kicker == "خصم ٥٠٪"
    assert "50" not in spec.kicker


def test_arabic_title_digits_become_indic():
    spec = design.parse_brief("ثمبنيل: مراجعة الحلقة 12")
    assert "١٢" in spec.title
    assert "12" not in spec.title


def test_latin_title_keeps_latin_digits():
    spec = design.parse_brief("Sale 50% off | KEMET")
    assert "50" in spec.title


def test_layout_localizes_a_hand_built_spec():
    spec = design.DesignSpec(title="خصم 50%", kind="post")
    texts = [e["text"] for e in design.layout(spec, *spec.size) if e["kind"] == "text"]
    assert "خصم ٥٠٪" in texts


def test_rendered_percent_is_the_arabic_sign():
    svg = design.render_svg(design.parse_brief("خصم 50% على كل حاجة"))
    assert "٪" in svg and "%" not in svg

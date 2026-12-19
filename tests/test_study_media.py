"""ملخص درس، جدول، رسم مراحل، ووضع خط واضح."""
from __future__ import annotations

from kemet_ext import design, study_media as sm

PAGE = ("الجملة الاسمية تتكون من مبتدأ وخبر. المبتدأ اسم مرفوع في أول الجملة. "
        "الخبر جزء يتمم معنى المبتدأ. والمبتدأ قد يكون معرفة أو نكرة. "
        "الخبر قد يكون مفردا أو جملة أو شبه جملة.")


def test_a_page_is_summarised_into_points():
    out = sm.summarize(PAGE, max_points=3)
    assert len(out["points"]) == 3
    assert out["note"].startswith("نقاط")


def test_every_point_comes_from_the_page():
    out = sm.summarize(PAGE, max_points=4)
    for point in out["points"]:
        assert point.split()[0] in PAGE


def test_a_tiny_text_is_not_summarised():
    assert sm.summarize("قصير")["points"] == []


def test_a_pipe_table_is_extracted():
    text = "المادة | الدرجة\nالنحو | 20\nالصرف | 20"
    out = sm.extract_table(text)
    assert out["found"] is True
    assert out["header"] == ["المادة", "الدرجة"]
    assert len(out["rows"]) == 2


def test_a_two_space_table_is_extracted():
    out = sm.extract_table("الدرس    الصفحة\nالنحو    12\nالصرف    20")
    assert out["found"] is True and out["rows"]


def test_plain_text_is_not_a_table():
    assert sm.extract_table("كلام عادي من غير أعمدة")["found"] is False


def test_a_stage_diagram_is_rendered_as_svg():
    svg = sm.diagram_svg("مراحل الوضوء", ["النية", "غسل اليدين", "المضمضة", "الوجه"])
    assert svg.startswith("<svg") and svg.endswith("</svg>")
    assert "المضمضة" in svg


def test_an_empty_diagram_is_empty():
    assert sm.diagram_svg("عنوان", []) == ""


def test_the_diagram_marks_arabic_as_rtl():
    svg = sm.diagram_svg("عنوان", ["خطوة"])
    assert 'direction="rtl"' in svg


def test_clear_mode_uses_the_light_theme():
    spec = sm.clear_spec("عنوان واضح", "شرح")
    assert spec.theme == "daylight"
    assert design.readable_fg(*spec.colors[:2]) == spec.colors[1]


def test_clear_mode_renders():
    png = design.render_png(sm.clear_spec("عنوان واضح"), max_width=300)
    assert png is None or png[:4] == b"\x89PNG"


def test_the_limits_are_written():
    assert "استخلاصي" in sm.limits()["summary"]

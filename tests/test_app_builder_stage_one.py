"""A build request becomes one self-contained HTML file, not a description.

قرار الوالد ١٩ ديسمبر ٢٠٢٦: المرحلة الأولى ملف HTML واحد يفتح على الموبايل
من غير نت، صفر مكتبات خارجية.
"""

from types import SimpleNamespace

import pytest

from app.brain import app_builder
from app.media import ALLOWED_MIME, EXTENSION, validate

GOOD = (
    "<!DOCTYPE html><html><head><meta charset=\"utf-8\">"
    "<style>body{font-family:sans-serif}</style></head>"
    "<body><input id=\"n\"><button onclick=\"go()\">احسب</button>"
    "<p id=\"out\"></p><script>function go(){document.getElementById('out').textContent="
    "document.getElementById('n').value}</script></body></html>"
)


def test_a_build_request_is_recognised():
    # ١٩ ديسمبر ٢٠٢٦ — «اعملي لعبة تخمين رقم» مامطابقتش، فالباني ماتنداش خالص
    # والموديل رد كأنه بيلعب. الألعاب جزء من المطلوب، مش زيادة.
    for text in ("اعملي تطبيق آلة حاسبة", "ابني لي موقع صغير", "عايز تطبيق أعد بيه الفلوس",
                 "اعملي لعبة تخمين رقم بسيطة", "اعمللي لعبة ذاكرة", "صمم لي لعبة ثعبان"):
        assert app_builder.looks_like_build_request(text) is True, text


def test_a_question_about_apps_is_not_a_build_request():
    for text in ("ايه احسن تطبيق للمذاكرة؟", "سعر اللابتوب النهاردة", "",
                 "ايه أحسن لعبة للموبايل؟", "ازاي أذاكر", "اللعبة دي حلوة؟"):
        assert app_builder.looks_like_build_request(text) is False, text


def test_a_self_contained_file_passes():
    assert app_builder.validate_self_contained(GOOD) == GOOD


@pytest.mark.parametrize("bad", [
    '<html><head><script src="https://cdn.example.com/x.js"></script></head></html>',
    '<html><head><link rel="stylesheet" href="https://fonts.googleapis.com/x.css"></head></html>',
    '<html><body><style>@import url(x.css);</style></body></html>',
    '<html><body><script>fetch("https://api.example.com")</script></body></html>',
])
def test_a_file_that_needs_the_network_is_refused(bad):
    with pytest.raises(app_builder.BuildRefused):
        app_builder.validate_self_contained(bad)


def test_an_incomplete_document_is_refused():
    with pytest.raises(app_builder.BuildRefused):
        app_builder.validate_self_contained("<div>حاسبة</div>")


def test_fences_are_stripped_before_validation():
    fenced = "```html\n" + GOOD + "\n```"
    assert app_builder.validate_self_contained(app_builder.strip_fences(fenced)) == GOOD


async def test_the_built_file_is_stored_and_can_be_sent():
    async def _complete(messages):
        return "```html\n" + GOOD + "\n```"

    html = await app_builder.build(_complete, "اعملي تطبيق آلة حاسبة")
    assert html == GOOD
    # النوع لازم يكون مسموح في مخزن الوسائط، وإلا الملف مايتخزنش.
    assert "text/html" in ALLOWED_MIME["document"]
    assert EXTENSION["text/html"] == ".html"
    validate("document", "text/html", html.encode("utf-8"))


def test_the_app_turn_tries_the_builder_before_anything_else():
    import inspect

    from app.brain import drafting

    source = inspect.getsource(drafting.BrainService._answer_in_app_turn)
    assert "await self._app_build_answer_in_app(" in source
    assert source.index("_app_build_answer_in_app(") < source.index("arithmetic_module.solve(")


async def test_an_incomplete_file_gets_one_repair_attempt():
    replies = ["<div>حاسبة</div>", GOOD]

    async def _complete(messages):
        return replies.pop(0)

    assert await app_builder.build(_complete, "اعملي تطبيق آلة حاسبة") == GOOD


async def test_a_file_that_needs_the_network_is_not_repaired_into_a_pass():
    async def _complete(messages):
        return '<html><script src="https://cdn.x/a.js"></script></html>'

    with pytest.raises(app_builder.BuildRefused):
        await app_builder.build(_complete, "اعملي تطبيق آلة حاسبة")


async def test_a_working_fragment_is_wrapped_into_a_page_instead_of_refused():
    """الموديل الصغير بيرد <div> و<script> من غير <html> — ده شغال، فبيتغلّف."""
    fragment = ("<style>body{font-family:sans-serif}</style>"
                "<input id=\"n\"><button onclick=\"go()\">احسب</button>"
                "<script>function go(){alert(document.getElementById('n').value)}</script>")

    async def _complete(messages):
        return fragment

    html = await app_builder.build(_complete, "اعملي تطبيق آلة حاسبة")
    assert html.startswith("<!DOCTYPE html>")
    assert html.rstrip().endswith("</html>")
    assert "function go()" in html


def test_a_wrapped_fragment_still_cannot_need_the_network():
    with pytest.raises(app_builder.BuildRefused):
        app_builder.validate_self_contained(
            app_builder.wrap_fragment('<script src="https://cdn.x/a.js"></script>')
        )


def test_a_page_missing_only_its_closing_tag_is_not_wrapped_again():
    page = "<!DOCTYPE html><html><body><p>آلة حاسبة</p>"
    wrapped = app_builder.wrap_fragment(page)
    assert wrapped.count("<html") == 1
    assert wrapped.rstrip().endswith("</html>")


def test_a_page_cut_off_before_its_body_closes_is_refused():
    """آلة حاسبة وصلت من غير أزرار ولا سكربت: الرد اتقطع في نص الصفحة."""
    cut = "<!DOCTYPE html><html><body><div class=\"calculator\"><div>0</html>"
    with pytest.raises(app_builder.BuildRefused) as caught:
        app_builder.validate_self_contained(cut)
    # العقد هو «ملف ناقص» بسبب مفهوم، مش صياغة معيّنة.
    assert "ناقص" in caught.value.reason_ar

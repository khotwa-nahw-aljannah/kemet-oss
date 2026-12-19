"""بقية جولة ٢: اللي اتعرض فعلًا، تقسيم النص، والكود المحمي."""
from __future__ import annotations

from kemet_ext import entry, streaming, textsafe


# px2-26 — النتيجة بتحمل اللي اتعرض فعلًا
def test_the_result_reports_what_was_actually_shown():
    shown: list[str] = []

    def open_stream(name):
        for piece in ("أول جزء من الكلام ", "وتاني جزء من الكلام"):
            yield piece

    result = streaming.stream_with_fallback(
        "chat", ("a",), open_stream, shown.append,
        buffer=streaming.DisplayBuffer(min_chars=1, min_words=0))
    assert result.ok is True
    assert result.shown and result.shown in result.text
    assert result.delivered == result.shown


def test_without_a_display_the_delivered_text_is_the_full_text():
    def open_stream(name):
        yield "كلام كامل"

    result = streaming.stream_with_fallback("chat", ("a",), open_stream)
    assert result.delivered == result.text == "كلام كامل"


# px2-34 — التقسيم على حدود الكلمات وسقف لعدد الرسايل
def test_a_long_line_is_split_between_words():
    line = "كلمة " * 400
    chunks = textsafe.split_long(line, limit=100)
    assert chunks
    for chunk in chunks:
        assert not chunk.endswith("كلم")          # مش مقطوع في نص كلمة


def test_a_huge_answer_is_bounded_with_a_clear_note():
    body = "سطر جديد\n" * 20000          # ٣٠ ألف حرف: فوق الحد
    chunks = textsafe.split_long(body, limit=50)
    assert "الباقي" in chunks[-1]
    assert sum(len(c) for c in chunks) <= textsafe.MAX_TOTAL_CHARS + 200
    assert len(chunks) <= textsafe.MAX_CHUNKS + 1     # +1 لسطر الملاحظة


# px2-35 — التنظيف بيمشي على الكلام، والكود محمي
def test_the_code_is_kept_verbatim_while_the_prose_is_cleaned():
    reply = "**شرح** بسيط:\n```python\nprint('**x**')\n```\n**آخر سطر**"
    answer = entry.respond("اكتب لي سطر بايثون", model=lambda _p: reply)
    assert "**x**" in answer.text                 # الكود زي ما هو
    assert "**شرح**" not in answer.text           # النثر اتنضّف


# px2-36 — تنبيه الأرقام حسب مصدر حقيقي
def test_a_url_source_means_no_caveat():
    answer = entry.respond("سعر الدولار كام", model=lambda _p: "الدولار ٥٠ جنيه",
                           source="https://example.com/x")
    assert entry.NUMBERS_CAVEAT not in answer.text


def test_an_empty_or_model_source_still_gets_the_caveat():
    for source in ("", "model", "none"):
        answer = entry.respond("سعر الدولار كام", model=lambda _p: "الدولار ٥٠ جنيه",
                               source=source)
        assert entry.NUMBERS_CAVEAT in answer.text, source
